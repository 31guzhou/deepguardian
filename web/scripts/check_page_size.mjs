#!/usr/bin/env node
// 页面行数门禁（v2 §1 目标：页面薄壳 ≤150、页面文件 ≤250 行）。
// 存量三页超限，用 allowlist 冻结当前行数：只许变小，新增页面一律 ≤250。
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const ROOT = new URL('../', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const PAGES = join(ROOT, 'src', 'pages');
const LIMIT = 250;

/** 存量豁免：W4b 已全部拆完（17/17 ≤250），清单为空；再出现超限即新增回归。 */
const GRANDFATHER = {};

const count = (path) => readFileSync(path, 'utf8').split('\n').length;

const files = readdirSync(PAGES, { withFileTypes: true })
  .filter((d) => d.isDirectory())
  .flatMap((d) => {
    const p = join(PAGES, d.name, 'index.tsx');
    try {
      return statSync(p).isFile() ? [p] : [];
    } catch {
      return [];
    }
  });

const fails = [];
const rows = files.map((p) => {
  const name = relative(PAGES, p).replace(/\\/g, '/');
  const lines = count(p);
  const frozen = GRANDFATHER[name];
  if (frozen === undefined && lines > LIMIT) {
    fails.push(`${name} 新增超限：${lines} > ${LIMIT}`);
  } else if (frozen !== undefined && lines > frozen) {
    fails.push(`${name} 存量变大：${lines} > 冻结值 ${frozen}（W4b 只许拆小）`);
  }
  return { name, lines, frozen };
});

rows.sort((a, b) => b.lines - a.lines);
for (const r of rows.slice(0, 8)) {
  const tag = r.frozen === undefined ? (r.lines > LIMIT ? 'FAIL' : 'OK  ') : '冻结';
  console.log(`  ${tag} ${String(r.lines).padStart(5)} 行  ${r.name}`);
}
const over = rows.filter((r) => r.lines > LIMIT).length;
console.log(`\n页面文件 ${rows.length} 个，超 ${LIMIT} 行 ${over} 个（均为存量冻结），门禁上限 ${LIMIT} 行`);

if (fails.length) {
  fails.forEach((f) => console.error(`FAIL ${f}`));
  process.exit(1);
}
console.log('结果: PASS（无新增超限页，存量未变大）');