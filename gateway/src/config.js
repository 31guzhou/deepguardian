'use strict';
/**
 * config.js — 网关配置（职责：从环境变量读取端口/上游/令牌/上限/限流等参数并给出开发默认值）
 */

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

/** 去掉 URL 末尾斜杠，避免拼接出 // 路径 */
function stripTrailingSlash(url) {
  return String(url).replace(/\/+$/, '');
}

const config = Object.freeze({
  // 版本号来自 package.json，healthz 与启动日志共用
  version: pkg.version,
  // 上游 Flask 推理服务（内网 8081）
  inferenceUrl: stripTrailingSlash(strEnv('DG_INFERENCE_URL', 'http://127.0.0.1:8081')),
  // 网关监听端口（方案 4.1：对外唯一入口 8080）
  port: intEnv('DG_GATEWAY_PORT', 8080),
  // 监听地址：默认仅回环；局域网演示可设 0.0.0.0（DEPLOY.md 4.10 节）
  host: strEnv('DG_GATEWAY_HOST', '127.0.0.1'),
  // 网关注入给 Flask /internal/* 的共享令牌（生产必须替换）
  internalToken: strEnv('DG_INTERNAL_TOKEN', 'dg-internal-dev-token'),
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
  // 访问日志开关（默认关闭，避免测试输出噪声）
  logRequests: strEnv('DG_GATEWAY_LOG', '0') === '1'
});

module.exports = config;
