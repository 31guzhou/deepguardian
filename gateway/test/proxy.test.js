'use strict';
/**
 * proxy.test.js — 转发头白名单回归（P0-0：客户端身份头不得透传给 Flask /internal）
 */

const test = require('node:test');
const assert = require('node:assert');

const proxy = require('../src/proxy');
const routes = require('../src/routes');

const IDENTITY_HEADERS = ['x-tenant-id', 'x-api-key-id', 'x-dg-quota-consumed'];

test('身份头不在转发白名单', () => {
  for (const name of IDENTITY_HEADERS) {
    assert.strictEqual(proxy.FORWARD_HEADERS.indexOf(name), -1, name + ' 不应被透传');
  }
});

test('pickForwardHeaders 丢弃客户端伪造的身份头', () => {
  const out = proxy.pickForwardHeaders(
    {
      'content-type': 'multipart/form-data; boundary=x',
      'x-api-key': 'dgk_test',
      'x-request-id': 'req-1',
      'x-tenant-id': '00000000-0000-0000-0000-000000000001',
      'x-api-key-id': 'fake-key-id',
      'x-dg-quota-consumed': '1'
    },
    { requestId: 'req-1' }
  );
  assert.deepStrictEqual(Object.keys(out).sort(), ['content-type', 'x-api-key', 'x-request-id']);
});

test('内部令牌只由网关注入，客户端同名头被覆盖', () => {
  const out = proxy.pickForwardHeaders(
    { 'x-internal-token': 'client-forged' },
    { internal: true, internalToken: 'gateway-real-token' }
  );
  assert.strictEqual(out['x-internal-token'], 'gateway-real-token');
});

test('转发头白名单仍是 5 项且不含配额捷径', () => {
  assert.strictEqual(proxy.FORWARD_HEADERS.length, 5);
  assert.strictEqual(proxy.FORWARD_HEADERS.indexOf('x-dg-quota-consumed'), -1);
});

test('/v1/detect/* 仍全部走 internal（Phase B 后路由数 40，新增异步单图/报告列表/证据包/治理面/客户端错误）', () => {
  assert.strictEqual(routes.routeTable().length, 40);
  for (const path of ['/v1/detect/image', '/v1/detect/video', '/v1/detect/audio', '/v1/detect/text', '/v1/detect/deepfake']) {
    const hit = routes.resolve('POST', path);
    assert.strictEqual(hit.kind, 'proxy_internal', path);
    assert.ok(hit.target.indexOf('/internal/detect/') === 0, path);
  }
});

test('治理面路由走直通代理（operator 鉴权在 Flask）', () => {
  for (const path of ['/v1/admin/overview', '/v1/admin/audit']) {
    const hit = routes.resolve('GET', path);
    assert.strictEqual(hit.kind, 'proxy', path);
    assert.strictEqual(hit.target, path);
  }
  const replay = routes.resolve('POST', '/v1/admin/replay/abc-123');
  assert.strictEqual(replay.kind, 'proxy');
  assert.strictEqual(replay.target, '/v1/admin/replay/abc-123');
});
