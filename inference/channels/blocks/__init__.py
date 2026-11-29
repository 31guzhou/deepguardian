"""K6 块级通道（P4 DCT 双量化 + 条件项 Q）包入口；输出统一 BlockEvidence（CRAF §2.3）。"""
from .channel import analyze, status

__all__ = ["analyze", "status"]
