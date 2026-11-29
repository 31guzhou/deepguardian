'use strict';
/**
 * static_web.js — 前端同源托管（职责：把构建好的 web/dist 由网关 :8080 直接出页面，免 CORS/免 5173）
 *
 * 设计边界：
 * - 只接管 GET/HEAD，且仅当请求路径不在 /v1、/internal、/evidence 之内（业务路由仍由 routes.js 决定）；
 * - 命中文件即回，未命中且浏览器要 HTML 时回 index.html（SPA 前端路由）；
 * - 目录不存在 => enabled=false，行为与未接入前完全一致（404 not_found 由调用方兜底）；
 * - 一切路径都做 resolve 后前缀校验，%2e%2e 与反斜杠穿越一律拒绝。
 */

const fs = require('fs');
const path = require('path');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.map': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.eot': 'application/vnd.ms-fontobject',
  '.txt': 'text/plain; charset=utf-8'
};

/** 业务前缀：这些路径永不交给静态层 */
const RESERVED_PREFIXES = ['/v1/', '/internal/', '/evidence/'];
const RESERVED_EXACT = ['/v1', '/internal', '/evidence', '/healthz', '/readyz', '/metrics', '/upload'];

function isReserved(pathname) {
  if (RESERVED_EXACT.indexOf(pathname) >= 0) return true;
  return RESERVED_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

function contentType(file) {
  return MIME[path.extname(file).toLowerCase()] || 'application/octet-stream';
}

/** distDir 可用时返回 resolve 后的根，否则 null（目录缺失/不是目录） */
function resolveRoot(distDir) {
  if (!distDir) return null;
  try {
    const root = path.resolve(distDir);
    const stat = fs.statSync(root);
    if (!stat.isDirectory()) return null;
    if (!fs.existsSync(path.join(root, 'index.html'))) return null;
    return root;
  } catch (err) {
    return null;
  }
}

function safeJoin(root, pathname) {
  let rel = pathname.replace(/\\/g, '/');
  try {
    rel = decodeURIComponent(rel);
  } catch (err) {
    return null;
  }
  if (rel.indexOf('\0') >= 0 || rel.indexOf('..') >= 0) return null;
  const target = path.resolve(root, '.' + (rel.startsWith('/') ? rel : '/' + rel));
  if (target !== root && !target.startsWith(root + path.sep)) return null;
  return target;
}

function fileFor(root, pathname) {
  const target = safeJoin(root, pathname);
  if (!target) return null;
  try {
    const stat = fs.statSync(target);
    if (stat.isFile()) return target;
    if (stat.isDirectory()) {
      const index = path.join(target, 'index.html');
      if (fs.existsSync(index)) return index;
    }
  } catch (err) {
    return null;
  }
  return null;
}

/**
 * 尝试静态响应；命中返回 true，未命中返回 false（调用方继续按 404/SPA 兜底）。
 * @param {{method:string, headers:object}} req
 * @param {object} res node:http ServerResponse
 * @param {string} pathname 已规范化的路径（无查询串）
 * @param {{distDir:string}} options
 */
function serve(req, res, pathname, options) {
  const opts = options || {};
  if (req.method !== 'GET' && req.method !== 'HEAD') return false;
  if (isReserved(pathname)) return false;
  const root = resolveRoot(opts.distDir);
  if (!root) return false;

  let file = fileFor(root, pathname);
  if (!file && pathname !== '/') {
    // 无扩展名视为前端路由，回 SPA 入口；有扩展名说明是真缺失（不掩盖 404）
    if (path.extname(pathname)) return false;
    file = path.join(root, 'index.html');
  }
  if (!file) return false;

  const body = fs.readFileSync(file);
  const ext = path.extname(file).toLowerCase();
  const isHashedAsset = file.indexOf(path.join(root, 'assets') + path.sep) === 0;
  res.statusCode = 200;
  res.setHeader('Content-Type', contentType(file));
  res.setHeader('Content-Length', String(body.length));
  res.setHeader('Cache-Control', isHashedAsset ? 'public, max-age=31536000, immutable' : 'no-cache');
  if (req.method === 'HEAD') {
    res.end();
    return true;
  }
  res.end(body);
  return true;
}

module.exports = { serve, isReserved, resolveRoot, contentType, MIME };
