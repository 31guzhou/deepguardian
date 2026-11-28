"""现行资产桥（B 线）：只读解析 / import 原 ImageTampering 仓库（契约 4.7，方案 3.1.2-3.1.3）。

职责与边界：
1. `legacy_root` 解析 app.legacy_root 并校验 app.py / models / common 存在，缺失抛
   DGError("detector_unavailable")；
2. `add_to_sys_path` 把原仓库根前置到 sys.path（只读，不复制）；
3. `import_legacy` 导入原仓库 models.mvssnet / models.resfcn / common.tools /
   common.utils / common.transforms；
4. `weight_path` / `weight_meta` / `check_assets` 统计四个权重文件与 data_example
   4 组 jpg+gt 的存在性、字节数、sha256 前 8 位（大文件分块读并缓存）。

红线：本模块绝不写 / 改 / 删原仓库任何文件；顶层只 import 标准库 + dgcommon，
因此无 torch / cv2 的环境也能 import。
"""
from __future__ import annotations

import hashlib
import importlib
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..dgcommon.errors import DGError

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

# 方案 3.1.3 参数表：四个权重（casia 两份 + defacto 两份）。合计字节数按实际 stat 求和，
# 不写死方案里的“1.57GB / 588MB / 198MB”，避免与实际资产不一致时伪造数值。
WEIGHT_FILES: Dict[str, str] = {
    "mvssnet_casia": "pre_model/mvssnet_casia.pt",
    "resfcn_casia": "pre_model/resfcn_casia.pt",
    "mvssnet_defacto": "pre_model/mvssnet_defacto.pt",
    "resfcn_defacto": "pre_model/resfcn_defacto.pt",
}

# 契约 4.7：legacy_root 必须至少含 app.py、models/、common/ 三项
LEGACY_REQUIRED = ("app.py", "models", "common")

_DATA_EXAMPLE = "data_example"
_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".bmp")
_HASH_CHUNK = 4 * 1024 * 1024  # 4MB 分块，避免一次性读入 588MB 权重

_SHA_CACHE: Dict[str, tuple] = {}
_SHA_LOCK = threading.Lock()

# 允许的权重名别名（weight_path 接受短名 / 文件名 / pre_model 相对路径）
_WEIGHT_ALIASES = {
    "mvssnet": "mvssnet_casia",
    "resfcn": "resfcn_casia",
    "mvssnet_pt": "mvssnet_casia",
    "resfcn_pt": "resfcn_casia",
}


def _cfg_get(cfg: Any, dotted: str, default: Any = None) -> Any:
    """兼容 Config 对象与普通 dict 的点路径读取。"""
    if cfg is None:
        return default
    getter = getattr(cfg, "get", None)
    if callable(getter):
        try:
            value = getter(dotted, default)
        except TypeError:  # 某些 dict 风格的 get 只接受一个参数
            value = getter(dotted)
        if value is not None:
            return value
        return default
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return default if node is None else node


def legacy_root(cfg: Any) -> Path:
    """解析并校验原仓库根目录（契约 4.7 / 方案 3.1.2）。

    app.legacy_root 由 dgcommon.config 解析成绝对路径；缺失、不是目录、
    或缺少 app.py / models / common 时统一抛 DGError("detector_unavailable")，
    由 /healthz 与启动期 fail-fast 呈现为 503。
    """
    raw = _cfg_get(cfg, "app.legacy_root", None)
    if not raw:
        raise DGError("detector_unavailable", "app.legacy_root 未配置", details={"miss": "legacy_root"})
    path = Path(str(raw)).expanduser()
    if not path.is_absolute():
        root = getattr(cfg, "root", None) or _cfg_get(cfg, "root", None)
        if root:
            path = Path(str(root)) / path
    try:
        path = path.resolve()
    except OSError:
        path = path.absolute()
    if not path.is_dir():
        raise DGError(
            "detector_unavailable",
            "legacy_root 不是目录: %s" % path,
            details={"path": str(path)},
        )
    missing = [name for name in LEGACY_REQUIRED if not (path / name).exists()]
    if missing:
        raise DGError(
            "detector_unavailable",
            "legacy_root 缺少必需项: %s" % ", ".join(missing),
            details={"path": str(path), "missing": missing},
        )
    return path


def add_to_sys_path(cfg: Any) -> Path:
    """把原仓库根前置到 sys.path（只读，不复制；契约 4.7）。"""
    root = legacy_root(cfg)
    text = str(root)
    while text in sys.path:
        sys.path.remove(text)
    sys.path.insert(0, text)
    return root


def _evict_foreign(module: str, root: Path) -> None:
    """若同名模块已从别处加载（例如别的 legacy 副本），先清掉再导入。"""
    top = module.split(".")[0]
    loaded = sys.modules.get(top)
    if loaded is None:
        return
    file_path = getattr(loaded, "__file__", "") or ""
    try:
        inside = Path(file_path).resolve().is_relative_to(root) if file_path else False
    except (OSError, ValueError):
        inside = False
    if not inside:
        for name in [n for n in sys.modules if n == top or n.startswith(top + ".")]:
            sys.modules.pop(name, None)


def import_legacy(module: str, cfg: Any):
    """import 原仓库模块（契约 4.7 / 方案 3.1.2）。

    允许的顶层包：models / common。torch / cv2 缺失时底层 ImportError 被
    转成 DGError("detector_unavailable")，不向上泄露堆栈。
    """
    name = str(module or "").strip()
    top = name.split(".")[0]
    if not name or top not in ("models", "common"):
        raise DGError(
            "invalid_request",
            "import_legacy 只允许 models.* / common.*，收到: %s" % (module,),
        )
    root = add_to_sys_path(cfg)
    _evict_foreign(name, root)
    try:
        return importlib.import_module(name)
    except Exception as exc:  # noqa: BLE001 - 依赖缺失/原仓库语法错误统一转业务错误
        raise DGError(
            "detector_unavailable",
            "import_legacy(%s) 失败: %s" % (name, exc),
            details={"module": name, "legacy_root": str(root)},
        )


def _canonical_weight(name: str) -> str:
    text = str(name or "").strip().replace("\\", "/")
    if "/" in text:
        text = text.rsplit("/", 1)[-1]
    low = text.lower()
    if low.endswith(".pt"):
        low = low[:-3]
    low = _WEIGHT_ALIASES.get(low, low)
    if low not in WEIGHT_FILES:
        raise DGError(
            "detector_unavailable",
            "未知权重名: %s" % (name,),
            details={"available": sorted(WEIGHT_FILES)},
        )
    return low


def weight_path(cfg: Any, name: str) -> Path:
    """返回权重文件路径（契约 4.7）。仅做路径解析，不因文件缺失而抛错。"""
    key = _canonical_weight(name)
    return legacy_root(cfg) / WEIGHT_FILES[key]


def sha256_8(path: Any) -> Optional[str]:
    """分块计算文件 sha256 的前 8 位；按 (size, mtime_ns) 缓存，重复调用不重读。"""
    p = Path(str(path))
    try:
        stat = p.stat()
    except OSError:
        return None
    if not p.is_file():
        return None
    cache_key = str(p)
    with _SHA_LOCK:
        hit = _SHA_CACHE.get(cache_key)
        if hit and hit[0] == stat.st_size and hit[1] == stat.st_mtime_ns:
            return hit[2]
    digest = hashlib.sha256()
    try:
        with open(p, "rb") as handle:
            while True:
                chunk = handle.read(_HASH_CHUNK)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        return None
    value = digest.hexdigest()[:8]
    with _SHA_LOCK:
        _SHA_CACHE[cache_key] = (stat.st_size, stat.st_mtime_ns, value)
    return value


def weight_meta(cfg: Any, name: str) -> Dict[str, Any]:
    """单个权重的逐项信息（存在性 / 字节数 / sha256 前 8 位）。"""
    key = _canonical_weight(name)
    p = weight_path(cfg, key)
    exists = p.is_file()
    return {
        "name": key,
        "path": str(p),
        "exists": bool(exists),
        "bytes": int(p.stat().st_size) if exists else 0,
        "sha256_8": sha256_8(p) if exists else None,
    }


def _scan_samples(root: Path) -> List[Dict[str, Any]]:
    """扫描 data_example 下的 jpg 与同名 _gt.png（方案 7.2 的 4 组样例）。"""
    folder = root / _DATA_EXAMPLE
    if not folder.is_dir():
        return []
    images = []
    try:
        for item in sorted(folder.iterdir()):
            if not item.is_file():
                continue
            if item.suffix.lower() not in _IMAGE_SUFFIXES:
                continue
            if item.stem.lower().endswith("_gt"):
                continue
            images.append(item)
    except OSError:
        return []
    out: List[Dict[str, Any]] = []
    for image in images:
        gt = image.with_name(image.stem + "_gt.png")
        out.append(
            {
                "name": image.stem,
                "image_path": str(image),
                "image_exists": image.is_file(),
                "image_bytes": int(image.stat().st_size) if image.is_file() else 0,
                "gt_path": str(gt),
                "gt_exists": gt.is_file(),
                "gt_bytes": int(gt.stat().st_size) if gt.is_file() else 0,
            }
        )
    return out


def check_assets(cfg: Any) -> Dict[str, Any]:
    """统计权重与样例资产（契约 4.7，方案 3.1.3 / 7.2）。

    返回：
        legacy_root, weights[{name,path,exists,bytes,sha256_8}], weights_total_bytes,
        weights_present/weights_count/weights_missing,
        samples[{name,image_path,image_exists,image_bytes,gt_path,gt_exists,gt_bytes}],
        sample_count/samples_complete, ok, note。
    合计字节数一律按实际 stat 求和，不写死 1.57GB；缺失项 bytes=0、sha256_8=None。
    """
    root = legacy_root(cfg)
    weights = [weight_meta(cfg, name) for name in WEIGHT_FILES]
    samples = _scan_samples(root)
    weights_ok = all(item["exists"] for item in weights)
    samples_complete = bool(samples) and all(
        item["image_exists"] and item["gt_exists"] for item in samples
    )
    total = int(sum(int(item["bytes"]) for item in weights))
    return {
        "legacy_root": str(root),
        "weights": weights,
        "weights_count": len(weights),
        "weights_present": int(sum(1 for item in weights if item["exists"])),
        "weights_total_bytes": total,
        "weights_total_gb": round(total / float(1024 ** 3), 3) if total else 0.0,
        "weights_missing": [item["name"] for item in weights if not item["exists"]],
        "samples": samples,
        "sample_count": len(samples),
        "samples_complete": bool(samples_complete),
        "ok": bool(weights_ok and samples_complete),
        "note": "字节数为实际 stat 求和；sha256_8 为分块读取权重后的前 8 位；只读统计，不复制原仓库",
    }
