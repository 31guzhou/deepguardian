'use strict';
/**
 * limits.test.js — 边界防护单测（职责：覆盖体量上限 413、路径穿越拦截、令牌桶放行/拒绝与统一错误体）
 */

const test = require('node:test');
const assert = require('node:assert/strict');
const { Readable } = require('node:stream');
const limits = require('../src/limits');

const MAX = 524288000;

/** 最小响应替身：记录状态、头与正文，用于验证 sendJson/sendError */
function fakeResponse() {
  const headers = {};
  return {
    statusCode: 200,
    writableEnded: false,
    body: '',
    status(n) {
      this.statusCode = n;
      return this;
    },
    setHeader(name, value) {
      headers[name.toLowerCase()] = value;
    },
    hasHeader(name) {
      return Object.prototype.hasOwnProperty.call(headers, name.toLowerCase());
    },
    headers,
    end(text) {
      this.body = text === undefined ? '' : String(text);
      this.writableEnded = true;
    }
  };
}

test('buildError 统一错误体：code=HTTP 状态、message 符号名、request_id、data=null', () => {
  const body = limits.buildError(413, 'payload_too_large', { max_content_length: MAX }, 'req-1');
  assert.equal(body.code, 413);
  assert.equal(body.message, 'payload_too_large');
  assert.equal(body.request_id, 'req-1');
  assert.equal(body.data, null);
  assert.deepEqual(body.details, { max_content_length: MAX });
  // 未传 request_id 时自动生成 UUID
  assert.match(limits.buildError(400, 'invalid_request').request_id, /^[0-9a-f-]{36}$/);
});

test('sendError 输出 JSON 错误体并带 X-Request-Id', () => {
  const res = fakeResponse();
  limits.sendError(res, 429, 'rate_limited', { per_min: 60 }, 'req-429', { 'Retry-After': '2' });
  assert.equal(res.statusCode, 429);
  assert.equal(res.headers['content-type'], 'application/json; charset=utf-8');
  assert.equal(res.headers['x-request-id'], 'req-429');
  assert.equal(res.headers['retry-after'], '2');
  const parsed = JSON.parse(res.body);
  assert.equal(parsed.code, 429);
  assert.equal(parsed.message, 'rate_limited');
  assert.equal(parsed.request_id, 'req-429');
  assert.deepEqual(parsed.details, { per_min: 60 });
});

test('checkContentLength：超过上限 413，等于上限与缺失/非法不拦', () => {
  const tooLarge = limits.checkContentLength({ 'content-length': String(MAX + 1) }, MAX);
  assert.ok(tooLarge);
  assert.equal(tooLarge.status, 413);
  assert.equal(tooLarge.message, 'payload_too_large');
  assert.equal(tooLarge.details.content_length, MAX + 1);

  assert.equal(limits.checkContentLength({ 'content-length': String(MAX) }, MAX), null);
  assert.equal(limits.checkContentLength({}, MAX), null);
  assert.equal(limits.checkContentLength({ 'content-length': 'not-a-number' }, MAX), null);
  assert.equal(limits.checkContentLength({ 'content-length': '-1' }, MAX), null);
});

test('guardPath 拦截 .. / %2e%2e / 反斜杠 / NUL 字节（400 path_traversal）', () => {
  const badPaths = [
    '/v1/../etc/passwd',
    '/v1/%2e%2e/etc/passwd',
    '/v1/%2E%2E%2Fetc/passwd',
    '/v1/..%5cetc/passwd',
    '/v1/..\\etc\\passwd',
    '/evidence/t/%00/deep_mask.png',
    '/v1/task/a..b'
  ];
  for (const raw of badPaths) {
    const guarded = limits.guardPath(raw);
    assert.equal(guarded.ok, false, raw + ' 应被拦截');
    assert.equal(guarded.status, 400);
    assert.equal(guarded.message, 'path_traversal');
  }
});

test('guardPath 放行合法路径并做规范化（合并斜杠/去尾斜杠/保留查询串外的路径）', () => {
  assert.deepEqual(limits.guardPath('/v1/detect/image'), { ok: true, path: '/v1/detect/image' });
  assert.deepEqual(limits.guardPath('/v1//tasks/'), { ok: true, path: '/v1/tasks' });
  assert.deepEqual(limits.guardPath('/evidence/t-1/deep_mask.png'), {
    ok: true,
    path: '/evidence/t-1/deep_mask.png'
  });
  assert.deepEqual(limits.guardPath('/v1/report/r-1?format=html'), { ok: true, path: '/v1/report/r-1' });
  assert.deepEqual(limits.guardPath(''), { ok: true, path: '/' });
});

test('令牌桶：burst=20 放行 20 次，第 21 次拒绝并给出 retry_after', () => {
  const limiter = new limits.TokenBucketLimiter({ perMin: 60, burst: 20 });
  const t0 = 1700000000000;
  for (let i = 0; i < 20; i += 1) {
    const verdict = limiter.take('key-a', t0);
    assert.equal(verdict.allowed, true, '第 ' + (i + 1) + ' 次应放行');
  }
  const denied = limiter.take('key-a', t0);
  assert.equal(denied.allowed, false);
  assert.ok(denied.retry_after_s >= 1 && denied.retry_after_s <= 2, 'retry_after 应为 1-2 秒');
  assert.equal(denied.remaining, 0);
});

test('令牌桶：按 DG_RATE_PER_MIN 匀速补充（60/min -> 每秒 1 个）', () => {
  const limiter = new limits.TokenBucketLimiter({ perMin: 60, burst: 20 });
  const t0 = 1700000000000;
  for (let i = 0; i < 20; i += 1) limiter.take('key-b', t0);
  assert.equal(limiter.take('key-b', t0).allowed, false);
  // 1 秒后补 1 个令牌
  assert.equal(limiter.take('key-b', t0 + 1000).allowed, true);
  assert.equal(limiter.take('key-b', t0 + 1000).allowed, false);
  // 再等 1 秒又能放行 1 个
  assert.equal(limiter.take('key-b', t0 + 2000).allowed, true);
});

test('令牌桶：不同 key 互相独立，补充不超过容量上限', () => {
  const limiter = new limits.TokenBucketLimiter({ perMin: 60, burst: 5 });
  const t0 = 1000;
  for (let i = 0; i < 5; i += 1) assert.equal(limiter.take('k1', t0).allowed, true);
  assert.equal(limiter.take('k1', t0).allowed, false);
  assert.equal(limiter.take('k2', t0).allowed, true, 'k2 不受 k1 影响');
  // 10 分钟后最多补满到 burst=5，不会无限增长
  for (let i = 0; i < 5; i += 1) assert.equal(limiter.take('k1', t0 + 600000).allowed, true);
  assert.equal(limiter.take('k1', t0 + 600000).allowed, false);
});

test('clientKey 优先 api key 并只保留哈希前缀（不落明文）', () => {
  const key = 'dgk_0123456789abcdef0123456789abcdef';
  const first = limits.clientKey({ 'x-api-key': key }, '127.0.0.1');
  const second = limits.clientKey({ 'x-api-key': key }, '10.0.0.2');
  assert.equal(first, second, '同一 key 不同 IP 应命中同一限流桶');
  assert.ok(first.startsWith('key:'));
  assert.equal(first.includes(key), false, '不得保存明文 key');
  assert.notEqual(limits.clientKey({ 'x-api-key': key + 'x' }, '127.0.0.1'), first);

  const bearer = limits.clientKey({ authorization: 'Bearer abc.def.ghi' }, '127.0.0.1');
  assert.ok(bearer.startsWith('jwt:'));
  assert.ok(!bearer.includes('abc.def.ghi'));

  assert.equal(limits.clientKey({}, '192.0.2.9'), 'ip:192.0.2.9');
  assert.equal(limits.clientKey({ 'x-forwarded-for': '203.0.113.5, 10.0.0.1' }, '10.0.0.1'), 'ip:203.0.113.5');
});

test('readBody：正常读完返回 Buffer', async () => {
  const stream = Readable.from([Buffer.from('abcd'), Buffer.from('ef')]);
  const result = await limits.readBody(stream, 100);
  assert.equal(result.ok, true);
  assert.equal(result.bytes, 6);
  assert.equal(result.body.toString(), 'abcdef');
});

test('readBody：超过上限立即返回 413（不把超大体收进内存）', async () => {
  const stream = Readable.from([Buffer.from('0123456789')]);
  const result = await limits.readBody(stream, 4);
  assert.equal(result.ok, false);
  assert.equal(result.status, 413);
  assert.equal(result.message, 'payload_too_large');
  assert.equal(result.details.max_content_length, 4);
});
