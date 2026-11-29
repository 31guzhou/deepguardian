'use strict';
/**
 * server.js — 零依赖网关运行器（职责：只用 node:http 实现与 express_app.js 等价的 8080 网关，供离线环境真实启动验收）
 */

const http = require('http');
const config = require('./config');
const routes = require('./routes');
const proxy = require('./proxy');
const limits = require('./limits');
const metrics = require('./metrics');
const staticWeb = require('./static_web');

const startedAt = Date.now();
// 进程内令牌桶：多实例时按副本数折算（Phase B：ceil(perMin/instances)）
const limiter = new limits.TokenBucketLimiter({
  perMin: config.effectiveRatePerMin(config),
  burst: config.effectiveBurst(config)
});

// CORS 允许的请求头与方法（前端 services/api.ts 只用这些）
// 客户端只需鉴权与链路头；租户/配额等身份头由网关内部派生，不允许浏览器自填
const ALLOW_HEADERS = 'Content-Type, X-Api-Key, Authorization, X-Request-Id';
const ALLOW_METHODS = 'GET, POST, DELETE, OPTIONS';

/** 按白名单回 CORS 头；预检请求统一 204（origin 不在白名单时不回 ACAO，由浏览器拦截） */
function applyCors(req, res) {
  const origin = req.headers.origin;
  if (!origin) return;
  res.setHeader('Vary', 'Origin');
  if (config.corsOrigins.indexOf(origin) >= 0) {
    res.setHeader('Access-Control-Allow-Origin', origin);
  }
}

/** 取原始查询串（含 ?），转发时原样带上 */
function queryOf(url) {
  const index = typeof url === 'string' ? url.indexOf('?') : -1;
  return index >= 0 ? url.slice(index) : '';
}

/** 聚合健康信息：并行取上游 /healthz 与网关自身信息，任一失败标 degraded */
async function buildHealth() {
  const gateway = {
    port: config.port,
    uptime_ms: Date.now() - startedAt,
    version: config.version
  };
  const upstream = await proxy.fetchJson(config.inferenceUrl + '/healthz', config.healthTimeoutMs);
  let inference;
  let status = 'ok';
  if (upstream.ok) {
    // 上游 JSON 整体作为摘要，尽量保留 Flask /healthz 的通道/存储/资产字段
    inference = Object.assign({}, upstream.json, { reachable: true });
    if (!inference.status) inference.status = 'ok';
  } else {
    status = 'degraded';
    inference = {
      status: 'unreachable',
      reachable: false,
      upstream_url: config.inferenceUrl + '/healthz',
      upstream_http_status: upstream.status || null,
      error: upstream.error || { kind: 'protocol', message: 'invalid upstream health payload' }
    };
  }
  return { status, gateway, inference };
}

/** 处理一次请求：CORS -> 路径穿越 -> 体量上限 -> 路由 -> 限流 -> 读体 -> 转发 */
async function handleRequest(req, res) {
  const requestId = limits.requestIdOf(req);
  const startedMs = Date.now();
  res.setHeader('X-Request-Id', requestId);
  applyCors(req, res);

  // 预检请求直接 204（不必进入路由与限流）
  if (req.method === 'OPTIONS') {
    res.statusCode = 204;
    res.setHeader('Access-Control-Max-Age', '600');
    if (req.headers['access-control-request-method']) {
      res.setHeader('Access-Control-Allow-Methods', ALLOW_METHODS);
      res.setHeader('Access-Control-Allow-Headers', ALLOW_HEADERS);
    }
    res.end();
    return;
  }

  // 1) 路径规范化 + 路径穿越拦截（..、反斜杠、NUL）
  const guarded = limits.guardPath(req.url);
  if (!guarded.ok) {
    limits.sendError(res, guarded.status, guarded.message, guarded.details, requestId);
    return;
  }
  const path = guarded.path;
  const query = queryOf(req.url);

  // 2) 请求体上限：Content-Length 超限立即 413，不读体
  const tooLarge = limits.checkContentLength(req.headers, config.maxContentLength);
  if (tooLarge) {
    limits.sendError(res, tooLarge.status, tooLarge.message, tooLarge.details, requestId, {
      Connection: 'close'
    });
    res.once('finish', () => {
      // 响应写完后主动断开，避免客户端继续上传 500MB
      if (!req.destroyed) req.destroy();
    });
    return;
  }

  // /metrics（Phase D）：可选内部端点，直接短路，不进路由表、不计自身请求
  if (path === '/metrics' && config.metricsEnabled) {
    metrics.send(res);
    return;
  }

  // 3) 路由匹配（未知路径统一 404；audio/text 恒 501）
  const resolved = routes.resolve(req.method, path);
  if (resolved.kind === 'not_found') {
    // 前端同源托管（Phase F）：非 API 路径先尝试 web/dist，未命中再 404
    if (staticWeb.serve(req, res, path, { distDir: config.webDist })) {
      metrics.inc('dg_gateway_http_requests_total', { status: String(res.statusCode) });
      return;
    }
    limits.sendError(res, 404, limits.ERROR_MESSAGES.NOT_FOUND, { method: req.method, path }, requestId);
    return;
  }
  if (resolved.kind === 'health') {
    const health = await buildHealth();
    // HTTP 恒 200，依赖状态体现在 body.status（ok|degraded），便于运维脚本稳定解析
    limits.sendJson(res, 200, health, { 'Cache-Control': 'no-store' });
    return;
  }
  if (resolved.kind === 'ready') {
    const ready = await buildReady();
    const code = ready.status === 'ready' ? 200 : 503;
    limits.sendJson(res, code, ready, { 'Cache-Control': 'no-store' });
    return;
  }
  if (resolved.kind === 'not_implemented') {
    limits.sendError(
      res,
      501,
      limits.ERROR_MESSAGES.NOT_IMPLEMENTED,
      { method: req.method, path, reason: 'modality_not_implemented', route: resolved.route.pattern },
      requestId
    );
    return;
  }

  // 4) /v1 业务路径每 key 每分钟令牌桶（进程内；多实例不共享，Redis dg:rl 待核查）
  if (routes.isApiPath(path)) {
    const verdict = limiter.take(limits.clientKey(req.headers, req.socket && req.socket.remoteAddress));
    res.setHeader('X-RateLimit-Limit', String(config.effectiveRatePerMin(config)));
    if (!verdict.allowed) {
      metrics.inc('dg_gateway_rate_limited_total');
      limits.sendError(
        res,
        429,
        limits.ERROR_MESSAGES.RATE_LIMITED,
        { per_min: config.effectiveRatePerMin(config), burst: config.effectiveBurst(config) },
        requestId,
        { 'Retry-After': String(verdict.retry_after_s) }
      );
      return;
    }
    res.setHeader('X-RateLimit-Remaining', String(verdict.remaining));
  }

  // 5) 读请求体（流式累加，超过上限 413；零依赖版不解析 multipart，批量数量校验交给 Flask）
  let body = null;
  const hasBody = req.method !== 'GET' && req.method !== 'HEAD';
  if (hasBody) {
    const read = await limits.readBody(req, config.maxContentLength);
    if (!read.ok) {
      limits.sendError(res, read.status, read.message, read.details, requestId);
      return;
    }
    body = read.body;
  }

  // 6) 转发（proxy_internal 由 proxy.js 追加 X-Internal-Token；响应状态/头/体原样回传）
  try {
    const upstream = await proxy.proxyRequest(config, {
      method: req.method,
      path: resolved.target,
      query,
      headers: req.headers,
      body,
      internal: resolved.kind === 'proxy_internal',
      requestId
    });
    proxy.writeResponse(res, upstream, { requestId, method: req.method });
  } catch (err) {
    // Flask 不可达 -> 502/503；超时 -> 504；两种都不会让进程崩溃
    metrics.inc('dg_gateway_upstream_errors_total', { kind: (err && err.kind) || 'protocol' });
    proxy.sendUpstreamError(res, err, requestId);
  } finally {
    metrics.inc('dg_gateway_http_requests_total', { status: String(res.statusCode) });
    if (config.logRequests) {
      const elapsed = Date.now() - startedMs;
      console.log('[gateway] ' + req.method + ' ' + path + ' -> ' + res.statusCode + ' ' + elapsed + 'ms');
    }
  }
}

/** 就绪聚合（Phase B）：上游 /readyz 200 且 status=ready 才算 ready */
async function buildReady() {
  const upstream = await proxy.fetchJson(config.inferenceUrl + '/readyz', config.healthTimeoutMs);
  const ready = Boolean(upstream.ok && upstream.json && upstream.json.status === 'ready');
  return {
    status: ready ? 'ready' : 'not_ready',
    gateway: { port: config.port, uptime_ms: Date.now() - startedAt, version: config.version,
               instances: config.instances },
    inference: upstream.json || {
      status: 'unreachable',
      reachable: false,
      upstream_url: config.inferenceUrl + '/readyz',
      upstream_http_status: upstream.status || null,
      error: upstream.error || null
    }
  };
}

/** 创建 http.Server（不自动 listen，便于测试与复用） */
function createServer() {
  return http.createServer((req, res) => {
    handleRequest(req, res).catch((err) => {
      if (res.writableEnded) return;
      limits.sendError(
        res,
        500,
        limits.ERROR_MESSAGES.INTERNAL_ERROR,
        { error: (err && err.message) || 'unknown' },
        limits.requestIdOf(req)
      );
    });
  });
}

/** 启动监听并打印一行启动信息 */
function start() {
  // DG_ENV=prod 时先过生产门禁（A-14），违规直接退出
  const verdict = config.validateConfig(config);
  if (!verdict.ok) {
    console.error('[gateway] 生产配置门禁未通过（DG_ENV=' + verdict.env + '）: ' + verdict.failed.join(', '));
    process.exit(1);
  }
  const server = createServer();
  server.listen(config.port, config.host, () => {
    console.log(
      '[gateway] 零依赖 http 实现已启动 http://' +
        config.host +
        ':' +
        config.port +
        '（上游 ' +
        config.inferenceUrl +
        '，version ' +
        config.version +
        '）'
    );
  });
  return server;
}

if (require.main === module) {
  start();
}

module.exports = { createServer, start, buildHealth, buildReady };
