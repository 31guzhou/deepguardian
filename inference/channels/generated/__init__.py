"""AIGC/整幅生成判据族（生成内容检测的"判据可替换"落地点）。

设计口径见 docs/AIGC_PREDICATES.md。本包只做三件事：
1. 注册判据（加文件 + 在此登记 = 接入，不改流水）；
2. 逐个执行并统一成 `PredicateOut`；
3. 报出能力状态（未标定 / 已标定 / 仅上报）。

M0 阶段 PREDICATES 为空：接线与契约先立，判据在 M1/M2 逐个填。
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from .base import PredicateOut

__all__ = ["PREDICATES", "analyze_all", "status", "MATERIALS"]

# 判据名 -> (模块相对名, 适用范围, 一句话说明)
# 加判据只需在此登记 + 在同目录放实现（实现暴露 analyze(image_bgr, cfg) -> PredicateOut）
PREDICATES: Dict[str, Dict[str, str]] = {
    "compress_history": {
        "module": "compress_history",
        "applicable_to": "any",
        "label": "M1 · 压缩史不一致（真实成像链路的多级压缩 vs 整幅生成的干净单次压缩）",
        "status": "implemented",
    },
    "spectral": {
        "module": "spectral",
        "applicable_to": "generated_image",
        "label": "M1 · 频谱周期指纹（GAN 上采样棋盘伪影；对扩散模型预期无效）",
        "status": "implemented",
    },
    "noise": {
        "module": "noise",
        "applicable_to": "any",
        "label": "M1 · 噪声一致性（整幅生成的噪声场与内容解耦）",
        "status": "implemented",
    },
    "layout": {
        "module": "layout",
        "applicable_to": "document",
        "label": "M2 · 文档版式一致性（整页替换/贴结论行/改金额）",
        "status": "implemented",
    },
    "recon_error": {
        "module": "recon_error",
        "applicable_to": "generated_image",
        "label": "M3 · 重建误差（代理版已落地：JPEG 往返 PSNR；真 AE/DIRE 需权重）",
        "status": "implemented",
    },
}


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _enabled(cfg: Any, name: str) -> bool:
    if not bool(_get(cfg, "generated.enabled", False)):
        return False
    return bool(_get(cfg, "generated.predicates.%s.enabled" % name, True))


def _impl(name: str):
    info = PREDICATES[name]
    mod = __import__("%s.%s" % (__name__, info["module"]), fromlist=["analyze"])
    return mod.analyze


MATERIALS = ("natural", "document", "any")

# 材料类型 → 判据适用范围白名单（不匹配的判据不跑，避免"把文档判据用在自然图上"）
_MATERIAL_OK = {
    "natural": ("generated_image", "any"),
    "document": ("document", "any"),
    "any": ("generated_image", "document", "any"),
}


def _applicable(applicable_to: str, material: str) -> bool:
    allow = _MATERIAL_OK.get(str(material or "any").lower(), _MATERIAL_OK["any"])
    return str(applicable_to) in allow


def analyze_all(image_bgr: Any, cfg: Any = None,
                timings: Optional[Dict[str, float]] = None,
                material: str = "any") -> List[PredicateOut]:
    """按配置 + 材料类型逐个跑判据；单个失败或"不适用"都只记状态，不抛出。"""
    out: List[PredicateOut] = []
    for name, info in PREDICATES.items():
        if not _enabled(cfg, name):
            continue
        if not _applicable(info["applicable_to"], material):
            out.append(PredicateOut(
                name=name, score_raw=0.0, applicable_to=info["applicable_to"],
                status="skipped",
                notes=["不适用于当前材料类型（material=%s，判据 applicable_to=%s）"
                       % (material, info["applicable_to"])]))
            continue
        t0 = time.perf_counter()
        try:
            res = _impl(name)(image_bgr, cfg)
            if not isinstance(res, PredicateOut):
                raise TypeError("%s.analyze 未返回 PredicateOut" % name)
            res.applicable_to = res.applicable_to or info["applicable_to"]
            out.append(res)
        except Exception as exc:  # noqa: BLE001  判据失败不得影响主流程
            out.append(PredicateOut.failed(name, exc, info["applicable_to"]))
        if timings is not None:
            timings["generated_%s_ms" % name] = round((time.perf_counter() - t0) * 1000.0, 3)
    return out


def status(cfg: Any = None) -> Dict[str, Any]:
    """能力状态：供 router.capabilities / audit_capabilities 读取，不参与判别。"""
    items = {}
    for name, info in PREDICATES.items():
        fuse_weight = _get(cfg, "generated.predicates.%s.fuse_weight" % name, None)
        items[name] = {
            "status": info["status"],
            "applicable_to": info["applicable_to"],
            "label": info["label"],
            "enabled": _enabled(cfg, name),
            "report_only": fuse_weight is None,
        }
    return {
        "enabled": bool(_get(cfg, "generated.enabled", False)),
        "calib_dir": _get(cfg, "generated.calib_dir", ""),
        "predicates": items,
        "note": "判据只产证据；未标定（calib 文件缺失）的判据 report_only，不得进仲裁融合",
    }
