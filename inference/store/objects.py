"""对象存储（CONTRACT 4.8；方案 4.5「内容与证据分桶」）：MinIO 两桶 + 本地兜底。

- 两桶：dg-upload（原图/上传件）、dg-evidence（六件图证据）；
- LocalObjectStore：写 <app.data_dir>/objects/<bucket>/<key>，无外部依赖；
- MinioObjectStore：minio 延迟 import，桶不存在时自动创建；
- WORM（`store.worm=true`）：同内容重复写幂等、不同内容拒绝覆盖、拒绝删除；
  MinIO 另按 `store.minio.object_lock_days` 追加 COMPLIANCE 保留期（需桶开 object-lock）；
- get_objects(cfg)：进程内单例；MinIO 不可用且 store.local_fallback=true 时回退本地并标待核查。
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import threading
from io import BytesIO
from pathlib import Path

from ..dgcommon.errors import DGError

__all__ = ["BUCKET_UPLOAD", "BUCKET_EVIDENCE", "LocalObjectStore", "MinioObjectStore",
           "get_objects", "reset_objects"]

BUCKET_UPLOAD = "dg-upload"
BUCKET_EVIDENCE = "dg-evidence"


def _safe_part(text):
    """桶名/对象键校验：含空段、"."、".." 或以 / 开头 -> path_traversal（不允许静默改写）。"""
    raw = str(text or "").replace("\\", "/")
    if not raw or raw.startswith("/") or any(seg in ("", ".", "..") for seg in raw.split("/")):
        raise DGError("path_traversal", "非法对象键: %s" % text)
    return raw


def _brief(exc, limit=200):
    return str(exc).strip().replace("\n", " ")[:limit] or exc.__class__.__name__


def _truthy(value, default=True):
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on") if isinstance(value, str) else bool(value)


def _worm(cfg) -> bool:
    return _truthy(cfg.get("store.worm", False) if cfg is not None else None, False)


def _lock_days(cfg) -> int:
    try:
        return max(0, int(cfg.get("store.minio.object_lock_days", 0) or 0)) if cfg is not None else 0
    except (TypeError, ValueError):
        return 0


def _same_bytes(a: bytes, b: bytes) -> bool:
    return hashlib.sha256(a).hexdigest() == hashlib.sha256(b).hexdigest()


class LocalObjectStore:
    """本地对象存储 <data_dir>/objects/<bucket>/<key>（无外部依赖，可离线跑通）。"""

    driver = "local"

    def __init__(self, cfg=None, detail=None):
        base = (cfg.get("app.data_dir", "var") if cfg is not None else "var") or "var"
        self.root = Path(str(base)) / "objects"
        self.detail = detail
        self.worm = _worm(cfg)

    def _bucket_dir(self, bucket):
        return self.root / _safe_part(bucket)

    def _path(self, bucket, key):
        return self._bucket_dir(bucket) / _safe_part(key)

    def ensure_buckets(self):
        """建目录并返回 {bucket: 绝对路径}。"""
        paths = {name: str(self._bucket_dir(name)) for name in (BUCKET_UPLOAD, BUCKET_EVIDENCE)}
        for path in paths.values():
            Path(path).mkdir(parents=True, exist_ok=True)
        return paths

    def put_bytes(self, bucket, key, data, content_type=None):
        path = self._path(bucket, key)
        blob = bytes(data or b"")
        if self.worm and path.is_file():
            existing = path.read_bytes()
            if _same_bytes(existing, blob):
                return {"bucket": str(bucket), "key": str(key), "path": str(path),
                        "bytes": len(existing), "sha256": hashlib.sha256(existing).hexdigest(),
                        "idempotent": True}
            raise DGError("conflict", "WORM 内容已存在且不同，拒绝覆盖: %s/%s" % (bucket, key))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        return {"bucket": str(bucket), "key": str(key), "path": str(path), "bytes": len(blob),
                "sha256": hashlib.sha256(blob).hexdigest()}

    def get_bytes(self, bucket, key):
        path = self._path(bucket, key)
        if not path.is_file():
            raise DGError("not_found", "对象不存在: %s/%s" % (bucket, key))
        return path.read_bytes()

    def delete(self, bucket, key):
        if self.worm:
            raise DGError("forbidden", "WORM 已启用，拒绝删除: %s/%s" % (bucket, key))
        with contextlib.suppress(FileNotFoundError):
            self._path(bucket, key).unlink()

    def health(self):
        ok = self.detail is None
        return {"driver": "local", "ok": ok,
                "detail": self.detail or "本地对象存储：%s（未启用 minio，待核查）" % self.root}


class MinioObjectStore:
    """MinIO 实现：minio 延迟 import；put/get/delete/ensure_buckets/health。"""

    driver = "minio"

    def __init__(self, cfg):
        self.cfg = cfg
        self._conn = None
        self._lock = threading.Lock()
        self.upload_bucket = str(cfg.get("store.minio.bucket_upload", BUCKET_UPLOAD) or BUCKET_UPLOAD)
        self.evidence_bucket = str(cfg.get("store.minio.bucket_evidence", BUCKET_EVIDENCE) or BUCKET_EVIDENCE)
        self.worm = _worm(cfg)
        self.lock_days = _lock_days(cfg)

    def client(self):
        if self._conn is None:
            with self._lock:
                if self._conn is None:
                    from minio import Minio  # 延迟 import：本机无 minio 时仅在调用点失败
                    self._conn = Minio(str(self.cfg.get("store.minio.endpoint", "127.0.0.1:9000")),
                                       access_key=str(self.cfg.get("store.minio.access_key", "")),
                                       secret_key=str(self.cfg.get("store.minio.secret_key", "")),
                                       secure=_truthy(self.cfg.get("store.minio.secure", False), False))
        return self._conn

    def ensure_buckets(self):
        result = {}
        for name in (self.upload_bucket, self.evidence_bucket):
            exists = bool(self.client().bucket_exists(name))
            if not exists:
                self.client().make_bucket(name)
            result[name] = {"exists": exists, "created": not exists}
        return result

    def _exists(self, bucket, key):
        try:
            self.client().stat_object(str(bucket), str(key))
            return True
        except Exception:  # noqa: BLE001 - 不存在（NoSuchKey）/ 权限错误都按不存在处理，覆盖由 WORM 兜底
            return False

    def put_bytes(self, bucket, key, data, content_type=None):
        blob = bytes(data or b"")
        if self.worm and self._exists(bucket, key):
            existing = self.get_bytes(bucket, key)
            if _same_bytes(existing, blob):
                return {"bucket": str(bucket), "key": str(key), "path": "%s/%s" % (bucket, key),
                        "bytes": len(existing), "sha256": hashlib.sha256(existing).hexdigest(),
                        "idempotent": True}
            raise DGError("conflict", "WORM 内容已存在且不同，拒绝覆盖: %s/%s" % (bucket, key))
        extra = {}
        if self.lock_days > 0:
            from minio.commonconfig import COMPLIANCE
            from minio.retention import Retention

            extra["retention"] = Retention(
                COMPLIANCE, datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=self.lock_days))
        self.client().put_object(str(bucket), str(key), BytesIO(blob), len(blob),
                                 content_type=content_type or "application/octet-stream", **extra)
        return {"bucket": str(bucket), "key": str(key), "path": "%s/%s" % (bucket, key),
                "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}

    def get_bytes(self, bucket, key):
        response = self.client().get_object(str(bucket), str(key))
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def delete(self, bucket, key):
        if self.worm:
            raise DGError("forbidden", "WORM 已启用，拒绝删除: %s/%s" % (bucket, key))
        self.client().remove_object(str(bucket), str(key))

    def health(self):
        try:
            self.ensure_buckets()
            return {"driver": "minio", "ok": True,
                    "detail": "minio 连接正常：%s（桶已就绪）" % self.cfg.get("store.minio.endpoint", "")}
        except Exception as exc:  # noqa: BLE001 - health 不抛异常
            return {"driver": "minio", "ok": False, "detail": "minio 不可用（待核查）：%s" % _brief(exc)}


_OBJECTS = None
_OBJECTS_LOCK = threading.Lock()


def get_objects(cfg=None):
    """进程内单例（CONTRACT 4.8）：minio 不可用且允许兜底时回退 LocalObjectStore 并标待核查。"""
    global _OBJECTS
    with _OBJECTS_LOCK:
        if _OBJECTS is not None:
            return _OBJECTS
        if cfg is None:
            _OBJECTS = LocalObjectStore(None, detail="未提供配置（待核查）：使用本地对象存储")
            return _OBJECTS
        if not _truthy(cfg.get("store.minio.enabled", False), False):
            _OBJECTS = LocalObjectStore(cfg, detail="minio 未启用（store.minio.enabled=false）：本地对象存储（待核查）")
            return _OBJECTS
        try:
            store = MinioObjectStore(cfg)
            store.ensure_buckets()
            _OBJECTS = store
        except Exception as exc:  # noqa: BLE001 - 依赖失败按配置回退或明确 503
            if not _truthy(cfg.get("store.local_fallback", True), True):
                raise DGError("detector_unavailable",
                              "minio 不可用且 store.local_fallback=false（待核查）：%s" % _brief(exc))
            _OBJECTS = LocalObjectStore(
                cfg, detail="minio 不可用（待核查）：%s；已回退 local（<data_dir>/objects）" % _brief(exc))
        return _OBJECTS


def reset_objects():
    """测试/重连用：清空进程内单例。"""
    global _OBJECTS
    with _OBJECTS_LOCK:
        _OBJECTS = None
