"""能力挂载点审计（Phase E）：防止“文档有、代码未挂 / 已写未调用 / 目标态当现状”。

检查：
1. router.CAPABILITIES 的每个模态：/v1 与 /internal 路由、网关路由、schema 枚举、测试覆盖；
2. schema：deepfake 枚举、evidence_file.kind VARCHAR(32)、5 条外键、V2 迁移文件；
3. 实验开关：配置键存在且有非测试调用点，或已在 docs/CAPABILITIES.md 显式登记；
4. docs/CAPABILITIES.md 必须登记 MinIO/Express/ONNX 三态，且列齐五模态。

用法：python scripts/audit_capabilities.py [--json]
退出码：0 = 无“广告但未挂载”；1 = 有问题（逐条打印）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

MODALITIES = ("image", "video", "audio", "text", "deepfake")
EXPERIMENTAL = (
    ("MinIO 两桶", "store.minio.enabled", "experimental", "MinIO"),
    ("真 Express 4", None, "experimental", "Express"),
    ("ONNX/CPU 优化", None, "unsupported", "ONNX"),
    ("CHFM 约束拼接检测", None, "experimental", "CHFM"),
    ("点密度＋先验密度聚类", None, "experimental", "点密度"),
    ("AIGC/整幅生成判据族", "generated.enabled", "experimental", "AIGC"),
    ("业务域判别", None, "unsupported", "业务域"),
)
SWITCHES = ("store.minio.enabled", "app.result_cache_enabled",
            "deep.cross_process_lock", "app.callback_retry_enabled", "deep.lock_fail_closed")


def _read(path: str) -> str:
    return (DG_ROOT / path).read_text(encoding="utf-8")


def check_capability_matrix() -> List[str]:
    from inference.orchestrator.router import CAPABILITIES

    issues = []
    if set(CAPABILITIES) != set(MODALITIES):
        issues.append("router.CAPABILITIES 模态集合不符：%s" % sorted(CAPABILITIES))
    for name in MODALITIES:
        item = CAPABILITIES.get(name) or {}
        if item.get("status") != "implemented":
            issues.append("%s 状态不是 implemented：%s" % (name, item.get("status")))
        if item.get("maturity") != "baseline_uncalibrated":
            issues.append("%s maturity 未标 baseline_uncalibrated" % name)
    return issues


def check_routes() -> List[str]:
    v1 = _read("inference/api/v1.py")
    internal = _read("inference/api/internal.py")
    gateway = _read("gateway/src/routes.js")
    issues = []
    for name in MODALITIES:
        if '@v1_bp.route("/detect/%s"' % name not in v1 and not (
                name == "image" and '@v1_bp.route("/detect/image"' in v1):
            issues.append("v1 缺少 /detect/%s 路由" % name)
        if '@internal_bp.route("/detect/%s"' % name not in internal:
            issues.append("internal 缺少 /detect/%s 路由" % name)
        target = "/internal/detect/%s" % name
        if target not in gateway:
            issues.append("网关路由表缺少 %s" % target)
    return issues


def check_schema() -> List[str]:
    schema = _read("inference/store/schema.sql")
    issues = []
    enum_match = re.search(r"content_type ENUM\(([^)]*)\)", schema)
    enum_values = [v.strip().strip("'") for v in enum_match.group(1).split(",")] if enum_match else []
    for name in MODALITIES:
        if name not in enum_values:
            issues.append("schema task.content_type 缺少 %s（V2 未落地）" % name)
    if "kind    VARCHAR(32) NOT NULL" not in schema:
        issues.append("schema evidence_file.kind 不是 VARCHAR(32)（V2 未落地）")
    if schema.count("CONSTRAINT fk_") != 5:
        issues.append("schema 外键数量不是 5（实际 %d）" % schema.count("CONSTRAINT fk_"))
    if not (DG_ROOT / "inference/store/migrations/V2__deepfake_enum_and_fk.sql").exists():
        issues.append("缺少 V2 迁移文件")
    return issues


def check_tests() -> List[str]:
    tests_dir = DG_ROOT / "inference/tests"
    text = "\n".join(p.read_text(encoding="utf-8") for p in tests_dir.glob("test_*.py"))
    text += "\n" + _read("scripts/smoke.py")
    issues = []
    for name in MODALITIES:
        if "/detect/%s" % name not in text and ("%s" % name) not in text:
            issues.append("测试未覆盖模态 %s" % name)
    return issues


def check_switches() -> List[str]:
    config = _read("config/config.yaml")
    caps = _read("docs/CAPABILITIES.md")
    inference_files = [p for p in (DG_ROOT / "inference").rglob("*.py") if "tests" not in p.parts]
    source = "\n".join(p.read_text(encoding="utf-8") for p in inference_files)
    issues = []
    for dotted in SWITCHES:
        key = dotted.split(".")[-1]
        if not re.search(r"^\s*%s:" % re.escape(key), config, re.M):
            issues.append("config.yaml 缺少开关 %s" % dotted)
            continue
        if 'cfg.get("%s"' % dotted not in source:
            issues.append("开关 %s 无非测试调用点（已写未挂）" % dotted)
    for label, dotted, verdict, keyword in EXPERIMENTAL:
        if keyword not in caps:
            issues.append("docs/CAPABILITIES.md 未登记 %s" % label)
        if verdict not in caps:
            issues.append("docs/CAPABILITIES.md 未出现判定词 %s" % verdict)
    return issues


def check_registry_doc() -> List[str]:
    caps = _read("docs/CAPABILITIES.md")
    issues = []
    for name in MODALITIES:
        if name not in caps:
            issues.append("docs/CAPABILITIES.md 未列出模态 %s" % name)
    for verdict in ("mounted", "experimental", "unsupported"):
        if verdict not in caps:
            issues.append("docs/CAPABILITIES.md 未使用判定词 %s" % verdict)
    return issues


def collect() -> Dict[str, Any]:
    results = {
        "capability_matrix": check_capability_matrix(),
        "routes": check_routes(),
        "schema": check_schema(),
        "tests": check_tests(),
        "switches": check_switches(),
        "registry_doc": check_registry_doc(),
    }
    issues = [item for items in results.values() for item in items]
    return {"ok": not issues, "issues": issues, "checks": results,
            "modalities": list(MODALITIES), "version": "1.0.0"}


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser(description="DG 能力挂载点审计")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = collect()
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("模态：%s" % ", ".join(result["modalities"]))
        for name, issues in result["checks"].items():
            print("%-18s %s" % (name, "OK" if not issues else "FAIL"))
        for issue in result["issues"]:
            print("FAIL: %s" % issue)
        print("结果：%s" % ("PASS（无广告未挂载）" if result["ok"] else "FAIL"))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
