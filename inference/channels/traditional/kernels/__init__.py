"""CRAF 稀疏内核（K1..K4）；统一契约见 base.py。"""
from .base import (  # noqa: F401
    KERNEL_IDS,
    Kernel,
    KernelContext,
    get,
    has,
    mask_from_clusters,
    register,
    run_kernel,
)

__all__ = [
    "KERNEL_IDS",
    "Kernel",
    "KernelContext",
    "get",
    "has",
    "mask_from_clusters",
    "register",
    "run_kernel",
]
