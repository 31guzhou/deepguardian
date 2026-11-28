'use strict';
/**
 * metrics.js — 网关进程内指标（Phase D）：零依赖 Prometheus 文本，标签基数受控。
 *
 * 只暴露网关侧三个指标；路径/租户/key 一律不进标签（防基数爆炸与敏感信息泄漏）。
 */

const counters = new Map();

const HELP = {
  dg_gateway_http_requests_total: 'Gateway HTTP requests by status',
  dg_gateway_rate_limited_total: 'Requests rejected by token bucket (429)',
  dg_gateway_upstream_errors_total: 'Upstream proxy errors by kind'
};

function escapeLabel(value) {
  return String(value).replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, ' ');
}

function keyOf(name, labels) {
  const pairs = Object.keys(labels || {})
    .sort()
    .map((key) => key + '="' + escapeLabel(labels[key]) + '"');
  return name + '|' + pairs.join(',');
}

function inc(name, labels, amount) {
  const key = keyOf(name, labels);
  counters.set(key, (counters.get(key) || 0) + (amount === undefined ? 1 : Number(amount)));
}

function render() {
  const byName = new Map();
  for (const [key, value] of counters.entries()) {
    const index = key.indexOf('|');
    const name = key.slice(0, index);
    const labels = key.slice(index + 1);
    if (!byName.has(name)) byName.set(name, []);
    byName.get(name).push({ labels, value });
  }
  const lines = [];
  for (const name of Array.from(byName.keys()).sort()) {
    lines.push('# HELP ' + name + ' ' + (HELP[name] || name.replace(/_/g, ' ')));
    lines.push('# TYPE ' + name + ' counter');
    const rows = byName.get(name).sort((a, b) => (a.labels < b.labels ? -1 : a.labels > b.labels ? 1 : 0));
    for (const row of rows) {
      const braced = row.labels ? '{' + row.labels + '}' : '';
      lines.push(name + braced + ' ' + row.value);
    }
  }
  return lines.length ? lines.join('\n') + '\n' : '';
}

function send(res) {
  if (res.writableEnded) return;
  const body = render();
  res.statusCode = 200;
  res.setHeader('Content-Type', 'text/plain; version=0.0.4; charset=utf-8');
  res.setHeader('Content-Length', Buffer.byteLength(body));
  res.end(body);
}

function reset() {
  counters.clear();
}

module.exports = { inc, render, send, reset, HELP };
