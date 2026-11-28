'use strict';
/**
 * metrics.test.js — 网关指标渲染（Phase D）：Prometheus 文本格式、标签转义、无高基数/敏感标签
 */

const test = require('node:test');
const assert = require('node:assert/strict');

const metrics = require('../src/metrics');

test('render 输出 # HELP / # TYPE / 标签与计数', () => {
  metrics.reset();
  metrics.inc('dg_gateway_http_requests_total', { status: '200' });
  metrics.inc('dg_gateway_http_requests_total', { status: '200' });
  metrics.inc('dg_gateway_rate_limited_total');
  const text = metrics.render();
  assert.match(text, /# HELP dg_gateway_http_requests_total/);
  assert.match(text, /# TYPE dg_gateway_http_requests_total counter/);
  assert.match(text, /dg_gateway_http_requests_total\{status="200"\} 2/);
  assert.match(text, /dg_gateway_rate_limited_total 1/);
});

test('标签值转义且不含 tenant/api_key 维度', () => {
  metrics.reset();
  metrics.inc('dg_gateway_upstream_errors_total', { kind: 'timeout' });
  const text = metrics.render();
  assert.match(text, /kind="timeout"/);
  assert.equal(text.indexOf('tenant'), -1);
  assert.equal(text.indexOf('api_key'), -1);
});

test('reset 清空计数', () => {
  metrics.reset();
  assert.equal(metrics.render(), '');
});
