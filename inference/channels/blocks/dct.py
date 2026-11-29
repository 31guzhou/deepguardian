"""K6 块级 DCT 原语（P4：计算机工程与科学 2025, 47(10):1787-1798；CRAF §3.6 / §4.6）。

职责：Y 通道 8×8 不重叠块 → numpy 自写 8×8 DCT-II → ZigZag 低频 15 系数
→ 每系数一张整数取值直方图 → Q1（量子化步长）逐系数搜索 → 块级后验。

口径纪律（CRAF §4.6 / §10，逐项与 config 注释同标）：
- **论文原值**：通道 Y（blocks.channel=y，P4 p.1790 §3.1）、8×8 不重叠块（blocks.block=8）、
  15 个 ZigZag 低频系数（blocks.n_coef=15，p.1791 §3.1）、候选步长 QE∈[1,64]
  （blocks.qe_min/max，p.1791 §3.2）、块后验阈值 0.8（blocks.threshold，p.1792 §3.4）。
- **自定**：q1_mode=per_coef —— P4 式(4) 与伪码矛盾（式(4) 给 k=argmin 的联合代价，
  伪码 4-8 行对 15 个低频系数逐个候选重压缩），CRAF §4.6 定为 15 个频率独立一维搜索；
  本实现取"解码域可见量化网格"：候选步长 q 下，低频系数落在 q 整数倍上的命中率最高
  且 q 最大者即该频率的 Q1。论文式(4)-(6) 需要 JPEG 头里的二次量化矩阵 Q2、原始直方图
  h0 与"裁剪后重压缩"模拟，本模块只拿到解码后的 BGR 像素，无法复现，故整条路径为自定。
- **自定**：DC 系数扣 8×128 —— JPEG 电平移位（DCT 域 DC=8×均值，减去 8×128 才回到
  "量化网格"；不做这一步 DC 的网格命中率仅 ~0.03，实测见单测注释）。
- **自定**：直方图值域窗口 ±R：AC 频率 R=max(2·qe_max, 128)（长度 2R+1=257），DC 频率
  R=max(8·qe_max, 512)（长度 2R+1=1025；DC 扣 8×128 后仍可到 ±1024，窗口过小会丢掉大半
  块）。未按"长度 qe_max+2"截断：qe_max=64 时 66 个 bin 只能看到 Q≈30 以内的周期，与
  P4 §3.2 的 QE∈[1,64] 冲突，故按值域对称窗口实现。
- **自定**：裁边预处理（P4 p.1791 §3.2，"每块去第 1 行第 1 列"）只用于"复压缩模拟"路径；
  解码域直接做 8×8 DCT 估计可见网格时裁边会破坏量化网格（实测 QF=90 时裁边后 15 个
  频率的网格候选全部退化为 q=1），故 low_freq_hist 不裁边，crop_blocks_edge 保留给
  需要复现论文式(4)的调用方。
- **自定**：块级后验的"系数—直方图峰吻合度"与"局部块效应异常项"组合、q2 估计、
  显著性/置信度阈值等，见各函数注释；P4 未给可直接用于解码像素的实现。

依赖纪律：仅 numpy/标准库，函数内不加载 cv2。
"""
from __future__ import annotations

import math
from typing import Any, List, Optional, Sequence, Tuple

import numpy as np

__all__ = [
    "DCT8",
    "ZIGZAG_LOW15",
    "DC_SHIFT",
    "low_freq_hist",
    "estimate_q1",
    "estimate_q2",
    "block_posterior",
    "blockiness",
    "crop_blocks_edge",
    "tile_blocks",
]

# P4 §3.2：ZigZag 扫描前 15 个低频位置（行, 列）
ZIGZAG_LOW15: Tuple[Tuple[int, int], ...] = (
    (0, 0), (0, 1), (1, 0), (2, 0), (1, 1),
    (0, 2), (0, 3), (1, 2), (2, 1), (3, 0),
    (4, 0), (3, 1), (2, 2), (1, 3), (0, 4),
)


def _dct_matrix(n: int) -> np.ndarray:
    """正交 8×8 DCT-II 基矩阵：D = C @ B @ C^T。"""
    k = np.arange(n, dtype=np.float64)[:, None]
    i = np.arange(n, dtype=np.float64)[None, :]
    C = np.cos(np.pi * (2.0 * i + 1.0) * k / (2.0 * n)) * math.sqrt(2.0 / n)
    C[0, :] = math.sqrt(1.0 / n)
    return C


DCT8 = _dct_matrix(8)

# 自定：JPEG 电平移位补偿（灰度 0..255 的 8×8 DCT DC = 8×128 + 量化值）
DC_SHIFT = 8 * 128

# 自定：网格命中率阈值（P4 未给"命中率"这一实现量；取 0.8 与块后验阈值同值便于口径统一）
Q1_COVER_THR = 0.8
# 自定：候选不足但明显偏高时的弱候选阈值（高于"无网格"的 1/q 随机覆盖率）
Q1_WEAK_THR = 0.65
# 自定：一个频率至少有这么多落入值域的有效系数才参与 Q 估计
MIN_VALID = 30
# 自定：双量化周期搜索范围（末次网格单位）与显著度阈值
DQ_PMAX = 6
DQ_PROM_THR = 0.5


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return float(min(hi, max(lo, x)))


def _gray(image_bgr: np.ndarray) -> np.ndarray:
    """BGR uint8 → BT.601 Y（float64，0..255）。与 JPEG 的 Y 同权重（0.114/0.587/0.299）。"""
    img = np.asarray(image_bgr)
    if img.ndim == 2:
        gray = img.astype(np.float64)
    elif img.ndim == 3 and int(img.shape[2]) >= 3:
        b = img[..., 0].astype(np.float64)
        g = img[..., 1].astype(np.float64)
        r = img[..., 2].astype(np.float64)
        gray = 0.114 * b + 0.587 * g + 0.299 * r
    else:
        raise ValueError("image_bgr 必须为 HxWx3 BGR 或 HxW 灰度")
    if gray.size == 0 or int(gray.shape[0]) < 1 or int(gray.shape[1]) < 1:
        raise ValueError("空图像")
    return np.clip(gray, 0.0, 255.0)


def _blocks(gray: np.ndarray, block: int = 8, crop_edge: bool = False) -> Tuple[np.ndarray, int, int]:
    """8×8 不重叠块 → (nb, 8, 8) float64；返回 (blocks, ny, nx)。"""
    h, w = int(gray.shape[0]), int(gray.shape[1])
    ny, nx = h // block, w // block
    if ny < 1 or nx < 1:
        raise ValueError("图像 %dx%d 小于一个 %d×%d 块" % (h, w, block, block))
    arr = gray[: ny * block, : nx * block]
    blocks = arr.reshape(ny, block, nx, block).transpose(0, 2, 1, 3).reshape(ny * nx, block, block)
    blocks = np.ascontiguousarray(blocks, dtype=np.float64)
    if crop_edge:
        blocks = crop_blocks_edge(blocks)
    return blocks, ny, nx


def crop_blocks_edge(blocks: np.ndarray) -> np.ndarray:
    """P4 p.1791 §3.2 的裁边预处理：每块去掉第一行、第一列（置 0 保留 8×8 形状）。

    **自定实现**：论文原文做法是对裁剪后的图像重新 JPEG 压缩/解压；本仓库接口只拿到解码
    后的 BGR 像素，无法重压缩，故用"置 0"近似。仅给复压缩模拟路径使用；解码域网格估计
    必须用未裁边的块（见模块 docstring）。
    """
    out = np.array(blocks, dtype=np.float64, copy=True)
    if out.ndim == 3 and out.shape[1] > 0:
        out[:, 0, :] = 0.0
        if out.shape[2] > 0:
            out[:, :, 0] = 0.0
    return out


def _coefs(image_bgr: np.ndarray, cfg: Any = None) -> Tuple[np.ndarray, int, int]:
    """Y 通道 8×8 DCT → 15 个低频系数 (nb, n)；返回 (coefs, ny, nx)。"""
    n = int(_get(cfg, "blocks.n_coef", 15))
    block = int(_get(cfg, "blocks.block", 8))
    if n < 1 or n > len(ZIGZAG_LOW15):
        raise ValueError("blocks.n_coef=%d 超出 P4 的 15 个低频系数" % n)
    if block != 8:
        raise ValueError("P4 只定义 8×8 块（blocks.block=%d）" % block)
    gray = _gray(image_bgr)
    blocks, ny, nx = _blocks(gray, block)
    d = np.einsum("ij,bjk,lk->bil", DCT8, blocks, DCT8, optimize=True)
    coefs = np.stack([d[:, u, v] for u, v in ZIGZAG_LOW15[:n]], axis=1)
    # 自定：DC 电平移位补偿（仅 8×8 块、DC=8×均值成立）
    coefs[:, 0] -= DC_SHIFT
    return coefs, ny, nx


def _hist_radii(n: int, cfg: Any = None) -> List[int]:
    """每个频率的直方图值域半径（DC 窗口更大，见模块 docstring 自定说明）。"""
    qe_max = int(_get(cfg, "blocks.qe_max", 64))
    r_ac = max(2 * qe_max, 128)
    r_dc = max(8 * qe_max, 512)
    return [r_dc] + [r_ac] * max(0, int(n) - 1)


def low_freq_hist(image_bgr: np.ndarray, n_coef: int = 15, cfg: Any = None) -> List[np.ndarray]:
    """每系数一张整数取值直方图（长度 2R+1，R=max(2·qe_max,128)；见模块 docstring 的自定说明）。

    直方图 bin 索引 = 系数整数值 + R；值域外的系数被排除（不计入任何 bin）。
    自定：系数先四舍五入到整数（解码像素舍入噪声约 ±0.3，JPEG 网格系数在整数格上）。
    未做裁边预处理（P4 §3.2 的裁边只用于复压缩模拟，会破坏解码域可见量化网格）。
    """
    coefs, _ny, _nx = _coefs(image_bgr, cfg)
    n = int(n_coef)
    if n < 1 or n > coefs.shape[1]:
        n = coefs.shape[1]
    radii = _hist_radii(n, cfg)
    vals = np.rint(coefs).astype(np.int64)
    hists: List[np.ndarray] = []
    for i in range(n):
        r = radii[i]
        xi = vals[:, i]
        xi = xi[(xi >= -r) & (xi <= r)]
        hists.append(np.bincount(xi + r, minlength=2 * r + 1).astype(np.int64))
    return hists


def _coverage(h: np.ndarray, r: int, q: int) -> float:
    """候选步长 q 的网格命中率：|x|>=2 的有效系数中落在 q 整数倍上的比例。

    自定：|x|<2 视为像素舍入噪声（JPEG 解码后再 DCT 时，量化到 0 的块会残留 ±1 的系数，
    实测这些噪声会把命中率显著拉低），故不计入分母；命中数不足时返回 NaN。
    """
    bins = np.arange(-r, r + 1, dtype=np.int64)
    valid = np.abs(bins) >= 2
    den = int(h[valid].sum())
    if den < MIN_VALID:
        return float("nan")
    if q < 2:
        return 1.0
    num = int(h[valid & (bins % q == 0)].sum())
    return float(num) / float(den)


def _scan(h: np.ndarray, r: int, cfg: Any) -> dict:
    qe_min = max(2, int(_get(cfg, "blocks.qe_min", 1)))
    qe_max = max(qe_min, int(_get(cfg, "blocks.qe_max", 64)))
    return {q: _coverage(h, r, q) for q in range(qe_min, qe_max + 1)}


def estimate_q1(h2: Sequence[np.ndarray], cfg: Any = None) -> Tuple[List[float], float]:
    """15 个频率各一张直方图 → (Q1 逐频率步长, 置信度 0-1)。

    **自定**（P4 式(4)/伪码矛盾，CRAF §4.6 定 per_coef）：每个频率独立做一维搜索，
    候选 q∈[qe_min,qe_max]；取"网格命中率≥Q1_COVER_THR 的最大 q"（最大的合格步长即
    基本网格周期：其所有真倍数都通过、非倍数不通过）。候选都不合格时：
      - 最高命中率≥Q1_WEAK_THR → 取该弱候选（置信度减半）；
      - 有效样本足够但无任何网格 → 判 q=1（无量化网格，QF 很高）；
      - 有效样本不足（量化到 0 的块太多）→ 用该组中位数回填（自定，notes 会标）。
    置信度（自定公式）：0.5×峰值显著度 + 0.3×候选唯一性 + 0.2×均值显著度；
    显著度 = clip((命中率−0.6)/0.4)；唯一性 = 1 − 次峰命中率/峰值命中率（次峰取与
    所选步长非整除/非被整除关系的最大命中率）；q=1 的弱证据固定 0.25。
    """
    if not h2:
        return ([], 0.0)
    n = len(h2)
    found: List[Optional[int]] = [None] * n
    hit = [0.0] * n
    second = [0.0] * n
    weak: List[bool] = [False] * n
    for i, h in enumerate(h2):
        r = (len(h) - 1) // 2
        covs = _scan(np.asarray(h), r, cfg)
        if not covs:
            continue
        cand = [q for q, c in covs.items() if c >= Q1_COVER_THR]
        if cand:
            best = max(cand)
            # 候选唯一性：与所选 q 既非整除也非被整除的最大命中率的那一项
            sec = max(
                [c for q, c in covs.items() if q != best and best % q != 0 and q % best != 0]
                or [0.0]
            )
            found[i] = int(best)
            hit[i] = float(covs[best])
            second[i] = float(sec)
            continue
        best_q = max(covs, key=lambda q: covs[q])
        best_c = float(covs[best_q])
        if best_c >= Q1_WEAK_THR:
            found[i] = int(best_q)
            hit[i] = best_c
            weak[i] = True
            continue
        # 有效样本足够却无网格 → q=1（无量化网格）；样本不足 → 留给中位数回填
        bins = np.arange(-r, r + 1, dtype=np.int64)
        if int(np.asarray(h)[np.abs(bins) >= 2].sum()) >= MIN_VALID:
            found[i] = 1
            hit[i] = 0.0

    known = [q for q in found if q is not None and q > 1]
    if not known:
        # 全部无网格（q=1）或全部样本不足：q=1 也算可估（QF≈100），否则判估不出
        if any(q == 1 for q in found):
            known = [1]
        else:
            return ([], 0.0)
    median = int(round(float(np.median(known))))
    q1 = [float(q if q is not None else median) for q in found]

    sigs: List[float] = []
    for q, hq, wk in zip(q1, hit, weak):
        if q <= 1:
            sigs.append(0.25)
        else:
            s = _clip((hq - 0.6) / 0.4)
            sigs.append(0.5 * s if wk else s)
    peak_sig = float(max(sigs))
    mean_sig = float(np.mean(sigs))
    m = int(np.argmax(sigs))
    uniq = _clip(1.0 - second[m] / max(hit[m], 1e-6)) if found[m] is not None else 0.0
    conf = _clip(0.5 * peak_sig + 0.3 * uniq + 0.2 * mean_sig)
    return (q1, float(conf))


def _k_hist(h: np.ndarray, r: int, q: int, k_max: int) -> np.ndarray:
    """值直方图 → 末次网格单位下的系数索引 k=round(x/q) 的直方图（|k|<=k_max）。"""
    bins = np.arange(-r, r + 1, dtype=np.int64)
    k = np.rint(bins.astype(np.float64) / float(q)).astype(np.int64)
    keep = np.abs(k) <= k_max
    return np.bincount(k[keep] + k_max, weights=np.asarray(h)[keep].astype(np.float64),
                       minlength=2 * k_max + 1).astype(np.float64)


def estimate_q2(h2: Sequence[np.ndarray], q1: Sequence[float], cfg: Any = None) -> Tuple[List[float], float]:
    """估计双量化周期（末次网格单位）→ (Q2 代理, 最显著峰显著度)。

    **自定**（P4 未给"不用 JPEG 头 Q2/h0、只拿解码像素"时的二次压缩判定）：
    对每个频率取 k=round(x/Q1)，对 k 直方图做包络归一（u = h/平滑包络 − 1），
    在候选周期 P∈[2, DQ_PMAX] 上折叠；统计量 = Σ_r (c_r−mean)^2 / var(u)（均匀无周期时
    ≈P−1），显著度 = clip((最佳 − 其余均值)/(最佳 + 其余均值))。显著度过 DQ_PROM_THR
    才把 Q2 置为该周期（否则回退 Q1，即"无可观测双量化周期"）。
    注意：解码域观测的是**末次**压缩网格，双量化痕迹很弱；本估计检出率有限（见 notes）。
    """
    if not q1 or len(q1) != len(h2):
        return ([], 0.0)
    qe_max = max(2, int(_get(cfg, "blocks.qe_max", 64)))
    pmax = max(1, min(DQ_PMAX, qe_max))
    k_max = 48
    win = 7
    q2: List[float] = []
    proms: List[float] = []
    for h, a in zip(h2, q1):
        a = float(a)
        if a < 2 or pmax < 2:
            q2.append(a)
            proms.append(0.0)
            continue
        kh = _k_hist(np.asarray(h), (len(h) - 1) // 2, int(round(a)), k_max)
        if float(kh.sum()) < 200.0:
            q2.append(a)
            proms.append(0.0)
            continue
        env = np.convolve(kh, np.ones(win) / win, mode="same")
        env = np.maximum(env, 1.0)
        u = kh / env - 1.0
        var = float(np.var(u)) + 1e-9
        scores = {}
        pos = np.arange(u.size)
        for p in range(2, pmax + 1):
            c = np.bincount(pos % p, weights=u, minlength=p)
            scores[p] = float(((c - c.mean()) ** 2).sum() / var)
        best = max(scores, key=scores.get)
        others = [s for p, s in scores.items() if p != best]
        base = float(np.mean(others)) if others else 0.0
        prom = _clip((scores[best] - base) / (scores[best] + base + 1e-6))
        if prom >= DQ_PROM_THR:
            q2.append(float(best))
            proms.append(prom)
        else:
            q2.append(a)
            proms.append(prom)
    prominence = float(max(proms)) if proms else 0.0
    return (q2, prominence)


def _block_hist_weights(coefs: np.ndarray, radii: Sequence[int]) -> List[np.ndarray]:
    """每频率全局整数直方图的归一化峰权 w(v)=h(v)/max(h)，用于块吻合度查表。"""
    vals = np.rint(coefs).astype(np.int64)
    nb, n = vals.shape
    weights: List[np.ndarray] = []
    for i in range(n):
        r = int(radii[i])
        xi = vals[:, i]
        xi = xi[(xi >= -r) & (xi <= r)]
        h = np.bincount(xi + r, minlength=2 * r + 1).astype(np.float64)
        top = float(h.max()) if h.size else 0.0
        weights.append(h / top if top > 0 else np.zeros_like(h))
    return weights


def tile_blocks(grid: np.ndarray, height: int, width: int, block: int = 8) -> np.ndarray:
    """块格 → 全图（块内复制填值）；图像尺寸不是块整数倍时，余数用最近块复制。"""
    g = np.asarray(grid, dtype=np.float32)
    gh, gw = int(g.shape[0]), int(g.shape[1])
    if gh < 1 or gw < 1:
        raise ValueError("空块格")
    ry = np.minimum(np.arange(int(height), dtype=np.int64) // block, gh - 1)
    rx = np.minimum(np.arange(int(width), dtype=np.int64) // block, gw - 1)
    return np.ascontiguousarray(g[np.ix_(ry, rx)], dtype=np.float32)


def _block_edge_terms(gray: np.ndarray, block: int) -> Tuple[np.ndarray, np.ndarray]:
    """每块 (边缘差分均值, 块内差分均值) → (ny, nx) 两张图。"""
    h, w = int(gray.shape[0]), int(gray.shape[1])
    ny, nx = h // block, w // block
    dh = np.abs(np.diff(gray[: ny * block, : nx * block], axis=1))  # (h8, w8-1)
    dv = np.abs(np.diff(gray[: ny * block, : nx * block], axis=0))  # (h8-1, w8)
    # 水平方向：列差分索引 c 对应 (c, c+1)；块边界在 c = by*block + block-1（最后一列无右邻块）
    edge_h = dh[:, block - 1::block].reshape(ny, block, nx - 1).mean(axis=1)  # (ny, nx-1)
    edge_h = np.concatenate([edge_h, edge_h[:, -1:]], axis=1)  # 末块列无边界差分，复制末列
    keep_h = np.ones(dh.shape[1], dtype=bool)
    keep_h[block - 1::block] = False
    inner_h = dh[:, keep_h].reshape(ny, block, nx, block - 1).mean(axis=(1, 3))
    # 垂直方向：行差分索引 r 对应 (r, r+1)（最后一行无下邻块）
    edge_v = dv[block - 1::block, :].reshape(ny - 1, nx, block).mean(axis=2)  # (ny-1, nx)
    edge_v = np.concatenate([edge_v, edge_v[-1:, :]], axis=0)
    keep_v = np.ones(dv.shape[0], dtype=bool)
    keep_v[block - 1::block] = False
    inner_v = dv[keep_v, :].reshape(ny, block - 1, nx, block).mean(axis=(1, 3))
    return (edge_h + edge_v) / 2.0, (inner_h + inner_v) / 2.0


def blockiness(image_bgr: np.ndarray, cfg: Any = None) -> float:
    """8×8 边界周期能量比 = clip(边界差分均值/内部差分均值 − 1, 0, 1)（CRAF §2.1）。"""
    gray = _gray(image_bgr)
    block = int(_get(cfg, "blocks.block", 8))
    if int(gray.shape[0]) < block or int(gray.shape[1]) < block:
        return 0.0
    edge, inner = _block_edge_terms(gray, block)
    edge_mean = float(edge.mean())
    inner_mean = float(inner.mean())
    ratio = edge_mean / (inner_mean + 1e-9)
    return _clip(ratio - 1.0)


def block_posterior(
    image_bgr: np.ndarray,
    q1: Sequence[float],
    q2: Sequence[float],
    cfg: Any = None,
) -> np.ndarray:
    """块级后验 float32[H][W]（块内复制填值），0-1，高=可疑。

    主项（P4 式(7)-(9) 的解码域替换，**自定**）：每块低频系数按 Q1（与 Q2 不一致时取
    两者平均）量化后，查该频率全局直方图的归一化峰高 w(v)∈[0,1]；块内 15 个系数的
    w 均值即"与直方图峰的吻合度"，取反得 mismatch。真值 0 的系数按峰高 1 计（直方图
    主峰在 0）。论文式(9) 的 1/∏(n_i+1) 在原文抽取文本中量纲/阈值不可复现（P≥0.8 判
    篡改的尺度与 n_i≈Q1 的取值矛盾），故整条替换为自定实现。
    补充项（**自定**）：局部块效应异常 — 块边界差分均值 vs 块内差分均值归一化
    clip((edge−inner)/(edge+inner))。P4 的异常块在解码域最直接的可观测特征就是
    "块内均匀 + 块边界不连续"，该项使强块效应合成图得到高后验。
    两项 noisy-OR：post = 1 − (1−mismatch)(1−block_term)。
    无 Q1（估不出）时抛 ValueError，由 channel 捕获为 status=failed。
    """
    qa = [float(v) for v in (q1 or [])]
    if not qa:
        raise ValueError("Q1 为空，块后验不可计算")
    coefs, ny, nx = _coefs(image_bgr, cfg)
    n = int(coefs.shape[1])
    if len(qa) != n:
        raise ValueError("q1 长度 %d 与低频系数数 %d 不一致" % (len(qa), n))
    qb = [float(v) for v in (q2 or [])]
    if len(qb) != n:
        qb = list(qa)
    radii = _hist_radii(n, cfg)
    block = int(_get(cfg, "blocks.block", 8))
    vals = np.rint(coefs).astype(np.int64)
    weights = _block_hist_weights(coefs, radii)
    match = np.zeros(coefs.shape[0], dtype=np.float64)
    for i in range(n):
        r = int(radii[i])
        w = weights[i]
        # 经 Q1 量化后的值再查峰（论文式(7)(8) 的"单次压缩篡改假设"）
        rq = np.rint(coefs[:, i] / qa[i]).astype(np.float64) * qa[i]
        iq = np.clip(np.rint(rq).astype(np.int64) + r, 0, 2 * r)
        wi = w[iq].copy()
        if abs(qb[i] - qa[i]) > 1e-6 and qb[i] >= 2:
            rq2 = np.rint(coefs[:, i] / qb[i]).astype(np.float64) * qb[i]
            iq2 = np.clip(np.rint(rq2).astype(np.int64) + r, 0, 2 * r)
            wi = 0.5 * (wi + w[iq2])
        # 量化到 0 的系数：0 是直方图主峰，吻合度记 1
        wi[np.abs(np.rint(rq).astype(np.int64)) < 2] = 1.0
        match += wi
    consistency = match / float(n)
    mismatch = np.clip(1.0 - consistency, 0.0, 1.0)

    gray = _gray(image_bgr)
    edge, inner = _block_edge_terms(gray, block)
    block_term = np.clip((edge - inner) / (edge + inner + 1e-9), 0.0, 1.0)
    # mismatch 是按块序展开的一维（nb = ny*nx），block_term 是 (ny, nx)：对齐后再 noisy-OR
    post_grid = np.clip(1.0 - (1.0 - mismatch.reshape(ny, nx)) * (1.0 - block_term), 0.0, 1.0)
    return tile_blocks(post_grid.astype(np.float32), int(gray.shape[0]), int(gray.shape[1]), block)
