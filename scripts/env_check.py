"""环境自检：Python/依赖/现行资产/端口/配置路径。用法：python scripts/env_check.py"""
from __future__ import annotations

import importlib
import json
import os
import socket
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))


def _mod(name: str) -> str:
    try:
        mod = importlib.import_module(name)
        return getattr(mod, "__version__", "ok")
    except Exception as exc:  # noqa: BLE001
        return "缺失 (%s)" % exc.__class__.__name__ + ": " + str(exc)[:80]


def _port(host: str, port: int) -> str:
    sock = socket.socket()
    sock.settimeout(0.4)
    try:
        return "占用" if sock.connect_ex((host, port)) == 0 else "空闲"
    finally:
        sock.close()


def main() -> int:
    print("== Python ==")
    print(sys.version)
    print("== 依赖 ==")
    for name in ("numpy", "yaml", "PIL", "cv2", "torch", "torchvision", "flask", "pymysql", "redis", "minio", "waitress"):
        print("  %-12s %s" % (name, _mod(name)))

    print("== 配置 ==")
    from inference.dgcommon.config import load_config

    cfg = load_config()
    for key in ("app.legacy_root", "app.data_dir", "app.upload_dir", "app.evidence_dir", "bench.gt_dir"):
        print("  %-18s %s" % (key, cfg.get(key)))

    print("== 现行资产（1.57 GB 四权重） ==")
    try:
        from inference.assets.legacy import check_assets

        assets = check_assets(cfg)
        # 契约 4.7：weights 是 list[{name,path,exists,bytes,sha256_8}]，不是 dict
        for item in assets.get("weights") or []:
            print("  %-22s exists=%s bytes=%s" % (item.get("name"), item.get("exists"), item.get("bytes")))
        print("  weights_total_bytes = %s (%.3f GB)" % (
            assets.get("weights_total_bytes"), float(assets.get("weights_total_gb") or 0.0)))
        for item in assets.get("samples") or []:
            print("  sample %-55s exists=%s" % (item.get("name"), item.get("image_exists")))
        print("  assets_ok = %s" % assets.get("ok"))
    except Exception as exc:  # noqa: BLE001
        print("  [待核查] check_assets 失败：%s" % exc)

    print("== 端口 ==")
    print("  gateway 8080: %s" % _port("127.0.0.1", 8080))
    print("  inference 8081: %s" % _port("127.0.0.1", 8081))
    print("  mysql 3306: %s" % _port("127.0.0.1", 3306))
    print("  redis 6379: %s" % _port("127.0.0.1", 6379))
    print("  minio 9000: %s" % _port("127.0.0.1", 9000))
    print("== 结论 ==")
    print("缺 cv2/torch 时：真实推理与 SIFT 通道不可跑，只能走 stub（结果标待核查）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
