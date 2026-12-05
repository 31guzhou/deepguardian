"""仓库根解析：`DG_ROOT` 环境变量 > 向上查找布局标记 > 回退 `dgcommon` 的第三层父目录。

存在的理由：`dgcommon/config.py` 与测试都用过 `Path(__file__).resolve().parents[2]`
定位 `config/` 与 `calib/`；装成 wheel 后这个相对层级不再成立。收敛到一处，装包场景
只要求部署方给 `DG_ROOT` 或 `DG_CONFIG`。
"""
from __future__ import annotations

import os
from pathlib import Path

_MARKERS = ("config/config.yaml", "pyproject.toml")


def repo_root() -> Path:
    env = os.environ.get("DG_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    here = Path(__file__).resolve()
    for parent in (here, *here.parents):
        if any((parent / marker).exists() for marker in _MARKERS):
            return parent
    return here.parents[2]