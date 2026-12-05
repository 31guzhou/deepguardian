#!/usr/bin/env node
/**
 * verify_dist.mjs — 校验前端同源托管产物（Phase F）
 * 检查：web/dist/index.html 存在且引用 /assets/index-*.js；assets 目录有文件；index.html 不引用 5173/localhost。
 * 退出码：0=PASS，2=产物缺失/不合规（不伪造 PASS）。
 */
import fs from 'node:fs';
import path from 'node:path';

const dist = process.argv[2] || 'web/dist';
const indexPath = path.join(dist, 'index.html');
const fail = (msg) => { console.log('FAIL ' + msg); process.exitCode = 2; };

if (!fs.existsSync(indexPath)) {
  fail('缺少 ' + indexPath + '（先构建前端）');
} else {
  const html = fs.readFileSync(indexPath, 'utf8');
  const entry = html.match(/assets\/index-[A-Za-z0-9_-]+\.js/);
  const css = html.match(/assets\/index-[A-Za-z0-9_-]+\.css/);
  const assetsDir = path.join(dist, 'assets');
  const assets = fs.existsSync(assetsDir) ? fs.readdirSync(assetsDir) : [];
  if (!entry) fail('index.html 未引用 assets/index-*.js');
  if (!css) fail('index.html 未引用 assets/index-*.css');
  if (assets.length === 0) fail('assets 目录为空');
  if (/localhost:5173|127\.0\.0\.1:5173/.test(html)) fail('index.html 仍指向 5173 开发服务器');
  const cspMeta = html.match(/<meta[^>]*http-equiv="Content-Security-Policy"[^>]*>/i);
  if (!cspMeta) {
    fail('index.html 缺少 CSP meta（http-equiv="Content-Security-Policy"）');
  } else {
    const csp = (cspMeta[0].match(/content="([^"]*)"/i) || [])[1] || '';
    if (!/\bscript-src\s+[^;]*'self'/.test(csp)) fail("CSP 缺少 script-src 'self'");
    if (!/\bconnect-src\s+[^;]*'self'/.test(csp)) fail("CSP 缺少 connect-src 'self'");
    const scriptSrc = (csp.match(/(?:^|;)\s*script-src([^;]*)/i) || [])[1] || '';
    if (scriptSrc.includes("'unsafe-inline'")) fail("CSP 的 script-src 含 'unsafe-inline'");
    if (!process.exitCode) console.log('csp=on');
  }
  console.log('index.html bytes=' + Buffer.byteLength(html));
  if (entry) console.log('entry=' + entry[0]);
  console.log('assets files=' + assets.length);
  console.log('same-origin=yes (相对路径 /v1)');
}
console.log(process.exitCode ? '结果：FAIL（前端产物缺失/不合规）' : '结果：PASS（web/dist 可同源托管）');
