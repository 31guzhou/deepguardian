"""现行资产桥包（B 线，契约 4.7 / 方案 3.1.2-3.1.3）。

只读访问原 ImageTampering 仓库：解析 legacy_root、按需把原仓库根加入 sys.path、
import 原模型模块、统计四项权重与 4 组带 GT 样例。**不复制、不改写原仓库任何文件。**
"""
from .legacy import (
    LEGACY_REQUIRED,
    WEIGHT_FILES,
    add_to_sys_path,
    check_assets,
    import_legacy,
    legacy_root,
    sha256_8,
    weight_meta,
    weight_path,
)

__all__ = [
    "LEGACY_REQUIRED",
    "WEIGHT_FILES",
    "legacy_root",
    "add_to_sys_path",
    "import_legacy",
    "weight_path",
    "weight_meta",
    "sha256_8",
    "check_assets",
]
