'use strict';
/**
 * static_web / 同源托管测试（Phase F）：网关在未命中路由时用 web/dist 出页面，API 路径不受影响。
 * 通过 DG_WEB_DIST 指向临时 dist，再起真实 http server 发请求验证。
 */
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');

const dist = fs.mkdtempSync(path.join(os.tmpdir(), 'dg-web-'));
fs.mkdirSync(path.join(dist, 'assets'), { recursive: true });
fs.writeFileSync(path.join(dist, 'index.html'), '<!doctype html><title>DG</title><div id="root">DG-INDEX</div>');
fs.writeFileSync(path.join(dist, 'assets', 'app-abc123.js'), 'export const x = 1;');
process.env.DG_WEB_DIST = dist;

const server = require('../src/server');
const staticWeb = require('../src/static_web');
const config = require('../src/config');
// 聚合运行时 config 可能已被其它测试文件加载，这里直接改成本次临时 dist（server 每次请求读 config.webDist）
config.webDist = dist;

let srv;
let base;

test.before(async () => {
  srv = server.createServer();
  await new Promise((resolve) => srv.listen(0, '127.0.0.1', resolve));
  base = 'http://127.0.0.1:' + srv.address().port;
});

test.after(() => {
  srv.close();
  fs.rmSync(dist, { recursive: true, force: true });
});

function get(pathname, method) {
  return new Promise((resolve, reject) => {
    const req = http.request(base + pathname, { method: method || 'GET' }, (res) => {
      const chunks = [];
      res.on('data', (c) => chunks.push(c));
      res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: Buffer.concat(chunks).toString('utf8') }));
    });
    req.on('error', reject);
    req.end();
  });
}

test('GET / 返回 dist/index.html', async () => {
  const res = await get('/');
  assert.equal(res.status, 200);
  assert.match(res.headers['content-type'], /text\/html/);
  assert.match(res.body, /DG-INDEX/);
  assert.equal(res.headers['cache-control'], 'no-cache');
});

test('hash 资源带 immutable 长缓存', async () => {
  const res = await get('/assets/app-abc123.js');
  assert.equal(res.status, 200);
  assert.match(res.headers['content-type'], /javascript/);
  assert.match(res.headers['cache-control'], /immutable/);
});

test('前端路由（无扩展名）回 SPA 入口', async () => {
  const res = await get('/p-free_detect');
  assert.equal(res.status, 200);
  assert.match(res.body, /DG-INDEX/);
});

test('缺失的带扩展名文件不掩盖 404', async () => {
  const res = await get('/assets/missing.png');
  assert.equal(res.status, 404);
  assert.match(res.body, /not_found/);
});

test('/v1 业务路径不被静态层接管（仍是 not_found）', async () => {
  const res = await get('/v1/unknown');
  assert.equal(res.status, 404);
  assert.match(res.body, /not_found/);
});

test('非 GET/HEAD 不托管静态', async () => {
  const res = await get('/', 'POST');
  assert.equal(res.status, 404);
});

test('保留前缀判定：/healthz、/evidence/ 不进静态层', () => {
  assert.equal(staticWeb.isReserved('/healthz'), true);
  assert.equal(staticWeb.isReserved('/evidence/t/f.png'), true);
  assert.equal(staticWeb.isReserved('/v1/detect/image'), true);
  assert.equal(staticWeb.isReserved('/p-home'), false);
});

test('dist 目录不存在时静态层关闭', () => {
  assert.equal(staticWeb.resolveRoot(path.join(dist, 'not-exist')), null);
});
