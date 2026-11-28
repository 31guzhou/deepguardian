#!/usr/bin/env node
/**
 * verify_no_fake.mjs —— 假数据残留检查（零依赖，node 直接跑）
 *
 * 用法（在仓库根 D:\all\2-DG 下）：
 *   node DG/web/scripts/verify_no_fake.mjs
 *
 * 扫描范围：DG/web/src 下所有 .ts/.tsx/.js/.jsx
 * 必须为 0 的计数任一非 0 -> exit 1；否则 exit 0 并打印 PASS 清单。
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, extname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const WEB_ROOT = resolve(HERE, "..");
const SRC_ROOT = resolve(WEB_ROOT, "src");
const EXTENSIONS = new Set([".ts", ".tsx", ".js", ".jsx"]);

function walk(dir, out) {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    let stat;
    try {
      stat = statSync(full);
    } catch {
      continue;
    }
    if (stat.isDirectory()) {
      walk(full, out);
    } else if (EXTENSIONS.has(extname(name))) {
      out.push(full);
    }
  }
  return out;
}

const files = walk(SRC_ROOT, []);
if (files.length === 0) {
  console.error("FAIL: 未在 " + SRC_ROOT + " 找到任何 .ts/.tsx/.js/.jsx 文件");
  process.exit(1);
}

const CHECKS = [
  {
    id: "math-random",
    label: "Math.random",
    note: "检测/证据/进度路径必须为 0（真假、置信度、进度均由接口返回）",
    regex: /Math\.random/g,
  },
  {
    id: "stats-array",
    label: "[98.5, 1.2, 0.3]",
    note: "假状态统计数组（改为 GET /v1/stats 的 success/failed）",
    regex: /98\.5\s*,\s*1\.2\s*,\s*0\.3/g,
  },
  {
    id: "api-domain",
    label: "api.deepguardian.com",
    note: "不存在的域名（改为 VITE_API_BASE_URL）",
    regex: /api\.deepguardian\.com/g,
  },
  {
    id: "fake-hash",
    label: "a1b2c3d4e5f6",
    note: "假文件哈希（改为 report.chain_json 的 sha256）",
    regex: /a1b2c3d4e5f6/g,
  },
  {
    id: "fake-report-id",
    label: "RG-20240115",
    note: "假报告编号（改为 URL report_id + GET /v1/report/{id}）",
    regex: /RG-20240115/g,
  },
  {
    id: "setinterval-judicial",
    label: "setInterval(",
    note: "仅统计 p-judicial_detect 页（假进度已改 XHR onprogress + setTimeout 轮询）",
    regex: /setInterval\s*\(/g,
    only: /p-judicial_detect[\\/]index\.tsx$/,
  },
  {
    id: "accuracy-claim",
    label: "99.2%",
    note: "准确率宣称（about_us 已删除）",
    regex: /99\.2%/g,
  },
  {
    id: "modality-unsupported",
    label: "四模态 501 文案",
    note: "音频/视频/文本/深度伪造已实装（基线，未校准）；页面不得再写“规划中/暂不支持”（自定义算法/PDF 除外）",
    regex: /音频\/视频检测暂不支持|当前仅支持图像类检测|规划中（501）|音频、视频、文本检测为规划中/g,
  },
  {
    id: "fake-history-free",
    label: "自由检测页假历史",
    note: "历史表改为 GET /v1/tasks（方案 5.4 之外新清零项）",
    regex: /report_001|report_002|report_003|2024-01-15 14:30|约 2分30秒/g,
    only: /p-free_detect[\\/]index\.tsx$/,
  },
];

const results = [];
for (const check of CHECKS) {
  const hits = [];
  for (const file of files) {
    if (check.only && !check.only.test(file)) continue;
    const text = readFileSync(file, "utf8");
    const lines = text.split(/\r?\n/);
    for (let index = 0; index < lines.length; index += 1) {
      check.regex.lastIndex = 0;
      if (check.regex.test(lines[index])) {
        hits.push({ file: relative(WEB_ROOT, file).replace(/\\/g, "/"), line: index + 1, text: lines[index].trim() });
      }
    }
  }
  results.push({ check, hits });
}

const width = 22;
let failed = 0;
console.log("verify_no_fake: 扫描 " + SRC_ROOT);
console.log("扫描文件数: " + files.length + "（.ts/.tsx/.js/.jsx）\n");
console.log("计数明细：");
for (const { check, hits } of results) {
  const status = hits.length === 0 ? "PASS" : "FAIL";
  const scope = check.only ? "（仅指定页）" : "";
  console.log("  [" + status + "] " + check.label.padEnd(width) + scope + " = " + hits.length + "  —— " + check.note);
  for (const hit of hits) {
    console.log("         " + hit.file + ":" + hit.line + "  " + hit.text.slice(0, 120));
  }
}

console.log("\n必须为 0 的检查清单：");
for (const { check, hits } of results) {
  const ok = hits.length === 0;
  if (!ok) failed += 1;
  console.log("  " + (ok ? "PASS" : "FAIL") + "  " + check.label + (check.only ? "（仅指定页）" : "") + " = " + hits.length);
}

console.log("");
if (failed > 0) {
  console.log("结果: FAIL（" + failed + " 项假数据计数不为 0）");
  process.exit(1);
}
console.log("结果: PASS（全部检查为 0）");
process.exit(0);
