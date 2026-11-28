"""store 包（CONTRACT 4.8 / 4.9；方案 4.5 七表、4.6 六键、MinIO 两桶）。

职责：MySQL/内存仓库（repo）、Redis/内存缓存（redis_store）、MinIO/本地对象存储（objects）。
子模块顶层均不 import pymysql / redis / minio，重依赖一律在函数内延迟 import。
"""
from .objects import (
    BUCKET_EVIDENCE,
    BUCKET_UPLOAD,
    LocalObjectStore,
    MinioObjectStore,
    get_objects,
    reset_objects,
)
from .redis_store import Cache, MemoryCache, get_cache, reset_cache
from .repo import MemoryRepo, MySQLRepo, Repo, get_repo, reset_repo

__all__ = [
    "Repo",
    "MemoryRepo",
    "MySQLRepo",
    "get_repo",
    "reset_repo",
    "Cache",
    "MemoryCache",
    "get_cache",
    "reset_cache",
    "LocalObjectStore",
    "MinioObjectStore",
    "get_objects",
    "reset_objects",
    "BUCKET_UPLOAD",
    "BUCKET_EVIDENCE",
]
