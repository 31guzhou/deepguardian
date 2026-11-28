'use strict';
/**
 * config.test.js — 网关侧生产门禁（A-14）与配置默认值
 */

const test = require('node:test');
const assert = require('node:assert');

const { validateConfig, DEV_INTERNAL_TOKEN } = require('../src/config');

test('dev 默认配置通过门禁', () => {
  const verdict = validateConfig({ env: 'dev' });
  assert.strictEqual(verdict.ok, true);
  assert.deepStrictEqual(verdict.failed, []);
});

test('非法 DG_ENV 直接失败（G-01）', () => {
  const verdict = validateConfig({
    env: 'prd',
    internalToken: 'strong-token',
    internalTokenExplicit: true,
    inferenceUrlExplicit: true
  });
  assert.strictEqual(verdict.ok, false);
  assert.ok(verdict.failed.indexOf('G-01') >= 0);
});

test('prod 默认开发令牌失败（G-02）', () => {
  const verdict = validateConfig({
    env: 'prod',
    internalToken: DEV_INTERNAL_TOKEN,
    internalTokenExplicit: true,
    inferenceUrlExplicit: true
  });
  assert.deepStrictEqual(verdict.failed, ['G-02']);
});

test('prod 未显式设置内部令牌失败（G-02）', () => {
  const verdict = validateConfig({
    env: 'prod',
    internalToken: 'strong-token',
    internalTokenExplicit: false,
    inferenceUrlExplicit: true
  });
  assert.deepStrictEqual(verdict.failed, ['G-02']);
});

test('prod 未显式设置推理地址失败（G-03）', () => {
  const verdict = validateConfig({
    env: 'prod',
    internalToken: 'strong-token',
    internalTokenExplicit: true,
    inferenceUrlExplicit: false
  });
  assert.deepStrictEqual(verdict.failed, ['G-03']);
});

test('prod 安全配置通过', () => {
  const verdict = validateConfig({
    env: 'prod',
    internalToken: 'strong-token',
    internalTokenExplicit: true,
    inferenceUrl: 'http://inference:8081',
    inferenceUrlExplicit: true
  });
  assert.strictEqual(verdict.ok, true);
  assert.deepStrictEqual(verdict.failed, []);
});
