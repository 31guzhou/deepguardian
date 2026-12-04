"""独立证据族权重下载（仓库外，不入库）：人脸 ViT / 音频 wav2vec2 / 视频时序 RAFT。

用法：
    python scripts/fetch_independent_models.py --all          # 三路全下（约 740 MB）
    python scripts/fetch_independent_models.py --face
    python scripts/fetch_independent_models.py --check        # 只看当前可用性，不下载

来源与许可（写进 docs/MULTIMODAL.md §10，下载前请自行复核上游许可）：
- face  : agasta/virtus（MIT；HF 镜像）→ config + model.safetensors + preprocessor_config
- audio : WWWxp/wav2vec2_spoof_dection1（Apache-2.0；HF 镜像）→ config + pytorch_model.bin + 预处理
- video : torchvision RAFT-large C_T_SKHT_V2（BSD-3 系；download.pytorch.org）

默认落在 config.yaml 的 independent.*.weights 指定目录；--out 可改根目录。
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import urllib.request
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

HF = os.environ.get("DG_HF_MIRROR", "https://hf-mirror.com")

PLAN = {
    "face": [
        ("%s/agasta/virtus/resolve/main/config.json" % HF, "config.json"),
        ("%s/agasta/virtus/resolve/main/preprocessor_config.json" % HF, "preprocessor_config.json"),
        ("%s/agasta/virtus/resolve/main/model.safetensors" % HF, "model.safetensors"),
    ],
    "audio": [
        ("%s/WWWxp/wav2vec2_spoof_dection1/resolve/main/config.json" % HF, "config.json"),
        ("%s/WWWxp/wav2vec2_spoof_dection1/resolve/main/preprocessor_config.json" % HF, "preprocessor_config.json"),
        ("%s/WWWxp/wav2vec2_spoof_dection1/resolve/main/pytorch_model.bin" % HF, "pytorch_model.bin"),
    ],
    "video": [
        ("https://download.pytorch.org/models/raft_large_C_T_SKHT_V2-ff5fadd5.pth",
         "raft_large_C_T_SKHT_V2.pth"),
    ],
}


def _fetch(url: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, 10):
        have = dest.stat().st_size if dest.exists() else 0
        headers = {"User-Agent": "dg-fetch/1"}
        if have:
            headers["Range"] = "bytes=%d-" % have
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=90) as resp:
                total = resp.headers.get("Content-Length")
                with open(dest, "ab" if have else "wb") as fh:
                    while True:
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        fh.write(chunk)
            print("  ok: %s (%.1f MB)" % (dest.name, dest.stat().st_size / 1e6), flush=True)
            return True
        except Exception as exc:  # noqa: BLE001
            print("  attempt %d failed for %s: %s" % (attempt, dest.name, exc), flush=True)
            time.sleep(min(60, 5 * attempt))
    return False


def main(argv=None) -> int:
    cfg = None
    try:
        from inference.dgcommon.config import load_config

        cfg = load_config()
    except Exception:  # noqa: BLE001  无配置时用默认目录
        cfg = None
    parser = argparse.ArgumentParser(description="下载独立证据族权重（仓库外）")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--face", action="store_true")
    parser.add_argument("--audio", action="store_true")
    parser.add_argument("--video", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", default="", help="根目录（默认取 config 的 independent.*.weights 所在目录）")
    args = parser.parse_args(argv)

    if args.check or not (args.all or args.face or args.audio or args.video):
        from inference.channels import independent

        st = independent.status(cfg)
        for kind, item in st["sources"].items():
            print("%-10s %-12s %s" % (kind, "available" if item["available"] else "unavailable", item["weights"]))
        return 0

    kinds = ["face", "audio", "video"] if args.all else [k for k in ("face", "audio", "video") if getattr(args, k)]
    root = Path(args.out) if args.out else None
    ok = True
    for kind in kinds:
        dest_dir = root / kind if root else None
        if dest_dir is None:
            key = "independent.%s.weights" % ("video_temporal" if kind == "video" else kind)
            value = str(cfg.get(key, "") or "") if cfg is not None else ""
            base = Path(value) if value else None
            if base is None:
                print("FAIL: 配置里没有 %s，且未给 --out" % key)
                ok = False
                continue
            dest_dir = base.parent if kind == "video" else base
        for url, name in PLAN[kind]:
            if not _fetch(url, dest_dir / name):
                ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
