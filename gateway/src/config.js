'use strict';
/**
 * config.js — 网关配置（职责：从环境变量读取端口/上游/令牌/上限/限流等参数并给出开发默认值）
 *
 * Phase A 生产门禁：DG_ENV=prod 时 validateConfig 必须通过，否则启动即退出（A-14）。
 */

const path = require('path');
const pkg = require('../package.json');

/** 读取非负整型环境变量，非法或缺失时回落到缺省值 */
function intEnv(name, fallback) {
  const raw = process.env[name];
  if (raw === undefined || raw === '') return fallback;
  const value = Number.parseInt(raw, 10);
  return Number.isFinite(value) && value >= 0 ? value : fallback;
}

/** 读取字符串环境变量，缺失/空白时回落到缺省值 */
function strEnv(name, fallback) {
  const raw = process.env[name];
  return raw === undefined || raw.trim() === '' ? fallback : raw.trim();
}

/** 读取布尔环境变量（1/true/yes/on 与 0/false/no/off），非法或缺失回落到缺省值 */
function boolEnv(name, fallback) {
  const raw = process.env[name];
  if (raw === undefined || raw.trim() === '') return fallback;
  const low = raw.trim().toLowerCase();
  if (['1', 'true', 'yes', 'on'].indexOf(low) >= 0) return true;
  if (['0', 'false', 'no', 'off'].indexOf(low) >= 0) return false;
  return fallback;
}

/** 环境变量是否被显式设置（非空） */
function envExplicit(name) {
  const raw = process.env[name];
  return raw !== undefined && raw.trim() !== '';
}

/** 去掉 URL 末尾斜杠，避免拼接出 // 路径 */
function stripTrailingSlash(url) {
  return String(url).replace(/\/+$/, '');
}

const DEV_INTERNAL_TOKEN = 'dg-internal-dev-token';
const VALID_ENVS = ['dev', 'prod'];

const config = Object.freeze({
  // 版本号来自 package.json，healthz 与启动日志共用
  version: pkg.version,
  // 运行环境（Phase A）：prod 触发网关侧生产门禁
  env: strEnv('DG_ENV', 'dev').toLowerCase(),
  // 网关副本数语义（Phase B：限流/预算按副本数折算）
  instances: Math.max(1, intEnv('DG_INSTANCES', 1)),
  // /metrics 开关（Phase D）
  metricsEnabled: boolEnv('DG_METRICS_ENABLED', true),
  // 上游 Flask 推理服务（内网 8081）
  inferenceUrl: stripTrailingSlash(strEnv('DG_INFERENCE_URL', 'http://127.0.0.1:8081')),
  inferenceUrlExplicit: envExplicit('DG_INFERENCE_URL'),
  // 网关监听端口（方案 4.1：对外唯一入口 8080）
  port: intEnv('DG_GATEWAY_PORT', 8080),
  // 监听地址：默认仅回环；局域网演示可设 0.0.0.0（DEPLOY.md 4.10 节）
  host: strEnv('DG_GATEWAY_HOST', '127.0.0.1'),
  // 网关注入给 Flask /internal/* 的共享令牌（生产必须替换）
  internalToken: strEnv('DG_INTERNAL_TOKEN', DEV_INTERNAL_TOKEN),
  internalTokenExplicit: envExplicit('DG_INTERNAL_TOKEN'),
  // 请求体上限 500 MB（现行契约 MAX_CONTENT_LENGTH，不得改动）
  maxContentLength: intEnv('DG_MAX_CONTENT_LENGTH', 524288000),
  // CORS 白名单，逗号分隔
  corsOrigins: Object.freeze(
    strEnv('DG_CORS_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173')
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
  ),
  // 每 key 每分钟令牌桶速率（方案 4.7 初值 60）
  ratePerMin: intEnv('DG_RATE_PER_MIN', 60),
  // 每 key 令牌桶容量（允许的瞬时突发）
  rateBurst: intEnv('DG_RATE_BURST', 20),
  // 转发超时 120s（config.yaml server.request_timeout_s）
  proxyTimeoutMs: intEnv('DG_PROXY_TIMEOUT_MS', 120000),
  // /healthz 聚合时探测上游的超时，避免健康检查被拖死
  healthTimeoutMs: intEnv('DG_HEALTH_TIMEOUT_MS', 3000),
  // 批量上限（A18 4.1.2.2 与 p-api_doc:215）
  maxBatchFiles: 50,
  // 前端同源托管（web/dist 由网关直接出页面；目录不存在时静态层自动关闭，行为不变）
  webDist: strEnv('DG_WEB_DIST', path.resolve(__dirname, '../../web/dist')),
  // 访问日志开关（默认关闭，避免测试输出噪声）
  logRequests: strEnv('DG_GATEWAY_LOG', '0') === '1'
});

/**
 * 网关侧生产门禁（A-14）：DG_ENV=prod 时必须显式设置安全的内部令牌与推理地址。
 * @param {object} cfg 可注入配置对象（测试用）；缺省用本模块的 config
 * @returns {{env:string, ok:boolean, failed:string[], warned:string[]}}
 */
/** 多实例折算（Phase B）：每副本限流 = ceil(perMin/instances)，burst 同理 */
function effectiveRatePerMin(cfg) {
  const c = cfg || config;
  const instances = Math.max(1, Number(c.instances) || 1);
  return Math.max(1, Math.ceil((Number(c.ratePerMin) || 60) / instances));
}

function effectiveBurst(cfg) {
  const c = cfg || config;
  const instances = Math.max(1, Number(c.instances) || 1);
  return Math.max(1, Math.ceil((Number(c.rateBurst) || 20) / instances));
}

function validateConfig(cfg) {
  const c = cfg || config;
  const env = String(c.env || 'dev').toLowerCase();
  const failed = [];
  const warned = [];
  if (VALID_ENVS.indexOf(env) < 0) failed.push('G-01');
  if (env === 'prod') {
    const token = String(c.internalToken || '');
    if (!token || token === DEV_INTERNAL_TOKEN || !c.internalTokenExplicit) failed.push('G-02');
    if (!c.inferenceUrlExplicit) failed.push('G-03');
  }
  return { env, ok: failed.length === 0, failed, warned };
}

module.exports = Object.assign({}, config, {
  validateConfig,
  effectiveRatePerMin,
  effectiveBurst,
  DEV_INTERNAL_TOKEN
});
