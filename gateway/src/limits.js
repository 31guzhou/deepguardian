'use strict';
/**
 * limits.js — 请求边界防护（职责：请求体上限、路径规范化与穿越拦截、每 key 令牌桶限流，以及统一 JSON 错误体）
 */

const crypto = require('crypto');
const routes = require('./routes');

// 错误符号名（CONTRACT §5 / API.md §6 的 15 个固定符号，此处只放网关会产出的）
const ERROR_MESSAGES = Object.freeze({
  INVALID_REQUEST: 'invalid_request',
  UNAUTHORIZED: 'unauthorized',
  FORBIDDEN: 'forbidden',
  NOT_FOUND: 'not_found',
  PAYLOAD_TOO_LARGE: 'payload_too_large',
  IMAGE_TOO_LARGE: 'image_too_large',
  RATE_LIMITED: 'rate_limited',
  NOT_IMPLEMENTED: 'not_implemented',
  DETECTOR_UNAVAILABLE: 'detector_unavailable',
  INTERNAL_ERROR: 'internal_error',
  PATH_TRAVERSAL: 'path_traversal'
});

/** 统一错误体：{code,message,request_id,data:null,details}（CONTRACT §5，code 取 HTTP 状态） */
function buildError(status, message, details, requestId) {
  return {
    code: status,
    message,
    request_id: requestId || crypto.randomUUID(),
    data: null,
    details: details || {}
  };
}

/** 写 JSON 响应（附带 Content-Type 与 X-Request-Id，响应已发出时不重复写） */
function sendJson(res, status, body, extraHeaders) {
  if (res.writableEnded) return;
  const payload = Object.assign({}, body);
  if (!payload.request_id) payload.request_id = crypto.randomUUID();
  const text = JSON.stringify(payload);
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Content-Length', Buffer.byteLength(text));
  res.setHeader('X-Request-Id', payload.request_id);
  if (extraHeaders) {
    for (const [name, value] of Object.entries(extraHeaders)) res.setHeader(name, value);
  }
  res.end(text);
}

/** 写统一错误体（server.js / express_app.js 的兜底异常都走这里） */
function sendError(res, status, message, details, requestId, extraHeaders) {
  sendJson(res, status, buildError(status, message, details, requestId), extraHeaders);
}

/** 取请求 id：优先 X-Request-Id（限长、仅安全字符），否则生成 UUID */
function requestIdOf(req) {
  const raw = req && req.headers ? req.headers['x-request-id'] : undefined;
  if (typeof raw === 'string' && /^[A-Za-z0-9._:-]{1,128}$/.test(raw)) return raw;
  return crypto.randomUUID();
}

/** 解析 Content-Length；缺失/非法/负数返回 null（不当作超限，交给流式读取兜底） */
function contentLengthOf(headers) {
  const raw = headers ? headers['content-length'] : undefined;
  if (raw === undefined || raw === null || raw === '') return null;
  const value = Number(raw);
  return Number.isFinite(value) && value >= 0 ? value : null;
}

/**
 * 请求体上限检查：Content-Length 超限直接返回 413 payload_too_large（调用方应立即响应、不读体）。
 * @returns {null | {status:number, message:string, details:object}}
 */
function checkContentLength(headers, maxContentLength) {
  const value = contentLengthOf(headers);
  if (value === null) return null;
  const max = Number.isFinite(maxContentLength) ? maxContentLength : 524288000;
  if (value <= max) return null;
  return {
    status: 413,
    message: ERROR_MESSAGES.PAYLOAD_TOO_LARGE,
    details: { content_length: value, max_content_length: max }
  };
}

/** 递归解码（最多 3 次），识别 %2e%2e 这类编码后的穿越路径 */
function deepDecode(text) {
  let value = text;
  for (let i = 0; i < 3; i += 1) {
    let next;
    try {
      next = decodeURIComponent(value);
    } catch (err) {
      break;
    }
    if (next === value) break;
    value = next;
  }
  return value;
}

/**
 * 路径规范化与穿越拦截：
 *  - 编码前后任一形态含 ..、反斜杠、NUL 字节 -> 400 path_traversal；
 *  - 通过后返回规范化路径（合并重复斜杠、去尾部斜杠），查询串由调用方另行保留。
 * @returns {{ok:true, path:string} | {ok:false, status:number, message:string, details:object}}
 */
function guardPath(rawPath) {
  const raw = typeof rawPath === 'string' && rawPath !== '' ? rawPath : '/';
  const pathPart = raw.split('?')[0].split('#')[0];
  const decoded = deepDecode(pathPart);
  const hasTraversal =
    decoded.includes('..') ||
    decoded.includes('\\') ||
    pathPart.includes('\\') ||
    decoded.includes('\u0000') ||
    pathPart.includes('\u0000');
  if (hasTraversal) {
    const short = pathPart.length > 200 ? pathPart.slice(0, 200) + '...' : pathPart;
    return {
      ok: false,
      status: 400,
      message: ERROR_MESSAGES.PATH_TRAVERSAL,
      details: { path: short, reason: 'path_traversal' }
    };
  }
  return { ok: true, path: routes.normalizePath(pathPart) };
}

/** 令牌桶限流器：每 key 独立桶，进程内 Map，惰性清理 */
class TokenBucketLimiter {
  /**
   * @param {{perMin:number, burst:number, now?:() => number}} options
   */
  constructor(options) {
    const opts = options || {};
    this.perMin = Math.max(1, Math.floor(opts.perMin || 60));
    this.capacity = Math.max(1, Math.floor(opts.burst || 20));
    this.refillPerMs = this.perMin / 60000;
    this.now = typeof opts.now === 'function' ? opts.now : Date.now;
    this.buckets = new Map();
  }

  /** 桶的惰性遍历清理：超过 10 分钟未动的桶直接丢弃，防止 Map 无限增长 */
  sweep(nowMs) {
    const now = nowMs === undefined ? this.now() : nowMs;
    const idleMs = 10 * 60000;
    for (const [key, bucket] of this.buckets) {
      if (now - bucket.last > idleMs) this.buckets.delete(key);
    }
  }

  /**
   * 取一个令牌。
   * @returns {{allowed:true, remaining:number} | {allowed:false, retry_after_s:number, remaining:0}}
   */
  take(key, nowMs) {
    const now = nowMs === undefined ? this.now() : nowMs;
    if (this.buckets.size > 10000) this.sweep(now);
    let bucket = this.buckets.get(key);
    if (!bucket) {
      bucket = { tokens: this.capacity, last: now };
      this.buckets.set(key, bucket);
    } else {
      const elapsed = Math.max(0, now - bucket.last);
      if (elapsed > 0) {
        bucket.tokens = Math.min(this.capacity, bucket.tokens + elapsed * this.refillPerMs);
        bucket.last = now;
      }
    }
    if (bucket.tokens >= 1) {
      bucket.tokens -= 1;
      return { allowed: true, remaining: Math.floor(bucket.tokens) };
    }
    const needMs = (1 - bucket.tokens) / this.refillPerMs;
    return {
      allowed: false,
      retry_after_s: Math.max(1, Math.ceil(needMs / 1000)),
      remaining: 0
    };
  }
}

/** 限流 key：优先 api key（只存哈希前缀），其次 Bearer JWT，最后回落到 IP */
function clientKey(headers, remoteAddress) {
  const source = headers || {};
  const apiKey = source['x-api-key'];
  if (typeof apiKey === 'string' && apiKey.trim() !== '') {
    return 'key:' + crypto.createHash('sha256').update(apiKey.trim()).digest('hex').slice(0, 16);
  }
  const auth = source.authorization;
  if (typeof auth === 'string' && /^Bearer\s+\S+/i.test(auth)) {
    return 'jwt:' + crypto.createHash('sha256').update(auth.trim()).digest('hex').slice(0, 16);
  }
  const forwarded = typeof source['x-forwarded-for'] === 'string' ? source['x-forwarded-for'].split(',')[0].trim() : '';
  const ip = forwarded || remoteAddress || 'unknown';
  return 'ip:' + String(ip);
}

/**
 * 读请求体（流式累加，超过上限立即返回 413，不把超大体读进内存）。
 * @returns {Promise<{ok:true, body:Buffer, bytes:number} | {ok:false, status:number, message:string, details:object}>}
 */
function readBody(req, maxContentLength) {
  const max = Number.isFinite(maxContentLength) ? maxContentLength : 524288000;
  return new Promise((resolve) => {
    const chunks = [];
    let total = 0;
    let settled = false;
    const finish = (value) => {
      if (settled) return;
      settled = true;
      req.removeListener('data', onData);
      req.removeListener('end', onEnd);
      req.removeListener('error', onError);
      req.removeListener('aborted', onAborted);
      resolve(value);
    };
    const onData = (chunk) => {
      if (settled) return;
      total += chunk.length;
      if (total > max) {
        finish({
          ok: false,
          status: 413,
          message: ERROR_MESSAGES.PAYLOAD_TOO_LARGE,
          details: { max_content_length: max, received_bytes: total }
        });
        // 继续消费剩余数据，避免客户端写阻塞；不保留内容
        req.resume();
        return;
      }
      chunks.push(chunk);
    };
    const onEnd = () => finish({ ok: true, body: Buffer.concat(chunks), bytes: total });
    const onError = (err) =>
      finish({
        ok: false,
        status: 400,
        message: ERROR_MESSAGES.INVALID_REQUEST,
        details: { reason: 'body_read_error', error: err && err.message }
      });
    const onAborted = () =>
      finish({
        ok: false,
        status: 400,
        message: ERROR_MESSAGES.INVALID_REQUEST,
        details: { reason: 'client_aborted' }
      });
    req.on('data', onData);
    req.on('end', onEnd);
    req.on('error', onError);
    req.on('aborted', onAborted);
    if (req.readableEnded) finish({ ok: true, body: Buffer.alloc(0), bytes: 0 });
  });
}

module.exports = {
  ERROR_MESSAGES,
  buildError,
  sendJson,
  sendError,
  requestIdOf,
  contentLengthOf,
  checkContentLength,
  guardPath,
  TokenBucketLimiter,
  clientKey,
  readBody
};
