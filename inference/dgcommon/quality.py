"""条件项 Q：整图编码史先验（CRAF_DESIGN §2.1 / §3.1）。

职责：把 K6 块级通道的"8×8 DCT 低频系数直方图 → 量化步长 Q1 搜索"包装成
QualityPrior，供全链路自适应调制与"移除类篡改"判定使用。

口径纪律（CRAF §4.6 / §10）：
- **自定**：q1_mode=per_coef —— P4 式(4) 与伪码矛盾（CRAF §4.6 已定 15 频率独立一维搜索）；
- **自定**：Q1 是"解码域可见量化网格"（等价于论文里已知的 Q2 语义），不是论文的原始
  量化矩阵 Q1：论文式(4)-(6) 需要 JPEG 头里的 Q2、原始直方图 h0 与候选重压缩模拟，
  本接口只拿解码后的 BGR 像素，无法复现；
- **自定**：DC 电平移位补偿、裁边不参与网格估计（详见 channels/blocks/dct.py 模块注释）；
- **自定**：qf_from_q1 的分段线性锚点（P4/本设计未给映射表）、双量化判定代理、
  confidence 公式；以上逐项写入 notes 的"自定"标记。
依赖纪律：本模块只 import numpy/标准库/本项目 dgcommon；函数内延迟 import
channels.blocks.dct，避免 dgcommon→channels 的 import 环，且 import 本模块不触发 cv2。
"""
from __future__ import annotations

import math
import time
from typing import Any, List, Optional, Sequence, Tuple

import numpy as np

from .types import QualityPrior

__all__ = ["estimate_dct_prior", "qf_from_q1", "is_double_compressed"]

# 自定：Q1 均值 → QF 的分段线性锚点。锚点由 IJG 标准亮度量化表在前 15 个 ZigZag 低频
# 位置的标准步长均值标定（QF=95/90/75/60/50/40/20/10 → 均值≈1.33/3.0/7.5/12.1/15.1/
# 20.3/37.8/75.3）；quality.qf_map=auto 即使用该表。**不是论文值**。
_QF_Q1_ANCHORS: Tuple[float, ...] = (1.0, 2.0, 3.0, 5.0, 7.5, 12.0, 15.0, 20.3, 37.8, 75.3)
_QF_ANCHORS: Tuple[float, ...] = (98.0, 94.0, 90.0, 84.0, 75.0, 60.0, 50.0, 40.0, 20.0, 10.0)


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return float(min(hi, max(lo, x)))


def qf_from_q1(q1: Sequence[float]) -> Optional[float]:
    """15 个低频量化步长 → 质量因子估计（0-100）；q1 空 → None。

    **自定**分段线性映射（CRAF §4.6：P4 未给映射表，quality.qf_map=auto）：
    先取 q1 均值，再在 _QF_Q1_ANCHORS → _QF_ANCHORS 上线性插值，输出 clip 到 [5,100]。
    口径：Q1 是逐频率网格步长，不是论文式(4)的联合代价最优解，故 qf 只作路由/调制
    先验，不作为论文复现指标；单测容差按此口径写。
    """
    vals = [float(v) for v in (q1 or []) if v is not None and float(v) >= 1.0]
    if not vals:
        return None
    mean_q1 = float(np.mean(vals))
    qf = float(np.interp(mean_q1, np.asarray(_QF_Q1_ANCHORS), np.asarray(_QF_ANCHORS)))
    return round(float(np.clip(qf, 5.0, 100.0)), 2)


def is_double_compressed(
    q1: Sequence[float],
    q2: Optional[Sequence[float]],
    cfg: Any = None,
) -> Tuple[Optional[bool], float]:
    """双量化周期峰显著度 > quality.double_thr → (True, 显著度)；数据不足 → (None, 0)。

    **自定**（P4 未给、本接口无图像输入）：给定 Q1、Q2 两组步长，双量化可观测周期
    P=Q2/gcd(Q1,Q2)，周期显著性取 1 − gcd(Q1,Q2)/min(Q1,Q2)（gcd 越小周期越突出；
    gcd=min 时周期=1，无可观测峰）。对 15 个频率取最大（"最显著峰"），> 阈值判 True。
    真值峰高需直方图，已在 dct.estimate_q2 的显著度里给出并写进 QualityPrior.notes。
    """
    thr = float(_get(cfg, "quality.double_thr", 0.3))
    if q1 is None or q2 is None:
        return (None, 0.0)
    a_list = [float(v) for v in q1]
    b_list = [float(v) for v in q2]
    if not a_list or len(a_list) != len(b_list):
        return (None, 0.0)
    sigs: List[float] = []
    for a, b in zip(a_list, b_list):
        if a < 2.0 or b < 2.0:
            continue
        ia, ib = int(round(a)), int(round(b))
        if ia == ib:
            continue
        g = math.gcd(ia, ib)
        if g <= 0:
            continue
        sigs.append(_clip(1.0 - float(g) / min(a, b)))
    if not sigs:
        return (False, 0.0)
    prominence = float(max(sigs))
    return (bool(prominence > thr), prominence)


def estimate_dct_prior(image_bgr: np.ndarray, cfg: Any = None) -> QualityPrior:
    """K6 的 Q 估计入口（CRAF §3.1）：整图一次 → QualityPrior。

    流程：Y/8×8 DCT → 15 低频直方图 → 15 频率独立 Q1 搜索（per_coef 自定）→ Q2 周期
    代理 → qf/blockiness/双量化/置信度/状态。**任何异常都返回 status=failed，绝不抛出**
    （CRAF §8：Q 不可信时路由退回固定阈值）。
    """
    t_all = time.perf_counter()
    tm: dict = {}
    try:
        from ..channels.blocks import dct  # 延迟导入：避免 dgcommon→channels 的 import 环

        n = int(_get(cfg, "blocks.n_coef", 15))
        t0 = time.perf_counter()
        h2 = dct.low_freq_hist(image_bgr, n_coef=n, cfg=cfg)
        tm["hist_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        t0 = time.perf_counter()
        q1, conf = dct.estimate_q1(h2, cfg)
        tm["q1_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        t0 = time.perf_counter()
        q2, dq = dct.estimate_q2(h2, q1, cfg)
        tm["q2_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        prior = _build_prior(
            image_bgr=image_bgr, q1=q1, confidence=conf, cfg=cfg,
            q2=q2, dq_prom=dq, timings=tm,
        )
        prior.timings["total_ms"] = round((time.perf_counter() - t_all) * 1000.0, 3)
        return prior
    except Exception as exc:  # noqa: BLE001 - CRAF §8：Q 估计失败必须降级，不得中断 pipeline
        tm["total_ms"] = round((time.perf_counter() - t_all) * 1000.0, 3)
        return QualityPrior(
            status="failed",
            confidence=0.0,
            timings=tm,
            notes=["Q 估计异常（estimate_dct_prior）：%s: %s" % (type(exc).__name__, exc)],
        )


def _build_prior(
    image_bgr: np.ndarray,
    q1: Sequence[float],
    confidence: float,
    cfg: Any = None,
    q2: Optional[Sequence[float]] = None,
    dq_prom: float = 0.0,
    timings: Optional[dict] = None,
) -> QualityPrior:
    """用已算好的 Q1/Q2/置信度组装 QualityPrior（estimate_dct_prior 与 K6 通道共用，单一实现）。"""
    from ..channels.blocks import dct  # 延迟导入

    tm: dict = dict(timings or {})
    q1_list = [round(float(v), 4) for v in (q1 or [])]
    t0 = time.perf_counter()
    blockiness = float(dct.blockiness(image_bgr, cfg))
    tm["blockiness_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
    qf = qf_from_q1(q1_list)
    double: Optional[bool] = None
    if q1_list and q2:
        double, _prom = is_double_compressed(q1_list, q2, cfg)
    min_conf = float(_get(cfg, "quality.min_confidence", 0.5))
    conf = _clip(float(confidence))
    if not q1_list:
        status = "failed"
    elif conf < min_conf:
        status = "degraded"
    else:
        status = "ok"
    notes: List[str] = [
        "Q1 估计：q1_mode=per_coef（自定；P4 式(4) 与伪码矛盾，CRAF §4.6 取 15 频率独立搜索）",
        "Q1 为解码域可见量化网格步长（自定：等价论文已知 Q2 语义；P4 式(4) 需 JPEG 头 Q2/h0"
        "与候选重压缩模拟，本接口只拿解码后像素，无法复现）",
        "DC 扣 8×128 电平移位（自定）；裁边预处理不参与解码域网格估计（自定，见 dct.py）",
        "qf_from_q1 为自定分段线性锚点（P4/本设计未给映射表，quality.qf_map=auto）",
        "双量化判定为自定代理：1 − gcd(Q1,Q2)/min(Q1,Q2) > quality.double_thr=%.2f"
        % float(_get(cfg, "quality.double_thr", 0.3)),
        "confidence 自定公式：0.5×峰值显著度 + 0.3×候选唯一性 + 0.2×均值显著度",
        "estimate_q2 的双量化周期峰显著度=%.3f（自定；解码域双量化痕迹弱，检出率有限）"
        % float(dq_prom),
    ]
    if q1_list:
        notes.append("Q1=%s" % [round(float(v), 2) for v in q1_list])
    else:
        notes.append("Q1 未能从低频 DCT 直方图估出（无可见量化网格）→ status=failed")
    if status == "degraded":
        notes.append("置信度 %.3f < quality.min_confidence %.2f → status=degraded，"
                     "路由应退回固定阈值（CRAF §8 安全阀）" % (conf, min_conf))
    if double:
        notes.append("双量化证据：best period prominence=%.3f > double_thr → double_compressed=True"
                     % dq_prom)
    return QualityPrior(
        q1=q1_list,
        qf_est=qf,
        double_compressed=double,
        blockiness=float(blockiness),
        confidence=float(conf),
        status=status,
        timings=tm,
        notes=notes,
    )
