"""文档漂移门禁（Phase E）：真实运行计数 vs README/ACCEPTANCE/API，路由表 vs Flask url_map。

用法（DG 根目录）：python scripts/check_docs.py
退出码：0 一致；1 存在漂移（逐条打印）。含 <!-- doc-check:ignore --> 的行跳过。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

FORBIDDEN = (
    "persisted=false",
    "规划中",
    "196 tests",
    "197 tests",
    "155 tests",
    "33 tests",
    "23/23",
    "26 条路由",
    "27 条路由",
    "27 tests, 27 pass",
)


def _read(path: str) -> str:
    return (DG_ROOT / path).read_text(encoding="utf-8")


def _node_bin() -> str:
    return os.environ.get("DG_NODE") or shutil.which("node") or "node"


def _run(cmd: List[str], timeout: int = 600) -> Tuple[int, str, str]:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run(cmd, cwd=str(DG_ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env)
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def _normalize_path(path: str) -> str:
    """参数名不参与比较（API 用 {id}、Flask 用 <api_key_id>，语义相同）。"""
    path = re.sub(r"<path:filename>", "<param>", path)
    path = re.sub(r"<[^>]+>", "<param>", path)
    return re.sub(r"\{[^}]+\}", "<param>", path)


def _public(path: str) -> bool:
    return (path.startswith("/v1/") or path in ("/healthz", "/readyz", "/metrics")
            or path.startswith("/evidence/"))


def live_routes() -> Set[str]:
    from inference.app import create_app
    from inference.dgcommon.config import load_config

    tmp = tempfile.mkdtemp(prefix="dg-docs-")
    cfg = load_config()
    overrides = {
        "app.data_dir": tmp,
        "app.upload_dir": os.path.join(tmp, "uploads"),
        "app.evidence_dir": os.path.join(tmp, "evidence"),
        "store.driver": "memory",
        "store.redis.enabled": False,
        "store.minio.enabled": False,
        "deep.backend": "stub",
        "deep.allow_stub": True,
        "traditional.backend": "stub",
        "traditional.allow_stub": True,
    }
    for key, value in overrides.items():
        cfg.with_override(key, value)
    app = create_app(cfg)
    routes: Set[str] = set()
    for rule in app.url_map.iter_rules():
        path = _normalize_path(str(rule.rule))
        if not _public(path):
            continue
        for method in sorted(rule.methods or []):
            if method in ("HEAD", "OPTIONS"):
                continue
            routes.add(method + " " + path)
    return routes


def api_routes() -> Set[str]:
    routes: Set[str] = set()
    for line in _read("docs/API.md").splitlines():
        match = re.match(r"^\|\s*(GET|POST|DELETE)\s*\|\s*([^|]+)", line)
        if not match:
            continue
        for raw in match.group(2).split("、"):
            path = raw.strip().split("?")[0].strip()
            if not path.startswith("/"):
                continue
            path = _normalize_path(path)
            if _public(path):
                routes.add(match.group(1) + " " + path)
    return routes


def live_counts() -> Dict[str, Any]:
    py = sys.executable
    node = _node_bin()
    result: Dict[str, Any] = {}
    code, out, err = _run([py, "-m", "unittest", "discover", "-s", "inference/tests", "-t", "."])
    text = out + err
    ran = re.search(r"Ran (\d+) tests", text)
    skipped = re.search(r"OK \(skipped=(\d+)\)", text)
    result["unittest"] = {"ok": code == 0, "total": int(ran.group(1)) if ran else None,
                          "skipped": int(skipped.group(1)) if skipped else 0}
    code, out, err = _run([py, "-m", "unittest", "discover", "-s", "bench/tests", "-t", "."])
    text = out + err
    ran = re.search(r"Ran (\d+) tests", text)
    skipped = re.search(r"OK \(skipped=(\d+)\)", text)
    result["bench"] = {"ok": code == 0, "total": int(ran.group(1)) if ran else None,
                       "skipped": int(skipped.group(1)) if skipped else 0}
    code, out, err = _run([py, "scripts/smoke.py"])
    match = re.search(r"==== (\d+)/(\d+) checks passed ====", out + err)
    result["smoke"] = {"ok": code == 0 and bool(match),
                       "passed": int(match.group(1)) if match else None,
                       "total": int(match.group(2)) if match else None}
    code, out, err = _run([node, "--test", "gateway/test/"])
    text = out + err
    tests = re.search(r"tests (\d+)", text)
    passed = re.search(r"pass (\d+)", text)
    failed = re.search(r"fail (\d+)", text)
    result["gateway"] = {"ok": code == 0, "total": int(tests.group(1)) if tests else None,
                         "passed": int(passed.group(1)) if passed else None,
                         "failed": int(failed.group(1)) if failed else None,
                         "routes": len(re.findall(r"^\s*route\(", _read("gateway/src/routes.js"), re.M))}
    code, out, err = _run([node, "web/scripts/verify_no_fake.mjs"])
    result["nofake"] = {"ok": code == 0}
    result["routes"] = live_routes()
    return result


def _row(text: str, number: int) -> str:
    match = re.search(r"^\|\s*%d\s*\|([^\n]*)$" % number, text, re.M)
    return match.group(1) if match else ""


def check_docs(live: Dict[str, Any]) -> List[str]:
    issues: List[str] = []
    readme = _read("README.md")
    acc = _read("docs/ACCEPTANCE.md")
    api = _read("docs/API.md")

    patterns = (
        ("README unittest", r"\| unittest \| (\d+) tests, OK \(skipped=(\d+)\) \|", readme),
        ("README bench", r"\| bench unittest \| (\d+) tests, OK \(skipped=(\d+)\) \|", readme),
        ("README smoke", r"\| smoke \| (\d+)/(\d+)", readme),
        ("README gateway", r"\| gateway `node --test` \| (\d+)/(\d+)（(\d+) 条路由）", readme),
        ("README nofake", r"\| 前端 no-fake \| (\d+)/(\d+)", readme),
        ("README e2e", r"\| HTTP e2e（经网关） \| (\d+)/(\d+)", readme),
        ("README verify_all", r"\| `verify_all\.ps1` \| (\d+) 段 EXIT 0", readme),
    )
    found = {}
    for label, pattern, source in patterns:
        match = re.search(pattern, source)
        if not match:
            issues.append("%s 行未找到（README §7 表格被改动？）" % label)
        else:
            found[label] = tuple(int(g) for g in match.groups())

    def expect(label: str, value: Any, actual: Any) -> None:
        if value != actual:
            issues.append("%s 文档=%s 实跑=%s" % (label, value, actual))

    if "README unittest" in found:
        expect("unittest 计数", found["README unittest"],
               (live["unittest"]["total"], live["unittest"]["skipped"]))
    if "README bench" in found:
        expect("bench 计数", found["README bench"],
               (live["bench"]["total"], live["bench"]["skipped"]))
    if "README smoke" in found:
        expect("smoke 计数", found["README smoke"],
               (live["smoke"]["passed"], live["smoke"]["total"]))
    if "README gateway" in found:
        expect("gateway 计数", found["README gateway"],
               (live["gateway"]["passed"], live["gateway"]["total"], live["gateway"]["routes"]))
    if "README nofake" in found:
        expect("no-fake 计数", found["README nofake"], (9, 9))
        if not live["nofake"]["ok"]:
            issues.append("verify_no_fake.mjs 实跑失败")

    row2 = _row(acc, 2)
    row3 = _row(acc, 3)
    row4 = _row(acc, 4)
    row5 = _row(acc, 5)
    row6 = _row(acc, 6)
    row7 = _row(acc, 7)
    m = re.search(r"\*\*(\d+) tests, OK \(skipped=(\d+)\)\*\*", row2)
    if not m:
        issues.append("ACCEPTANCE 第 2 行未找到 unittest 计数")
    else:
        expect("ACCEPTANCE unittest", (int(m.group(1)), int(m.group(2))),
               (live["unittest"]["total"], live["unittest"]["skipped"]))
    m = re.search(r"\*\*(\d+)/(\d+) PASS\*\*", row3)
    if not m:
        issues.append("ACCEPTANCE 第 3 行未找到 smoke 计数")
    else:
        expect("ACCEPTANCE smoke", (int(m.group(1)), int(m.group(2))),
               (live["smoke"]["passed"], live["smoke"]["total"]))
    m = re.search(r"\*\*(\d+) tests, (\d+) pass, 0 fail\*\*", row4)
    if not m:
        issues.append("ACCEPTANCE 第 4 行未找到 gateway 计数")
    else:
        expect("ACCEPTANCE gateway", (int(m.group(1)), int(m.group(2))),
               (live["gateway"]["total"], live["gateway"]["passed"]))
    m = re.search(r"\*\*(\d+)/(\d+) PASS\*\*", row5)
    if not m:
        issues.append("ACCEPTANCE 第 5 行未找到 no-fake 计数")
    else:
        expect("ACCEPTANCE no-fake", (int(m.group(1)), int(m.group(2))), (9, 9))
    m = re.search(r"\*\*(\d+) tests, OK \(skipped=(\d+)\)\*\*", row6)
    if not m:
        issues.append("ACCEPTANCE 第 6 行未找到 bench 计数")
    else:
        expect("ACCEPTANCE bench", (int(m.group(1)), int(m.group(2))),
               (live["bench"]["total"], live["bench"]["skipped"]))
    m = re.search(r"\*\*(\d+)/(\d+) PASS\*\*", row7)
    if not m:
        issues.append("ACCEPTANCE 第 7 行未找到 e2e 计数")
    elif "README e2e" in found:
        expect("e2e 计数（README vs ACCEPTANCE）", (int(m.group(1)), int(m.group(2))),
               found["README e2e"])
    if "README verify_all" in found:
        sections = len(re.findall(r"^Add-Section", _read("scripts/verify_all.ps1"), re.M))
        expect("verify_all 段数", found["README verify_all"][0], sections)

    doc_routes = api_routes()
    missing = sorted(live["routes"] - doc_routes)
    extra = sorted(doc_routes - live["routes"])
    if missing:
        issues.append("API.md 缺少真实路由：%s" % ", ".join(missing))
    if extra:
        issues.append("API.md 有路由但代码中不存在：%s" % ", ".join(extra))

    for name in ("README.md", "docs/ACCEPTANCE.md", "docs/API.md"):
        for line_no, line in enumerate(_read(name).splitlines(), 1):
            if "doc-check:ignore" in line:
                continue
            for phrase in FORBIDDEN:
                if phrase in line:
                    issues.append("%s:%d 出现过时表述：%s" % (name, line_no, phrase))
    return issues


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="DG 文档漂移门禁")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--skip-run", action="store_true", help="只做静态检查（不跑测试，调试用）")
    args = parser.parse_args(argv)
    live = live_counts() if not args.skip_run else {"unittest": {}, "bench": {}, "smoke": {},
                                                    "gateway": {}, "nofake": {"ok": True},
                                                    "routes": live_routes()}
    issues = check_docs(live) if not args.skip_run else []
    result = {"ok": not issues, "issues": issues}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for issue in issues:
            print("FAIL: %s" % issue)
        print("结果：%s" % ("PASS（文档与实跑一致）" if result["ok"] else "FAIL（%d 项漂移）" % len(issues)))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
