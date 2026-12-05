"""分层门禁：算法内核（core 侧）不得 import I/O 层。

依据：`docs/REPO_SPLIT.md` §2.3 的实测分层（193 模块中 96 个非测试模块在闭包上零 I/O）。
core 侧清单见 §4.3；违反即 exit 1。属于"文档说必须做的 → 机器检查"（L2 门禁）。
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "inference"

# core 侧：纯计算 + 验证器（分仓后整体迁入 deepguardian-core）
CORE_PREFIXES = (
    "inference.dgcommon",
    "inference.channels",
    "inference.arbiter",
    "inference.metrics",
    "inference.assets",
    "inference.evidence.boxes",
    "inference.evidence.render",
    "inference.evidence.provenance",
    "inference.evidence.verify",
    "inference.evidence.bundle",
    "inference.ledger.merkle",
    "inference.ledger.signing",
    "inference.orchestrator.craf",
    "inference.orchestrator.routing",
    "inference.orchestrator.scenes",
    "inference.orchestrator.router",
)

# I/O 层：core 侧一律不得触达
FORBIDDEN = (
    "inference.store",
    "inference.events",
    "inference.auth",
    "inference.observe",
    "inference.api",
    "inference.agents",
    "inference.orchestrator.pipeline",
    "inference.orchestrator.callback",
    "inference.orchestrator.scheduler",
    "inference.app",
    "inference.worker",
    "inference.consumer",
    "inference.relay",
    "inference.sequencer",
    "inference.replay",
    "inference.flags",
    "inference.wsgi",
)
FORBIDDEN_TOP = ("flask", "pymysql", "redis", "minio", "requests", "waitress")


def modname(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def imports_of(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                base = path.parent
                for _ in range(node.level - 1):
                    base = base.parent
                prefix = ".".join(modname(base).split("."))
                target = ".".join([prefix] + ([node.module] if node.module else []))
            else:
                target = node.module or ""
            out.add(target)
            for alias in node.names:
                out.add(target + "." + alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                out.add(alias.name)
    return out


def is_forbidden(target: str) -> bool:
    for bad in FORBIDDEN:
        if target == bad or target.startswith(bad + "."):
            return True
    top = target.split(".")[0]
    return top in FORBIDDEN_TOP


def main() -> int:
    violations = []
    scanned = 0
    for path in PKG.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        name = modname(path)
        if not any(name == p or name.startswith(p + ".") for p in CORE_PREFIXES):
            continue
        scanned += 1
        for target in sorted(imports_of(path)):
            if is_forbidden(target):
                violations.append("%s -> %s" % (name, target))
    if violations:
        print("LAYERING FAIL: core 侧触达 I/O 层 %d 处" % len(violations))
        for item in violations[:40]:
            print("  " + item)
        return 1
    print("LAYERING PASS: core 侧 %d 个模块，0 处 I/O 依赖" % scanned)
    return 0


if __name__ == "__main__":
    sys.exit(main())