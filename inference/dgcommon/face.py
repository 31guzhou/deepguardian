"""肤色人脸候选（纯函数）：`channels/independent/face` 与 `agents/deepfake` 共用的定位基础。

从 `agents/deepfake._face_candidates` 迁出：原位置让 core 侧通道反向依赖平台侧 agents，
违反分层门禁（`scripts/check_layering.py`）。方法本身无 I/O、无平台依赖。
"""
from __future__ import annotations

from typing import Any, List, Tuple

import numpy as np


def _get(cfg: Any, key: str, default: Any) -> Any:
    return cfg.get(key, default) if hasattr(cfg, "get") else default


def face_candidates(cv2: Any, bgr: np.ndarray, cfg: Any) -> List[Tuple[int, int, int, int, float]]:
    """返回 [(x,y,w,h,fill_ratio)]；肤色阈值 + 形态学 + 连通域。最多 3 个，按面积降序。"""
    ycrcb = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    cr = ycrcb[:, :, 1]
    cb = ycrcb[:, :, 2]
    mask = ((cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    min_area = int(_get(cfg, "multimodal.deepfake.min_face_px", 48)) ** 2
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    out: List[Tuple[int, int, int, int, float]] = []
    for label in range(1, int(count)):
        x, y, w, h, area = (int(stats[label, k]) for k in range(5))
        if area < min_area or h <= 0 or w <= 0:
            continue
        aspect = w / float(h)
        fill = area / float(w * h)
        if not (0.5 <= aspect <= 2.4) or fill < 0.45:
            continue
        out.append((x, y, w, h, float(fill)))
    out.sort(key=lambda item: item[2] * item[3], reverse=True)
    return out[:3]