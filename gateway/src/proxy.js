'use strict';
/**
 * proxy.js — 反向代理（职责：基于 Node 内置 http/https 把请求体与白名单头转发给 Flask，并原样回传状态/头/体）
 */

const http = require('http');
const https = require('https');
const { URL } = require('url');
const limits = require('./limits');

// 允许透传给 Flask 的请求头白名单（方案 4.7：X-Api-Key 由 Flask 单点鉴权）
// 身份头（X-Tenant-Id / X-Api-Key-Id / X-DG-Quota-Consumed）只能由网关内部注入，
// 客户端自填值一律不透传，否则 Flask /internal 会把伪造租户当成已认证身份（P0-0）。
const FORWARD_HEADERS = Object.freeze([
  'content-type',
  'content-length',
  'x-api-key',
  'authorization',
  'x-request-id'
]);

// 逐跳头不可回传（RFC 7230 §6.1）
const HOP_BY_HOP_HEADERS = Object.freeze([
  'connection',
  'keep-alive',
  'proxy-authenticate',
  'proxy-authorization',
  'te',
  'trailer',
  'transfer-encoding',
  'upgrade'
]);

// 连接类错误：统一映射为 502 detector_unavailable（任务书要求）
const UNAVAILABLE_CODES = Object.freeze([
  'ECONNREFUSED',
  'ENOTFOUND',
  'EAI_AGAIN',
  'EHOSTUNREACH',
  'ENETUNREACH',
  'ECONNRESET',
  'EPIPE',
  'ECONNABORTED'
]);

/** 上游错误：kind=timeout|unavailable|protocol，供调用方选择 504/502 */
class UpstreamError extends Error {
  constructor(kind, message, extra) {
    super(message);
    this.name = 'UpstreamError';
    this.kind = kind;
    this.code = extra && extra.code ? extra.code : undefined;
    this.details = (extra && extra.details) || {};
  }
}

/** 把 Node 的底层错误归一成 UpstreamError */
function toUpstreamError(err, phase) {
  if (err instanceof UpstreamError) return err;
  const code = err && err.code ? String(err.code) : undefined;
  const kind = UNAVAILABLE_CODES.indexOf(code) >= 0 ? 'unavailable' : 'protocol';
  return new UpstreamError(kind, (err && err.message) || 'upstream error', {
    code,
    details: { phase: phase || 'request', code }
  });
}

/** 拼接目标 URL：base + 具体路径（已展开参数）+ 原始查询串 */
function buildTargetUrl(base, path, query) {
  const baseUrl = new URL(base);
  const prefix = baseUrl.pathname.replace(/\/+$/, '');
  const target = new URL(baseUrl.toString());
  target.pathname = prefix + (path.startsWith('/') ? path : '/' + path);
  target.search = query ? (query.startsWith('?') ? query : '?' + query) : '';
  return target;
}

/**
 * 按白名单挑选转发头。
 * @param {object} inputHeaders Node 的 req.headers（键名小写）
 * @param {{internal?:boolean, internalToken?:string, requestId?:string, bodyLength?:number|null}} options
 */
function pickForwardHeaders(inputHeaders, options) {
  const opts = options || {};
  const source = inputHeaders || {};
  const out = {};
  for (const name of FORWARD_HEADERS) {
    if (name === 'content-length') continue; // 体可能被缓冲重写，长度由 bodyLength 决定
    const value = source[name];
    if (value !== undefined) out[name] = value;
  }
  if (opts.bodyLength !== undefined && opts.bodyLength !== null) {
    out['content-length'] = String(opts.bodyLength);
  } else if (source['content-length'] !== undefined) {
    out['content-length'] = source['content-length'];
  }
  if (opts.requestId && out['x-request-id'] === undefined) out['x-request-id'] = opts.requestId;
  // 内网路由统一追加共享令牌（只在网关这一跳注入，不信任客户端自带的同名头）
  if (opts.internal) out['x-internal-token'] = opts.internalToken;
  return out;
}

/**
 * 执行一次 HTTP 转发。
 * @param {{method:string, url:string|URL, headers?:object, body?:Buffer|string|null, timeoutMs?:number}} options
 * @returns {Promise<{status:number, headers:object, body:Buffer}>}
 */
function forward(options) {
  const opts = options || {};
  return new Promise((resolve, reject) => {
    let target;
    try {
      target = opts.url instanceof URL ? opts.url : new URL(String(opts.url));
    } catch (err) {
      reject(new UpstreamError('protocol', '上游地址非法', { details: { error: String(err.message) } }));
      return;
    }
    const lib = target.protocol === 'https:' ? https : http;
    const method = String(opts.method || 'GET').toUpperCase();
    const timeoutMs = Number.isFinite(opts.timeoutMs) ? opts.timeoutMs : 120000;
    const requestOptions = {
      method,
      hostname: target.hostname,
      port: target.port || (target.protocol === 'https:' ? 443 : 80),
      path: target.pathname + target.search,
      headers: Object.assign({ host: target.host, accept: '*/*' }, opts.headers || {})
    };
    const upstreamReq = lib.request(requestOptions, (upstreamRes) => {
      const chunks = [];
      upstreamRes.on('data', (chunk) => chunks.push(chunk));
      upstreamRes.on('end', () =>
        resolve({
          status: upstreamRes.statusCode || 502,
          headers: upstreamRes.headers || {},
          body: Buffer.concat(chunks)
        })
      );
      upstreamRes.on('error', (err) => reject(toUpstreamError(err, 'response')));
    });
    upstreamReq.setTimeout(timeoutMs, () => {
      upstreamReq.destroy(
        new UpstreamError('timeout', '上游 ' + timeoutMs + 'ms 未响应', {
          details: { timeout_ms: timeoutMs }
        })
      );
    });
    upstreamReq.on('error', (err) => reject(toUpstreamError(err, 'request')));
    const body = opts.body;
    if (body && body.length) upstreamReq.write(body);
    upstreamReq.end();
  });
}

/**
 * 高层转发：按 config 拼目标、挑白名单头、注入内部令牌。
 * @param {object} config
 * @param {{method:string, path:string, query?:string, headers?:object, body?:Buffer|string|null, internal?:boolean, requestId?:string}} options
 */
function proxyRequest(config, options) {
  const opts = options || {};
  const payload = opts.body && opts.body.length ? opts.body : null;
  const targetUrl = buildTargetUrl(config.inferenceUrl, opts.path, opts.query);
  const headers = pickForwardHeaders(opts.headers, {
    internal: Boolean(opts.internal),
    internalToken: config.internalToken,
    requestId: opts.requestId,
    bodyLength: payload ? payload.length : 0
  });
  return forward({
    method: opts.method,
    url: targetUrl,
    headers,
    body: payload,
    timeoutMs: config.proxyTimeoutMs
  })
    .then((result) => Object.assign(result, { target_url: targetUrl.toString() }))
    .catch((err) => {
      // 把目标地址挂到错误上，502/504 的 details 里便于定位上游
      err.target_url = targetUrl.toString();
      throw err;
    });
}

/** 把上游状态/头/体原样回给客户端（去掉逐跳头，补齐 request id） */
function writeResponse(res, upstream, options) {
  const opts = options || {};
  if (res.writableEnded) return;
  res.statusCode = upstream.status;
  const headers = upstream.headers || {};
  for (const [name, value] of Object.entries(headers)) {
    if (HOP_BY_HOP_HEADERS.indexOf(name.toLowerCase()) >= 0) continue;
    if (value !== undefined) res.setHeader(name, value);
  }
  if (opts.requestId) res.setHeader('X-Request-Id', opts.requestId);
  const isHead = String(opts.method || '').toUpperCase() === 'HEAD';
  const body = upstream.body || Buffer.alloc(0);
  if (!res.hasHeader('content-length') && !isHead) res.setHeader('Content-Length', String(body.length));
  res.end(isHead ? undefined : body);
}

/**
 * 上游不可用时的统一错误响应：
 *  - 连接失败/拒绝：HTTP 502，体里 code=503、message=detector_unavailable（任务书口径）；
 *  - 超时：HTTP 504，body code=504。
 */
function sendUpstreamError(res, err, requestId) {
  const isTimeout = Boolean(err && err.kind === 'timeout');
  const status = isTimeout ? 504 : 502;
  const details = {
    reason: isTimeout ? 'upstream_timeout' : 'upstream_unreachable',
    upstream_error: (err && err.message) || 'upstream error'
  };
  if (err && err.code) details.upstream_code = err.code;
  if (err && err.target_url) details.upstream_url = err.target_url;
  const body = limits.buildError(status, limits.ERROR_MESSAGES.DETECTOR_UNAVAILABLE, details, requestId);
  if (!isTimeout) body.code = 503; // 任务书要求连接失败以 503（detector_unavailable）语义告知
  limits.sendJson(res, status, body);
}

/** 拉取上游 JSON（/healthz 聚合用）：失败不抛异常，返回 {ok:false, error} */
function fetchJson(url, timeoutMs) {
  return forward({
    method: 'GET',
    url,
    headers: { accept: 'application/json' },
    body: null,
    timeoutMs
  })
    .then((result) => {
      const text = result.body.toString('utf8');
      let json = null;
      try {
        json = JSON.parse(text);
      } catch (err) {
        json = null;
      }
      return {
        ok: result.status >= 200 && result.status < 300 && json !== null,
        status: result.status,
        json,
        text
      };
    })
    .catch((err) => ({
      ok: false,
      status: 0,
      json: null,
      text: '',
      error: { kind: err.kind || 'protocol', code: err.code, message: err.message }
    }));
}

module.exports = {
  FORWARD_HEADERS,
  UpstreamError,
  toUpstreamError,
  buildTargetUrl,
  pickForwardHeaders,
  forward,
  proxyRequest,
  writeResponse,
  sendUpstreamError,
  fetchJson
};
