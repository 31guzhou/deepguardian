'use strict';
/**
 * routes.test.js — 路由表单测（职责：断言方案 4.2 的路由齐全、参数解析正确、501/404 语义固定）
 */

const test = require('node:test');
const assert = require('node:assert/strict');
const routes = require('../src/routes');

const VALID_KINDS = new Set(['proxy', 'proxy_internal', 'static_evidence', 'health', 'ready', 'not_implemented']);

// 40 条期望表：4.2 表格按方法展开 21 条 + deepfake 1 条 + 4.4/4.11 现行兼容路由 5 条 + /readyz 1 条
// + 异议闭环 3 条（列表/详情/处理）+ 内容溯源 1 条 + 客户端错误上报 1 条
// + 证据包 2 条（P1）+ 报告列表 1 条（P2）+ 异步单图 1 条 + 治理面 3 条（operator 总览/审计/重放）
const EXPECTED = [
  'POST /upload',
  'GET /uploads/:file',
  'GET /detect',
  'GET /test',
  'POST /upload_pro',
  'POST /v1/detect/image',
  'POST /v1/detect/image/async',
  'POST /v1/detect/batch',
  'POST /v1/detect/video',
  'POST /v1/detect/audio',
  'POST /v1/detect/text',
  'POST /v1/detect/deepfake',
  'GET /v1/task/:id',
  'GET /v1/tasks',
  'GET /v1/report/:id',
  'GET /v1/bundles/:task',
  'POST /v1/bundles/:task/verify',
  'GET /v1/reports',
  'GET /v1/agent/capabilities',
  'POST /v1/objection',
  'GET /v1/objections',
  'GET /v1/objection/:id',
  'POST /v1/objection/:id',
  'POST /v1/trace',
  'POST /v1/client-error',
  'GET /v1/stats',
  'GET /v1/logs',
  'GET /v1/keys',
  'POST /v1/keys',
  'GET /v1/keys/:id',
  'POST /v1/keys/:id',
  'DELETE /v1/keys/:id',
  'POST /v1/auth/login',
  'POST /v1/auth/refresh',
  'GET /v1/admin/overview',
  'GET /v1/admin/audit',
  'POST /v1/admin/replay/:task',
  'GET /evidence/:task/:file',
  'GET /healthz',
  'GET /readyz'
];

test('路由表恰好 40 条且与方案 4.2 期望表逐条一致', () => {
  const table = routes.routeTable();
  assert.equal(table.length, 40);
  const actual = table.map((item) => item.method + ' ' + item.pattern).sort();
  assert.deepEqual(actual, EXPECTED.slice().sort());
});

test('每条路由字段完整，kind 仅取 5 种合法值', () => {
  const table = routes.routeTable();
  const signatures = new Set();
  for (const item of table) {
    assert.equal(typeof item.method, 'string');
    assert.ok(['GET', 'POST', 'DELETE'].includes(item.method), '未预期的方法: ' + item.method);
    assert.equal(typeof item.pattern, 'string');
    assert.ok(item.pattern.startsWith('/'), 'pattern 必须以 / 开头: ' + item.pattern);
    assert.ok(VALID_KINDS.has(item.kind), '非法 kind: ' + item.kind);
    if (item.kind === 'health' || item.kind === 'ready' || item.kind === 'not_implemented') {
      assert.equal(item.target, null, item.pattern + ' 不该有转发目标');
    } else {
      assert.equal(typeof item.target, 'string');
      assert.ok(item.target.startsWith('/'), item.pattern + ' 的 target 必须是路径');
    }
    const signature = item.method + ' ' + item.pattern;
    assert.ok(!signatures.has(signature), '重复路由: ' + signature);
    signatures.add(signature);
  }
});

test('match 解析 /v1/task/:id 并映射为 /internal/task/:id', () => {
  const hit = routes.match('GET', '/v1/task/9f2c-task-id');
  assert.ok(hit);
  assert.equal(hit.route.kind, 'proxy_internal');
  assert.equal(hit.route.pattern, '/v1/task/:id');
  assert.deepEqual(hit.params, { id: '9f2c-task-id' });
  assert.equal(routes.expandTarget(hit.route.target, hit.params), '/internal/task/9f2c-task-id');
});

test('match 解析 /v1/report/:id（format 查询串不影响匹配）', () => {
  const hit = routes.match('GET', '/v1/report/r-001?format=html');
  assert.ok(hit);
  assert.equal(hit.route.kind, 'proxy_internal');
  assert.deepEqual(hit.params, { id: 'r-001' });
  assert.equal(routes.expandTarget(hit.route.target, hit.params), '/internal/report/r-001');
});

test('match 解析 /evidence/:task/:file 两段参数（静态证据代理）', () => {
  const hit = routes.match('GET', '/evidence/t-42/deep_heatmap.png');
  assert.ok(hit);
  assert.equal(hit.route.kind, 'static_evidence');
  assert.deepEqual(hit.params, { task: 't-42', file: 'deep_heatmap.png' });
  assert.equal(routes.expandTarget(hit.route.target, hit.params), '/evidence/t-42/deep_heatmap.png');
});

test('参数值做 URI 编码，避免注入路径分隔符', () => {
  const hit = routes.match('GET', '/v1/task/a%2Fb');
  assert.ok(hit);
  assert.deepEqual(hit.params, { id: 'a/b' });
  assert.equal(routes.expandTarget(hit.route.target, hit.params), '/internal/task/a%2Fb');
});

test('四模态检测全部转 internal（2026-11-29 起 audio/text 不再恒 501）', () => {
  for (const path of ['/v1/detect/video', '/v1/detect/audio', '/v1/detect/text', '/v1/detect/deepfake']) {
    const resolved = routes.resolve('POST', path);
    assert.equal(resolved.kind, 'proxy_internal', path);
    assert.equal(resolved.target, '/internal' + path.slice('/v1'.length), path);
  }
});

test('未知 /v1/* 路径为 404 not_found', () => {
  for (const path of ['/v1/nope', '/v1/detect/unknown', '/v1/task', '/v1/report']) {
    assert.equal(routes.match('GET', path), null, path + ' 不该命中路由');
    const resolved = routes.resolve('GET', path);
    assert.equal(resolved.status, 404, path + ' 应为 404');
    assert.equal(resolved.kind, 'not_found');
  }
});

test('方法不匹配时同样 404（不返回 405，符号表无 method_not_allowed）', () => {
  assert.equal(routes.match('GET', '/v1/detect/image'), null);
  assert.equal(routes.resolve('GET', '/v1/detect/image').status, 404);
  assert.equal(routes.resolve('POST', '/v1/tasks').status, 404);
});

test('match 支持大小写方法名、重复斜杠与尾斜杠归一', () => {
  assert.ok(routes.match('get', '/healthz'));
  assert.ok(routes.match('GET', '//v1//tasks/'));
  assert.deepEqual(routes.match('GET', '/v1/tasks/').params, {});
});

test('路由表只读，外部无法篡改', () => {
  assert.ok(Object.isFrozen(routes.routeTable()));
  assert.ok(Object.isFrozen(routes.routeTable()[0]));
  assert.throws(() => {
    routes.routeTable().push({ method: 'GET', pattern: '/x', target: '/x', kind: 'proxy' });
  });
});

test('isApiPath 只覆盖 /v1 前缀', () => {
  assert.equal(routes.isApiPath('/v1/detect/image'), true);
  assert.equal(routes.isApiPath('/v1'), true);
  assert.equal(routes.isApiPath('/v10/detect/image'), false);
  assert.equal(routes.isApiPath('/upload'), false);
  assert.equal(routes.isApiPath('/healthz'), false);
});

