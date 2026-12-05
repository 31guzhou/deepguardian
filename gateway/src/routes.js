'use strict';
/**
 * routes.js — 路由表与匹配（职责：用纯函数集中定义方案 4.2 的 28 条路由，供网关与 node:test 共用）
 *
 * 约定：
 *  - pattern/target 中的 :name 为路径参数，target 里同名参数在转发时展开为具体值；
 *  - kind 取值只有 5 种：proxy（直通 Flask 同名路径）、proxy_internal（转 Flask /internal/*，
 *    由 proxy.js 追加 X-Internal-Token）、static_evidence（证据图静态代理）、health（网关自聚合）、
 *    not_implemented（恒定 501）。
 *  - 38 条 = 方案 4.2 表格 15 行按方法展开（21 条）+ deepfake 1 条 + 4.4/4.11 现行兼容路由 5 条 + /readyz 1 条
 *    + v2 阶段新增：异步单图 1 + 报告列表 1 + 证据包/复验 2 + 治理面 2 + stats/logs/objections/trace 等既有展开。
 */

const ROUTE_KINDS = Object.freeze(['proxy', 'proxy_internal', 'static_evidence', 'health', 'ready', 'not_implemented']);

/** 构造一条只读路由描述 */
function route(method, pattern, target, kind) {
  return Object.freeze({ method, pattern, target, kind });
}

const ROUTES = Object.freeze([
  // ---- 现行契约路由（方案 4.4 第 1-5 条 / 4.11 兼容层，行为逐字保留，直通 Flask legacy）----
  route('POST', '/upload', '/upload', 'proxy'),
  route('GET', '/uploads/:file', '/uploads/:file', 'proxy'),
  route('GET', '/detect', '/detect', 'proxy'),
  route('GET', '/test', '/test', 'proxy'),
  route('POST', '/upload_pro', '/upload_pro', 'proxy'),

  // ---- /v1 检测（方案 4.2 第 1-5 行，2026-11-29 起四模态全部转 internal）----
  route('POST', '/v1/detect/image', '/internal/detect/image', 'proxy_internal'),
  route('POST', '/v1/detect/image/async', '/v1/detect/image/async', 'proxy'),
  route('POST', '/v1/detect/batch', '/internal/detect/batch', 'proxy_internal'),
  route('POST', '/v1/detect/video', '/internal/detect/video', 'proxy_internal'),
  route('POST', '/v1/detect/audio', '/internal/detect/audio', 'proxy_internal'),
  route('POST', '/v1/detect/text', '/internal/detect/text', 'proxy_internal'),
  route('POST', '/v1/detect/deepfake', '/internal/detect/deepfake', 'proxy_internal'),

  // ---- 任务/报告/能力（方案 4.2 第 6-9 行）----
  route('GET', '/v1/task/:id', '/internal/task/:id', 'proxy_internal'),
  route('GET', '/v1/tasks', '/v1/tasks', 'proxy'),
  route('GET', '/v1/report/:id', '/internal/report/:id', 'proxy_internal'),
  route('GET', '/v1/agent/capabilities', '/internal/capabilities', 'proxy_internal'),

  // ---- 异议/统计/日志（方案 4.2 第 10-12 行；异议闭环 2026-12 补列表/详情/处理）----
  route('POST', '/v1/objection', '/v1/objection', 'proxy'),
  route('GET', '/v1/objections', '/v1/objections', 'proxy'),
  route('GET', '/v1/objection/:id', '/v1/objection/:id', 'proxy'),
  route('POST', '/v1/objection/:id', '/v1/objection/:id', 'proxy'),
  // ---- 内容溯源（来源线索 + 内容指纹 + 本租户跨提交比对）----
  route('POST', '/v1/trace', '/v1/trace', 'proxy'),
  route('POST', '/v1/client-error', '/v1/client-error', 'proxy'),
  route('GET', '/v1/stats', '/v1/stats', 'proxy'),
  route('GET', '/v1/logs', '/v1/logs', 'proxy'),

  // ---- 密钥管理（方案 4.2 第 13 行，"GET/POST/DELETE 两路径"展开为 5 条）----
  route('GET', '/v1/keys', '/v1/keys', 'proxy'),
  route('POST', '/v1/keys', '/v1/keys', 'proxy'),
  route('GET', '/v1/keys/:id', '/v1/keys/:id', 'proxy'),
  route('POST', '/v1/keys/:id', '/v1/keys/:id', 'proxy'),
  route('DELETE', '/v1/keys/:id', '/v1/keys/:id', 'proxy'),

  // ---- 前端登录（方案 4.2 第 14 行）----
  route('POST', '/v1/auth/login', '/v1/auth/login', 'proxy'),
  route('POST', '/v1/auth/refresh', '/v1/auth/refresh', 'proxy'),

  // ---- 报告列表（P2，读投影表）----
  route('GET', '/v1/reports', '/v1/reports', 'proxy'),

  // ---- 证据包与离线复验（P1）----
  route('GET', '/v1/bundles/:task', '/v1/bundles/:task', 'proxy'),
  route('POST', '/v1/bundles/:task/verify', '/v1/bundles/:task/verify', 'proxy'),

  // ---- 治理面（operator 角色；跨租户只读 + 按需重放）----
  route('GET', '/v1/admin/overview', '/v1/admin/overview', 'proxy'),
  route('GET', '/v1/admin/audit', '/v1/admin/audit', 'proxy'),
  route('POST', '/v1/admin/replay/:task', '/v1/admin/replay/:task', 'proxy'),

  // ---- 证据图（方案 4.2 第 15 行）：方案目标是对象存储/本地卷，当前统一代理到 Flask /evidence ----
  route('GET', '/evidence/:task/:file', '/evidence/:task/:file', 'static_evidence'),

  // ---- 健康聚合（方案 4.2 第 16 行）----
  route('GET', '/healthz', null, 'health'),
  // ---- 就绪探针（Phase B）：聚合上游 /readyz，未就绪回 503 ----
  route('GET', '/readyz', null, 'ready')
]);

/** 正则转义，防止 pattern 里的字面量被当成元字符 */
function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/** 把 /v1/task/:id 这类模式编译为正则 + 参数名列表 */
function compile(pattern) {
  const keys = [];
  const source = pattern
    .split('/')
    .map((segment) => {
      if (segment.length > 1 && segment.startsWith(':')) {
        keys.push(segment.slice(1));
        return '([^/]+)';
      }
      return escapeRegExp(segment);
    })
    .join('/');
  return { keys, regex: new RegExp('^' + source + '$') };
}

const COMPILED = Object.freeze(
  ROUTES.map((item) => Object.freeze(Object.assign({}, item, compile(item.pattern))))
);

/** 规范化请求路径：去查询串/哈希、合并重复斜杠、去尾部斜杠（不做解码，穿越由 limits.guardPath 拦截） */
function normalizePath(path) {
  if (typeof path !== 'string' || path === '') return '/';
  let value = path.split('?')[0].split('#')[0];
  if (!value.startsWith('/')) value = '/' + value;
  value = value.replace(/\/{2,}/g, '/');
  if (value.length > 1 && value.endsWith('/')) value = value.slice(0, -1);
  return value;
}

/** 参数段解码；非法百分号编码时保留原文，避免匹配抛异常 */
function decodeSegment(segment) {
  try {
    return decodeURIComponent(segment);
  } catch (err) {
    return segment;
  }
}

/** 返回 26 条路由表的只读副本（纯函数，可被 node:test 直接断言） */
function routeTable() {
  return ROUTES;
}

/** 按 method + path 匹配路由：命中返回 {route, params}，未命中返回 null */
function match(method, path) {
  if (typeof method !== 'string') return null;
  const upper = method.toUpperCase();
  const normalized = normalizePath(path);
  for (const item of COMPILED) {
    if (item.method !== upper) continue;
    const found = item.regex.exec(normalized);
    if (!found) continue;
    const params = {};
    item.keys.forEach((key, index) => {
      params[key] = decodeSegment(found[index + 1]);
    });
    return { route: item, params };
  }
  return null;
}

/** 把 target 里的 :name 展开成具体路径（参数值做 URI 编码，避免注入分隔符） */
function expandTarget(target, params) {
  if (!target) return null;
  const values = params || {};
  return target
    .split('/')
    .map((segment) => {
      if (segment.length > 1 && segment.startsWith(':')) {
        const name = segment.slice(1);
        return encodeURIComponent(values[name] === undefined ? '' : String(values[name]));
      }
      return segment;
    })
    .join('/');
}

/**
 * 解析一次请求：命中路由时给出 kind/target/status；未命中统一 404 not_found。
 * 恒 501 路由直接以 status=501 返回，便于 server/express 两种实现共用。
 */
function resolve(method, path) {
  const hit = match(method, path);
  if (!hit) {
    return {
      status: 404,
      kind: 'not_found',
      route: null,
      params: {},
      target: null,
      path: normalizePath(path)
    };
  }
  const item = hit.route;
  if (item.kind === 'health' || item.kind === 'ready') {
    return { status: 200, kind: item.kind, route: item, params: hit.params, target: null };
  }
  if (item.kind === 'not_implemented') {
    return { status: 501, kind: 'not_implemented', route: item, params: hit.params, target: null };
  }
  return {
    status: 200,
    kind: item.kind,
    route: item,
    params: hit.params,
    target: expandTarget(item.target, hit.params)
  };
}

/** 是否属于 /v1 业务 API（限流与鉴权边界用） */
function isApiPath(path) {
  return normalizePath(path) === '/v1' || normalizePath(path).startsWith('/v1/');
}

module.exports = {
  ROUTE_KINDS,
  routeTable,
  match,
  resolve,
  expandTarget,
  normalizePath,
  isApiPath
};
