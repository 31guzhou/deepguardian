"""K5 稠密通道（P6：CHFM + PatchMatch + DLF）包入口；输出统一 DenseEvidence（CRAF §2.3）。"""
from .channel import analyze, status

__all__ = ["analyze", "status"]
