// 体积预算（v2 I8）：报告模式永远退出 0；--enforce 为 CI 门禁（W4 起启用）。
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { join } from 'node:path';

const DIST = new URL('../dist/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const KB = 1024;
// 目标见 docs/FRONTEND_V2.md §1；entry 含首屏全部同步依赖，chunk 为单路由上限。
const BUDGET = { entry: 180 * KB, chunk: 60 * KB, css: 40 * KB };
const enforce = process.argv.includes('--enforce');

const gzip = (buf) => gzipSync(buf, { level: 9 }).length;

function walk(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((d) =>
    d.isDirectory() ? walk(join(dir, d.name)) : [join(dir, d.name)],
  );
}

let html;
try {
  html = readFileSync(join(DIST, 'index.html'), 'utf8');
} catch {
  console.error(`[budget] 未找到 dist/index.html，先运行 npm run build`);
  process.exit(1);
}
const entrySrc = /<script[^>]+src="([^"]+\.js)"/.exec(html)?.[1];
if (!entrySrc) {
  console.error('[budget] index.html 中没有入口 script');
  process.exit(1);
}
const entryName = entrySrc.split('/').pop();

const rows = walk(DIST)
  .filter((f) => /\.(js|css)$/.test(f))
  .map((f) => {
    const raw = statSync(f).size;
    return { name: f.slice(DIST.length).replace(/\\/g, '/'), raw, gz: gzip(readFileSync(f)) };
  })
  .sort((a, b) => b.gz - a.gz);

console.log(`[budget] dist=${DIST}`);
for (const r of rows) {
  console.log(`  ${r.name.padEnd(44)} raw ${(r.raw / KB).toFixed(1).padStart(6)} KB  gzip ${(r.gz / KB).toFixed(1).padStart(6)} KB`);
}

const entry = rows.find((r) => r.name.endsWith(entryName));
const js = rows.filter((r) => r.name.endsWith('.js'));
const css = rows.filter((r) => r.name.endsWith('.css'));
const fails = [];
if (entry && entry.gz > BUDGET.entry) fails.push(`entry ${entry.name} ${(entry.gz / KB).toFixed(1)} KB > ${BUDGET.entry / KB} KB`);
for (const r of js) if (r !== entry && r.gz > BUDGET.chunk) fails.push(`chunk ${r.name} ${(r.gz / KB).toFixed(1)} KB > ${BUDGET.chunk / KB} KB`);
for (const r of css) if (r.gz > BUDGET.css) fails.push(`css ${r.name} ${(r.gz / KB).toFixed(1)} KB > ${BUDGET.css / KB} KB`);

if (fails.length) {
  console.log(`\n[budget] 超预算 ${fails.length} 项：`);
  fails.forEach((f) => console.log(`  FAIL ${f}`));
} else {
  console.log('\n[budget] 全部在预算内');
}
if (enforce && fails.length) process.exit(1);
console.log(`[budget] mode=${enforce ? 'enforce' : 'report'}（目标 entry≤180 / chunk≤60 / css≤40 KB gzip）`);