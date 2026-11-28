"""证据包（B 线）：六件套渲染 + 连通域边界框 + PNG 落盘（契约 4.4-4.6）。

顶层只 import numpy / dgcommon / 本包；cv2 在使用时延迟 import。
"""
from .boxes import boxes_from_mask
from .files import save
from .render import PALETTE, compose, heatmap, overlay, trad_lines, trad_mask

__all__ = [
    "compose",
    "heatmap",
    "overlay",
    "trad_mask",
    "trad_lines",
    "PALETTE",
    "boxes_from_mask",
    "save",
]
