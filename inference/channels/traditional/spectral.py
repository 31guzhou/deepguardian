"""T4：可变簇谱聚类（方案 3.2.5 T4）。

步骤：① 相似度 S_ij = exp(-Jaccard^2/(2σ^2))（A18 4.2.1：Jaccard 距离 + 高斯核）；
② 归一化拉普拉斯 L_sym = I - D^-1/2 S D^-1/2；③ 取前 alpha=5 个特征向量（eigh 升序），
簇数用特征间隙（eigengap）在 [1, alpha] 内自适应，再用自实现 kmeans；
④ 簇合并：候选仿射平移差 < T_t、旋转差 < T_r、尺度差 < T_s 则合并并记 merged_from；
⑤ 兜底：过滤后总对数 < 3 时不聚类，全部并为一簇并标 fallback=true（B03 3.3.3）；
⑥ 簇数 > max_clusters（20）按簇内对数降序截断并记 truncated=true。

实现说明：Jaccard 的集合取"倾向假设位串 + 图层 + 粗空间格 + 位移方向格"的 token 集合；
簇数自适应与合并顺序均确定性（随机数种子固定），便于单测锁定。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ...dgcommon.types import Cluster, MatchPair
from .ransac import residuals, similarity_affine

__all__ = [
    "pair_tokens",
    "jaccard_distance",
    "similarity",
    "laplacian_sym",
    "embedding",
    "kmeans",
    "candidate_affine",
    "affine_params",
    "merge_clusters",
    "cluster",
]

DEFAULT_SEED = 1234


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def pair_tokens(pair: MatchPair) -> frozenset:
    """单个匹配对的 token 集合：倾向位 + 图层 + 粗空间格 + 位移方向格。"""
    toks = set()
    for i, bit in enumerate(getattr(pair, "tendency_bits", None) or []):
        if int(bit):
            toks.add("h%d" % i)
    toks.add("L%d" % int(getattr(pair, "layer", 0)))
    sx, sy = float(pair.src_xy[0]), float(pair.src_xy[1])
    toks.add("G%d_%d" % (int(sx // 64.0), int(sy // 64.0)))
    dx = float(pair.dst_xy[0]) - sx
    dy = float(pair.dst_xy[1]) - sy
    ang = math.atan2(dy, dx)
    toks.add("D%d" % (int((ang + math.pi) / (2.0 * math.pi) * 16.0) % 16))
    mag = math.hypot(dx, dy)
    if mag > 1e-6:
        toks.add("M%d" % int(min(8, math.floor(math.log2(mag + 1e-6)))))
    return frozenset(toks)


def jaccard_distance(tokens: Sequence[frozenset]) -> np.ndarray:
    """Jaccard 距离矩阵 D_ij = 1 - |A∩B|/|A∪B|（空集对距离按 0 处理）。"""
    n = len(tokens)
    D = np.zeros((n, n), dtype=np.float64)
    for i in range(n):
        for j in range(i + 1, n):
            inter = len(tokens[i] & tokens[j])
            union = len(tokens[i] | tokens[j])
            dist = 1.0 - (inter / float(union) if union else 0.0)
            D[i, j] = D[j, i] = dist
    return D


def similarity(pairs: Sequence[MatchPair], sigma: float = 1.0) -> np.ndarray:
    """高斯核相似度矩阵：S = exp(-D^2/(2σ^2))。"""
    tokens = [pair_tokens(p) for p in pairs]
    if not tokens:
        return np.zeros((0, 0), dtype=np.float64)
    D = jaccard_distance(tokens)
    s = float(sigma) if float(sigma) > 1e-9 else 1.0
    return np.exp(-(D ** 2) / (2.0 * s * s))


def laplacian_sym(S: np.ndarray) -> np.ndarray:
    """归一化拉普拉斯 L_sym = I - D^-1/2 S D^-1/2（对孤立点做保护）。"""
    n = int(np.asarray(S).shape[0])
    if n == 0:
        return np.zeros((0, 0), dtype=np.float64)
    deg = np.asarray(S, dtype=np.float64).sum(axis=1)
    dinv = 1.0 / np.sqrt(np.maximum(deg, 1e-12))
    Dm = np.diag(dinv)
    return np.eye(n) - Dm @ np.asarray(S, dtype=np.float64) @ Dm


def embedding(Lsym: np.ndarray, alpha: int = 5) -> Tuple[np.ndarray, np.ndarray]:
    """对 L_sym 做对称特征分解；返回 (升序特征值, 特征向量矩阵)。"""
    n = int(np.asarray(Lsym).shape[0])
    if n == 0:
        return np.zeros(0), np.zeros((0, 0))
    vals, vecs = np.linalg.eigh(np.asarray(Lsym, dtype=np.float64))
    order = np.argsort(vals)
    return vals[order], vecs[:, order]


def kmeans(X: np.ndarray, k: int, rng: Optional[np.random.Generator] = None, iters: int = 100) -> np.ndarray:
    """自实现 kmeans（k-means++ 初始化，确定性种子）；返回 int 标签数组。"""
    data = np.asarray(X, dtype=np.float64).reshape(-1, np.asarray(X).shape[-1] if np.asarray(X).ndim > 1 else 1)
    n = data.shape[0]
    k = int(max(1, min(int(k), n)))
    if n == 0:
        return np.zeros(0, dtype=int)
    if k == 1:
        return np.zeros(n, dtype=int)
    generator = rng if rng is not None else np.random.default_rng(DEFAULT_SEED)
    # k-means++：首个中心随机，后续按 D^2 概率
    centers = [data[generator.integers(n)].copy()]
    d2 = ((data - centers[0]) ** 2).sum(axis=1)
    for _ in range(1, k):
        total = float(d2.sum())
        if total <= 1e-12:
            idx = int(generator.integers(n))
        else:
            idx = int(generator.choice(n, p=d2 / total))
        centers.append(data[idx].copy())
        d2 = np.minimum(d2, ((data - centers[-1]) ** 2).sum(axis=1))
    C = np.stack(centers, axis=0)
    labels = np.full(n, -1, dtype=int)
    last_dist = None
    for _ in range(int(max(1, iters))):
        dist = ((data[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        new = dist.argmin(axis=1)
        if np.array_equal(new, labels):
            break
        labels = new
        last_dist = dist
        for c in range(k):
            member = labels == c
            if member.any():
                C[c] = data[member].mean(axis=0)
            elif last_dist is not None:  # 空簇搬到最远点
                far = int(np.argmax(dist.min(axis=1)))
                C[c] = data[far].copy()
    return labels


def candidate_affine(pairs: Sequence[MatchPair]) -> Optional[np.ndarray]:
    """簇候选仿射（相似变换最小二乘；< 2 对返回 None）。"""
    if len(pairs) < 2:
        return None
    src = np.array([p.src_xy for p in pairs], dtype=np.float64)
    dst = np.array([p.dst_xy for p in pairs], dtype=np.float64)
    return similarity_affine(src, dst)


def affine_params(affine) -> Optional[Dict[str, float]]:
    """仿射 -> {tx, ty, rot(度), scale}，供簇合并比较。"""
    if affine is None:
        return None
    a, b, tx, c, d, ty = (float(v) for v in affine)
    det = a * d - b * c
    scale = math.sqrt(abs(det)) if abs(det) > 1e-12 else 0.0
    return {"tx": tx, "ty": ty, "rot": math.degrees(math.atan2(c, a)), "scale": scale}


def _ang_diff(a: float, b: float) -> float:
    return abs(((a - b + 180.0) % 360.0) - 180.0)


def _mean_disp(pairs: Sequence[MatchPair]) -> Optional[np.ndarray]:
    if not pairs:
        return None
    d = np.array([np.asarray(p.dst_xy, float) - np.asarray(p.src_xy, float) for p in pairs])
    return d.mean(axis=0)


def _eigengap_k(vals: np.ndarray, alpha: int, n: int) -> int:
    """特征间隙选簇数：在 [1, min(alpha,n)] 内取代价最大的间隙对应的 k。"""
    lim = int(max(1, min(int(alpha), int(n))))
    if lim <= 2:
        return max(1, lim)
    gaps = [(float(vals[i + 1] - vals[i]), i + 1) for i in range(1, lim - 1)]
    if not gaps:
        return 1
    best_gap, best_k = max(gaps, key=lambda t: t[0])
    if best_gap <= 1e-6:
        return 1
    return int(min(lim, best_k))


def _affines_close(
    info_a: Dict[str, Any],
    info_b: Dict[str, Any],
    t_t: float,
    t_r: float,
    t_s: float,
) -> bool:
    pa, pb = info_a["params"], info_b["params"]
    if pa is not None and pb is not None:
        if abs(pa["tx"] - pb["tx"]) > t_t:
            return False
        if abs(pa["ty"] - pb["ty"]) > t_t:
            return False
        if _ang_diff(pa["rot"], pb["rot"]) > t_r:
            return False
        if abs(pa["scale"] - pb["scale"]) > t_s:
            return False
        return True
    da, db = info_a["disp"], info_b["disp"]
    if da is None or db is None:
        return False
    return float(np.linalg.norm(da - db)) <= max(t_t, 2.0)


def merge_clusters(
    clusters: Sequence[Cluster], pairs_by_id: Dict[int, MatchPair], cfg: Any = None
) -> List[Cluster]:
    """T4 簇合并（方案 3.2.5 第④步）：几何相近的簇合并，merged_from 记来源。"""
    t_t = float(_get(cfg, "traditional.spectral.merge.t_t", 2.0))
    t_r = float(_get(cfg, "traditional.spectral.merge.t_r", 1.0))
    t_s = float(_get(cfg, "traditional.spectral.merge.t_s", 0.02))
    min_pairs = int(_get(cfg, "traditional.spectral.min_pairs", 3))
    infos: List[Dict[str, Any]] = []
    for c in clusters:
        cps = [pairs_by_id[i] for i in c.pair_ids if i in pairs_by_id]
        aff = candidate_affine(cps)
        infos.append(
            {"cluster": c, "pairs": cps, "affine": aff, "params": affine_params(aff), "disp": _mean_disp(cps)}
        )
    if not infos:
        return []
    big = [i for i, info in enumerate(infos) if len(info["pairs"]) >= min_pairs]
    if len(big) < 2:
        return list(clusters)

    parent = list(range(len(infos)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a_pos, a in enumerate(big):
        for b in big[a_pos + 1:]:
            if _affines_close(infos[a], infos[b], t_t, t_r, t_s):
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[max(ra, rb)] = min(ra, rb)

    groups: Dict[int, List[int]] = {}
    for i in big:
        groups.setdefault(find(i), []).append(i)

    merged: List[Cluster] = []
    for _, members in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        pids: List[int] = []
        for i in members:
            pids.extend(int(pid) for pid in infos[i]["cluster"].pair_ids)
        source_ids = sorted(int(infos[i]["cluster"].cluster_id) for i in members)
        merged.append(
            Cluster(
                cluster_id=int(infos[members[0]]["cluster"].cluster_id),
                pair_ids=pids,
                merged_from=source_ids if len(members) > 1 else [],
            )
        )
    # 小簇（对 < min_pairs）按残差并入最近的大簇，无法并入则丢弃（由调用方清 cluster_id）
    for i, info in enumerate(infos):
        if len(info["pairs"]) >= min_pairs:
            continue
        placed = False
        for cl in merged:
            member_pairs = [pairs_by_id[pid] for pid in cl.pair_ids if pid in pairs_by_id]
            aff = candidate_affine(member_pairs)
            if aff is None:
                continue
            src = np.array([p.src_xy for p in info["pairs"]], dtype=np.float64)
            dst = np.array([p.dst_xy for p in info["pairs"]], dtype=np.float64)
            res = residuals(aff, src, dst)
            if float(np.median(res)) <= max(2.0 * t_t, 6.0):
                cl.pair_ids.extend(int(pid) for pid in info["cluster"].pair_ids)
                placed = True
                break
        if not placed:
            info["dropped"] = True
    return merged


def cluster(
    pairs: Sequence[MatchPair], cfg: Any = None, rng: Optional[np.random.Generator] = None
) -> Tuple[List[Cluster], Dict[str, Any]]:
    """T4 主入口：返回 (簇列表, 统计)。< 3 对走单簇兜底（fallback=true）。"""
    alpha = int(_get(cfg, "traditional.spectral.alpha", 5))
    sigma = float(_get(cfg, "traditional.spectral.sigma", 1.0))
    min_pairs = int(_get(cfg, "traditional.spectral.min_pairs", 3))
    max_clusters = int(_get(cfg, "traditional.spectral.max_clusters", 20))
    seed = int(_get(cfg, "traditional.tendency.seed", DEFAULT_SEED))
    stats: Dict[str, Any] = {
        "fallback": False,
        "truncated": False,
        "k_eff": 0,
        "n_pairs": len(pairs),
        "merged": 0,
        "dropped_pairs_from_small_clusters": 0,
        "notes": [],
    }
    if not pairs:
        return [], stats
    if len(pairs) < max(3, min_pairs):
        pids = [int(p.pair_id) for p in pairs]
        single = Cluster(cluster_id=0, pair_ids=pids, fallback=True)
        for pair in pairs:
            pair.cluster_id = 0
        stats.update(fallback=True, k_eff=1, notes=["过滤后匹配对 < 3，走单簇兜底（fallback=true，B03 3.3.3）"])
        return [single], stats

    S = similarity(pairs, sigma)
    Lsym = laplacian_sym(S)
    vals, vecs = embedding(Lsym, alpha)
    k_eff = _eigengap_k(vals, alpha, len(pairs)) if len(pairs) >= 4 else 1
    k_eff = int(max(1, min(k_eff, len(pairs))))
    use_dim = int(max(1, min(k_eff, vecs.shape[1])))
    emb = vecs[:, :use_dim]
    norms = np.linalg.norm(emb, axis=1, keepdims=True)
    emb = emb / np.maximum(norms, 1e-12)
    generator = rng if rng is not None else np.random.default_rng(seed)
    labels = kmeans(emb, k_eff, generator)

    raw_clusters: List[Cluster] = []
    for lab in sorted({int(v) for v in labels.tolist()}):
        ids = [int(pairs[i].pair_id) for i in np.where(labels == lab)[0]]
        if ids:
            raw_clusters.append(Cluster(cluster_id=int(lab), pair_ids=ids))
    pairs_by_id = {int(p.pair_id): p for p in pairs}
    merged = merge_clusters(raw_clusters, pairs_by_id, cfg)
    stats["merged"] = len(raw_clusters) - len(merged)

    for pair in pairs:
        pair.cluster_id = None
    merged.sort(key=lambda c: (-len(c.pair_ids), int(c.cluster_id)))
    if len(merged) > max_clusters:
        for c in merged[max_clusters:]:
            stats["dropped_pairs_from_small_clusters"] += len(c.pair_ids)
        merged = merged[:max_clusters]
        stats["truncated"] = True
        stats["notes"].append("簇数 > %d，按簇内对数降序截断（truncated=true）" % max_clusters)
    for idx, cl in enumerate(merged):
        cl.cluster_id = int(idx)
        for pid in cl.pair_ids:
            if pid in pairs_by_id:
                pairs_by_id[pid].cluster_id = int(idx)
    stats["k_eff"] = k_eff
    stats["cluster_count"] = len(merged)
    stats["notes"].append("谱聚类：k_eff=%d（alpha=%d，eigengap 自适应），合并后 %d 簇" % (k_eff, alpha, len(merged)))
    return merged, stats
