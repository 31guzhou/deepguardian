'use strict';
/**
 * express_app.js — 真 Express 4 实现（职责：用 express + multer(memoryStorage) + http-proxy-middleware 实现与 server.js 等价的路由、上传暂存与健康聚合）
 *
 * 说明：本机离线无法 npm install（无 registry），此文件只保证 node --check 通过，未实跑，全部行为标"待核查"。
 * 路由仍由 routes.js 的 26 条表驱动，转发细节与零依赖 server.js 共用 proxy.js / limits.js。
 */

const crypto = require('crypto');
const config = require('./config');
const routes = require('./routes');
const proxy = require('./proxy');
const limits = require('./limits');
const metrics = require('./metrics');
const staticWeb = require('./static_web');

const startedAt = Date.now();
// 客户端只需鉴权与链路头；租户/配额等身份头由网关内部派生，不允许浏览器自填
const ALLOW_HEADERS = 'Content-Type, X-Api-Key, Authorization, X-Request-Id';
const ALLOW_METHODS = 'GET, POST, DELETE, OPTIONS';

/** CORS + 预检 204（白名单来自 DG_CORS_ORIGINS） */
function corsMiddleware(req, res, next) {
  const origin = req.headers.origin;
  if (origin) {
    res.setHeader('Vary', 'Origin');
    if (config.corsOrigins.indexOf(origin) >= 0) {
      res.setHeader('Access-Control-Allow-Origin', origin);
    }
  }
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
  next();
}

/** 生成/透传 request id（同时写响应头与 req.requestId） */
function requestIdMiddleware(req, res, next) {
  req.requestId = limits.requestIdOf(req);
  res.setHeader('X-Request-Id', req.requestId);
  next();
}

/** 路径穿越拦截：.. / 反斜杠 / NUL 一律 400 path_traversal */
function pathGuardMiddleware(req, res, next) {
  const guarded = limits.guardPath(req.originalUrl || req.url);
  if (!guarded.ok) {
    limits.sendError(res, guarded.status, guarded.message, guarded.details, req.requestId);
    return;
  }
  req.normalizedPath = guarded.path;
  next();
}

/** 请求体上限：Content-Length 超限直接 413，不进入解析器也不读体 */
function bodyLimitMiddleware(req, res, next) {
  const tooLarge = limits.checkContentLength(req.headers, config.maxContentLength);
  if (tooLarge) {
    res.setHeader('Connection', 'close');
    limits.sendError(res, tooLarge.status, tooLarge.message, tooLarge.details, req.requestId);
    res.once('finish', () => {
      if (!req.destroyed) req.destroy();
    });
    return;
  }
  next();
}

/** /v1 每 key 令牌桶限流（超限 429 + Retry-After） */
function rateLimitMiddleware(req, res, next) {
  const verdict = limiter.take(limits.clientKey(req.headers, req.socket && req.socket.remoteAddress));
  res.setHeader('X-RateLimit-Limit', String(config.effectiveRatePerMin(config)));
  if (!verdict.allowed) {
    metrics.inc('dg_gateway_rate_limited_total');
    limits.sendError(
      res,
      429,
      limits.ERROR_MESSAGES.RATE_LIMITED,
      { per_min: config.ratePerMin, burst: config.rateBurst },
      req.requestId,
      { 'Retry-After': String(verdict.retry_after_s) }
    );
    return;
  }
  res.setHeader('X-RateLimit-Remaining', String(verdict.remaining));
  next();
}

/** 清洗 multipart 字段名/文件名里的引号与换行，避免头部注入 */
function sanitizePart(value) {
  return String(value == null ? '' : value)
    .replace(/[\r\n]/g, ' ')
    .replace(/"/g, '\\"');
}

/** 把 multer 暂存的字段与文件重新编码成 multipart，交给 proxy.js 转发给 Flask */
function encodeMultipart(fields, files) {
  const boundary = '----dg' + crypto.randomUUID().replace(/-/g, '');
  const parts = [];
  const push = (chunk) => parts.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(String(chunk), 'utf8'));

  for (const [name, value] of Object.entries(fields || {})) {
    if (value === undefined || value === null) continue;
    const values = Array.isArray(value) ? value : [value];
    for (const item of values) {
      push('--' + boundary + '\r\n');
      push('Content-Disposition: form-data; name="' + sanitizePart(name) + '"\r\n\r\n');
      push(item);
      push('\r\n');
    }
  }
  for (const file of files || []) {
    const filename = sanitizePart(String(file.originalname || 'upload.bin').split(/[\\/]/).pop());
    push('--' + boundary + '\r\n');
    push(
      'Content-Disposition: form-data; name="' +
        sanitizePart(file.fieldname) +
        '"; filename="' +
        filename +
        '"\r\n'
    );
    push('Content-Type: ' + (file.mimetype || 'application/octet-stream') + '\r\n\r\n');
    push(file.buffer || Buffer.alloc(0));
    push('\r\n');
  }
  push('--' + boundary + '--\r\n');
  return { contentType: 'multipart/form-data; boundary=' + boundary, body: Buffer.concat(parts) };
}

/** 取请求已解析的体：Buffer 原样用，JSON/urlencoded 对象重新序列化 */
function collectBody(req) {
  if (Buffer.isBuffer(req.body)) return { body: req.body, contentType: null };
  if (req.body && typeof req.body === 'object' && Object.keys(req.body).length > 0) {
    return { body: Buffer.from(JSON.stringify(req.body), 'utf8'), contentType: 'application/json' };
  }
  return { body: null, contentType: null };
}

/** 取原始查询串（含 ?） */
function queryOf(req) {
  const url = req.originalUrl || req.url || '';
  const index = url.indexOf('?');
  return index >= 0 ? url.slice(index) : '';
}

/** 聚合健康：并行取 Flask /healthz 与网关自身信息，任一失败标 degraded（与 server.js 同口径） */
async function collectHealth() {
  const [upstream, gateway] = await Promise.all([
    proxy.fetchJson(config.inferenceUrl + '/healthz', config.healthTimeoutMs),
    Promise.resolve({
      port: config.port,
      uptime_ms: Date.now() - startedAt,
      version: config.version
    })
  ]);
  if (upstream.ok) {
    const inference = Object.assign({}, upstream.json, { reachable: true });
    if (!inference.status) inference.status = 'ok';
    return { status: 'ok', gateway, inference };
  }
  return {
    status: 'degraded',
    gateway,
    inference: {
      status: 'unreachable',
      reachable: false,
      upstream_url: config.inferenceUrl + '/healthz',
      upstream_http_status: upstream.status || null,
      error: upstream.error || { kind: 'protocol', message: 'invalid upstream health payload' }
    }
  };
}

/** 就绪聚合（Phase B）：上游 /readyz ready 才算 ready */
async function collectReady() {
  const upstream = await proxy.fetchJson(config.inferenceUrl + '/readyz', config.healthTimeoutMs);
  const ready = Boolean(upstream.ok && upstream.json && upstream.json.status === 'ready');
  return {
    status: ready ? 'ready' : 'not_ready',
    gateway: { port: config.port, uptime_ms: Date.now() - startedAt, version: config.version,
               instances: config.instances },
    inference: upstream.json || { status: 'unreachable', reachable: false }
  };
}

/** 上游不可用统一回 502/504（与 server.js 一致） */
function upstreamFailure(res, err, requestId) {
  metrics.inc('dg_gateway_upstream_errors_total', { kind: (err && err.kind) || 'protocol' });
  if (res.headersSent) {
    res.destroy();
    return;
  }
  proxy.sendUpstreamError(res, err, requestId);
}

// 进程内限流器（与 server.js 各自一份，Express 版只在单进程内生效；多实例按副本数折算）
const limiter = new limits.TokenBucketLimiter({
  perMin: config.effectiveRatePerMin(config),
  burst: config.effectiveBurst(config)
});

/**
 * 创建 Express app。
 * @param {{express?:Function, multer?:Function, hpm?:object}} deps 便于将来用假依赖做单测
 */
function createApp(deps) {
  const injected = deps || {};
  const express = injected.express || require('express');
  const multer = injected.multer || require('multer');
  const hpm = injected.hpm || require('http-proxy-middleware');
  const createProxyMiddleware = hpm.createProxyMiddleware;

  const app = express();
  app.disable('x-powered-by');
  app.set('trust proxy', true);

  // multer 内存暂存：batch 最多 50 个文件（方案 4.1 "上传暂存"，A18 4.1.2.2 上限 50）
  const imageUpload = multer({
    storage: multer.memoryStorage(),
    limits: { files: 1, fileSize: config.maxContentLength, fields: 20 }
  });
  const batchUpload = multer({
    storage: multer.memoryStorage(),
    limits: { files: config.maxBatchFiles, fileSize: config.maxContentLength, fields: 20 }
  });
  const rawParser = express.raw({ type: () => true, limit: config.maxContentLength });

  app.use(corsMiddleware);
  app.use(requestIdMiddleware);
  // /metrics（Phase D）：可选内部端点，不进路由表
  app.get('/metrics', (req, res) => {
    if (!config.metricsEnabled) {
      limits.sendError(res, 404, limits.ERROR_MESSAGES.NOT_FOUND, { path: '/metrics' }, req.requestId);
      return;
    }
    metrics.send(res);
  });
  app.use((req, res, next) => {
    if (req.path === '/metrics') return next();
    res.once('finish', () => metrics.inc('dg_gateway_http_requests_total', { status: String(res.statusCode) }));
    next();
  });
  app.use(pathGuardMiddleware);
  app.use(bodyLimitMiddleware);
  // express.json 只解析 JSON；multipart 交给 multer，其余交给逐路由 rawParser 或流式代理
  app.use(express.json({ limit: config.maxContentLength, type: ['application/json', 'application/*+json'] }));
  app.use('/v1', rateLimitMiddleware);

  /** 转发前统一组装 options（target 参数已展开、查询串已保留） */
  const forwardOptions = (route, req, headers, body) => ({
    method: req.method,
    path: routes.expandTarget(route.target, req.params || {}),
    query: queryOf(req),
    headers: headers || req.headers,
    body: body || null,
    internal: route.kind === 'proxy_internal',
    requestId: req.requestId
  });

  /** multer 暂存路由：字段 + 文件重新编码 multipart 后转发 */
  function stagedHandler(route) {
    return async (req, res) => {
      const encoded = encodeMultipart(req.body, req.files || []);
      const headers = Object.assign({}, req.headers, { 'content-type': encoded.contentType });
      try {
        const upstream = await proxy.proxyRequest(config, forwardOptions(route, req, headers, encoded.body));
        proxy.writeResponse(res, upstream, { requestId: req.requestId, method: req.method });
      } catch (err) {
        upstreamFailure(res, err, req.requestId);
      }
    };
  }

  /** 缓冲转发路由：JSON 体重新序列化，raw/无体直通 */
  function bufferedHandler(route) {
    return async (req, res) => {
      const collected = collectBody(req);
      const headers = collected.contentType
        ? Object.assign({}, req.headers, { 'content-type': collected.contentType })
        : req.headers;
      try {
        const upstream = await proxy.proxyRequest(
          config,
          forwardOptions(route, req, headers, collected.body)
        );
        proxy.writeResponse(res, upstream, { requestId: req.requestId, method: req.method });
      } catch (err) {
        upstreamFailure(res, err, req.requestId);
      }
    };
  }

  /** /evidence/* 走 http-proxy-middleware 流式代理到 Flask（GET 静态资源，无请求体） */
  function evidenceProxy() {
    return createProxyMiddleware({
      target: config.inferenceUrl,
      changeOrigin: false,
      ws: false,
      proxyTimeout: config.proxyTimeoutMs,
      timeout: config.proxyTimeoutMs,
      onProxyReq: (proxyReq, req) => {
        if (req.requestId) proxyReq.setHeader('X-Request-Id', req.requestId);
      },
      onError: (err, req, res) => upstreamFailure(res, proxy.toUpstreamError(err, 'evidence'), req.requestId)
    });
  }

  /** 恒 501 路由（audio/text） */
  function notImplementedHandler(route) {
    return (req, res) => {
      limits.sendError(
        res,
        501,
        limits.ERROR_MESSAGES.NOT_IMPLEMENTED,
        {
          method: req.method,
          path: req.normalizedPath || req.path,
          reason: 'modality_not_implemented',
          route: route.pattern
        },
        req.requestId
      );
    };
  }

  /** /healthz 聚合 */
  app.get('/healthz', async (req, res) => {
    const health = await collectHealth();
    limits.sendJson(res, 200, health, { 'Cache-Control': 'no-store' });
  });

  /** /readyz 就绪（Phase B） */
  app.get('/readyz', async (req, res) => {
    const ready = await collectReady();
    limits.sendJson(res, ready.status === 'ready' ? 200 : 503, ready, { 'Cache-Control': 'no-store' });
  });

  // 逐条注册 routeTable（/healthz 与 /readyz 上面已单独注册，这里跳过）
  for (const route of routes.routeTable()) {
    if (route.kind === 'health' || route.kind === 'ready') continue;
    const method = route.method.toLowerCase();
    let chain;
    if (route.kind === 'not_implemented') {
      chain = [notImplementedHandler(route)];
    } else if (route.kind === 'static_evidence') {
      chain = [evidenceProxy()];
    } else if (route.pattern === '/v1/detect/image') {
      // multer 内存暂存（单文件）后重编码转发
      chain = [imageUpload.any(), stagedHandler(route)];
    } else if (route.pattern === '/v1/detect/batch') {
      // multer 内存暂存（≤50 文件）后重编码转发；超过 50 -> LIMIT_FILE_COUNT
      chain = [batchUpload.array('files', config.maxBatchFiles), stagedHandler(route)];
    } else if (route.pattern === '/upload' || route.pattern === '/upload_pro') {
      // 现行 legacy 路由：原始 multipart 原样透传（行为不变）
      chain = [rawParser, bufferedHandler(route)];
    } else {
      chain = [bufferedHandler(route)];
    }
    app[method](route.pattern, ...chain);
  }

  // 未命中路由：先试前端同源托管（web/dist），再 404 not_found（与 server.js 一致）
  app.use((req, res) => {
    if (staticWeb.serve(req, res, req.normalizedPath || req.path, { distDir: config.webDist })) return;
    limits.sendError(
      res,
      404,
      limits.ERROR_MESSAGES.NOT_FOUND,
      { method: req.method, path: req.path },
      req.requestId
    );
  });

  // 统一异常出口：multer 错误按语义映射，其余 500 internal_error
  app.use((err, req, res, next) => {
    if (err && err.name === 'MulterError') {
      const mapping = {
        LIMIT_FILE_SIZE: [413, limits.ERROR_MESSAGES.PAYLOAD_TOO_LARGE],
        LIMIT_FILE_COUNT: [422, 'batch_too_large'],
        LIMIT_UNEXPECTED_FILE: [400, limits.ERROR_MESSAGES.INVALID_REQUEST],
        LIMIT_PART_COUNT: [400, limits.ERROR_MESSAGES.INVALID_REQUEST],
        LIMIT_FIELD_KEY: [400, limits.ERROR_MESSAGES.INVALID_REQUEST],
        LIMIT_FIELD_VALUE: [400, limits.ERROR_MESSAGES.INVALID_REQUEST],
        LIMIT_FIELD_COUNT: [400, limits.ERROR_MESSAGES.INVALID_REQUEST]
      };
      const mapped = mapping[err.code] || [400, limits.ERROR_MESSAGES.INVALID_REQUEST];
      limits.sendError(res, mapped[0], mapped[1], { multer: err.code, field: err.field }, req.requestId);
      return;
    }
    if (res.headersSent) {
      next(err);
      return;
    }
    limits.sendError(
      res,
      500,
      limits.ERROR_MESSAGES.INTERNAL_ERROR,
      { error: (err && err.message) || 'unknown' },
      req.requestId
    );
  });

  return app;
}

/** 启动 Express 网关 */
function start() {
  // DG_ENV=prod 时先过生产门禁（A-14），违规直接退出
  const verdict = config.validateConfig(config);
  if (!verdict.ok) {
    console.error('[gateway] 生产配置门禁未通过（DG_ENV=' + verdict.env + '）: ' + verdict.failed.join(', '));
    process.exit(1);
  }
  const server = createApp().listen(config.port, config.host, () => {
    console.log(
      '[gateway] Express 4 实现已启动 http://' +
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

module.exports = { createApp, start, collectHealth, collectReady };
