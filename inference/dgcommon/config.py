"""配置加载：DG/config/config.yaml + 环境变量覆盖 + 路径解析。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from .paths import repo_root

__all__ = ["Config", "load_config", "load_scenes", "DG_ROOT",
           "instance_count", "requires_shared", "shared_store_error"]

DG_ROOT = repo_root()

_ENV_MAP = {
    "DG_LEGACY_ROOT": "app.legacy_root",
    "DG_DATA_DIR": "app.data_dir",
    "DG_INTERNAL_TOKEN": "app.internal_token",
    "DG_DEVICE": "deep.device",
    "DG_HOST": "server.inference_host",
    "DG_PORT": "server.inference_port",
    "DG_GATEWAY_PORT": "server.gateway_port",
    "DG_MYSQL_HOST": "store.mysql.host",
    "DG_MYSQL_PORT": "store.mysql.port",
    "DG_MYSQL_USER": "store.mysql.user",
    "DG_MYSQL_PASSWORD": "store.mysql.password",
    "DG_MYSQL_DATABASE": "store.mysql.database",
    "DG_REDIS_HOST": "store.redis.host",
    "DG_REDIS_PORT": "store.redis.port",
    "DG_REDIS_ENABLED": "store.redis.enabled",
    "DG_MINIO_ENDPOINT": "store.minio.endpoint",
    "DG_MINIO_ACCESS_KEY": "store.minio.access_key",
    "DG_MINIO_SECRET_KEY": "store.minio.secret_key",
    "DG_MINIO_ENABLED": "store.minio.enabled",
    "DG_OBJECT_LOCK_DAYS": "store.minio.object_lock_days",
    "DG_WORM": "store.worm",
    "DG_STORE_DRIVER": "store.driver",
    "DG_JWT_SECRET": "api.jwt_secret",
    "DG_DEEP_BACKEND": "deep.backend",
    "DG_TRAD_BACKEND": "traditional.backend",
    "DG_ENV": "app.env",
    "DG_INSTANCES": "app.instances",
    "DG_METRICS_ENABLED": "app.metrics_enabled",
    "DG_REQUIRE_SHARED_STORE": "app.require_shared_store",
    "DG_ALLOW_STUB": "deep.allow_stub",
    "DG_TRAD_ALLOW_STUB": "traditional.allow_stub",
    "DG_PUBLIC_EVIDENCE": "app.public_evidence",
}


def _set_path(tree: Dict[str, Any], dotted: str, value: Any) -> None:
    node = tree
    parts = dotted.split(".")
    for p in parts[:-1]:
        node = node.setdefault(p, {})
        if not isinstance(node, dict):
            return
    node[parts[-1]] = value


def _coerce(text: str) -> Any:
    low = text.strip().lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return text


class Config:
    """点路径访问的只读配置：cfg.get("deep.weights.mvssnet")。"""

    def __init__(self, data: Dict[str, Any], root: Path, source: Path) -> None:
        self._data = data
        self.root = Path(root)
        self.source = Path(source)
        self._resolve_paths()

    def _abs(self, p: str) -> str:
        pp = Path(p)
        if pp.is_absolute():
            return str(pp)
        return str((self.root / pp).resolve())

    def _resolve_paths(self) -> None:
        app = self._data.setdefault("app", {})
        for key in ("legacy_root", "data_dir"):
            if app.get(key):
                app[key] = self._abs(app[key])
        data_dir = app.get("data_dir", str(self.root / "var"))
        app.setdefault("evidence_dir", os.path.join(data_dir, "evidence"))
        app.setdefault("upload_dir", os.path.join(data_dir, "uploads"))
        for key in ("evidence_dir", "upload_dir"):
            if app.get(key):
                app[key] = self._abs(app[key])
        bench = self._data.setdefault("bench", {})
        if bench.get("out_dir"):
            bench["out_dir"] = self._abs(bench["out_dir"])
        if not bench.get("gt_dir"):
            bench["gt_dir"] = str(Path(app.get("legacy_root", "")) / "data_example")

    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self._data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node if node is not None else default

    def __getitem__(self, dotted: str) -> Any:
        sentinel = object()
        value = self.get(dotted, sentinel)
        if value is sentinel:
            raise KeyError(dotted)
        return value

    def __contains__(self, dotted: str) -> bool:
        sentinel = object()
        return self.get(dotted, sentinel) is not sentinel

    def section(self, name: str) -> Dict[str, Any]:
        value = self.get(name, {})
        return dict(value) if isinstance(value, dict) else {}

    def as_dict(self) -> Dict[str, Any]:
        import copy

        return copy.deepcopy(self._data)

    def with_override(self, dotted: str, value: Any) -> "Config":
        """测试/联调用：单点覆盖，返回自身。不用于生产配置。"""
        _set_path(self._data, dotted, value)
        self._resolve_paths()
        return self

    def env_override(self, environ: Optional[Dict[str, str]] = None) -> "Config":
        env = os.environ if environ is None else environ
        for env_key, dotted in _ENV_MAP.items():
            raw = env.get(env_key)
            if raw is None or raw == "":
                continue
            _set_path(self._data, dotted, _coerce(raw))
        self._resolve_paths()
        return self


def instance_count(cfg: Any) -> int:
    """app.instances：本服务副本数语义（>=1）。"""
    try:
        value = int(cfg.get("app.instances", 1) or 1)
    except (TypeError, ValueError):
        value = 1
    return max(1, value)


def requires_shared(cfg: Any) -> bool:
    """app.require_shared_store：auto=prod 必须共享存储；否则按 true/false。"""
    raw = str(cfg.get("app.require_shared_store", "auto") or "auto").strip().lower()
    if raw in ("auto", ""):
        return str(cfg.get("app.env", "dev") or "dev").strip().lower() == "prod"
    return raw in ("1", "true", "yes", "on")


def shared_store_error(cfg: Any, cache: Any, repo: Any = None) -> Optional[str]:
    """多实例且要求共享存储时校验驱动；返回错误说明（无问题返回 None）。"""
    if instance_count(cfg) <= 1 or not requires_shared(cfg):
        return None
    problems = []
    cache_driver = str(getattr(cache, "driver", "") or "unknown")
    if cache_driver != "redis":
        problems.append("cache.driver=%s" % cache_driver)
    if repo is not None:
        repo_driver = str(getattr(repo, "driver", "") or "unknown")
        if repo_driver != "mysql":
            problems.append("repo.driver=%s" % repo_driver)
    if not problems:
        return None
    return "instances=%d 要求共享存储（app.require_shared_store=true），但 %s" % (
        instance_count(cfg), "、".join(problems))


def load_config(path: Optional[str] = None) -> Config:
    """加载配置。优先级：显式 path > $DG_CONFIG > DG/config/config.yaml。"""
    import yaml

    env_path = os.environ.get("DG_CONFIG")
    cfg_path = Path(path or env_path or (DG_ROOT / "config" / "config.yaml"))
    if not cfg_path.is_absolute():
        cfg_path = (DG_ROOT / cfg_path).resolve()
    if not cfg_path.exists():
        raise FileNotFoundError("配置文件不存在: %s" % cfg_path)
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError("配置根节点必须是 mapping: %s" % cfg_path)
    return Config(data, DG_ROOT, cfg_path).env_override()


def load_scenes(cfg: Optional[Config] = None) -> Dict[str, Dict[str, Any]]:
    import yaml

    base = (cfg.source.parent if cfg else DG_ROOT / "config") / "scenes.yaml"
    if not base.exists():
        return {"free": {"label": "免费体验", "traditional": True, "evidence": "all", "report_template": "basic"}}
    data = yaml.safe_load(base.read_text(encoding="utf-8")) or {}
    return dict(data.get("scenes", {}))
