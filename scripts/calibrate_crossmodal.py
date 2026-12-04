"""跨模态标定表生成/查看（把"分数可比"这一步变成可执行动作，而不是一句"要标定"）。

用法：
    # 1) 从标定集算分：CSV 两列 source,score_raw（source ∈ image_channel/video_frames/av_sync/audio_dup/text_dup/face_forgery）
    python scripts/calibrate_crossmodal.py fit --csv var/calib_set/av_sync_scores.csv \
        --name av_sync --applicable-to video --source "自建合成A/V v1，含平移/重拉伸负样本"
    # 2) 看哪些源已标定
    python scripts/calibrate_crossmodal.py status

约定（与 inference/arbiter/calib_cross.py 一致，不满足即拒绝建表）：
- 每个源至少 crossmodal.min_calib_n 条（默认 50）；
- 标定集指纹由**输入文件字节**的 sha256 计算并写进表；换文件=换指纹，旧表不会假装还适用；
- 表只存经验分位点（p = 该分高于标定集中多少比例的样本），不存样本本体。
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

DG_ROOT = Path(__file__).resolve().parents[1]
if str(DG_ROOT) not in sys.path:
    sys.path.insert(0, str(DG_ROOT))

from inference.arbiter import calib_cross  # noqa: E402
from inference.dgcommon.config import load_config  # noqa: E402


def _read_scores(path: Path, name: str) -> list:
    scores = []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames and {"source", "score_raw"} <= set(reader.fieldnames):
            for row in reader:
                if str(row.get("source") or "").strip() != name:
                    continue
                scores.append(float(row["score_raw"]))
        else:  # 单列：每行一个分
            fh.seek(0)
            for line in fh:
                text = line.strip()
                if text:
                    scores.append(float(text))
    return scores


def cmd_fit(args: argparse.Namespace, cfg) -> int:
    path = Path(args.csv)
    if not path.exists():
        print("FAIL: 标定集不存在：%s" % path)
        return 1
    scores = _read_scores(path, args.name)
    sha = calib_cross.fingerprint(path.read_bytes())
    try:
        table = calib_cross.fit(args.name, scores, applicable_to=args.applicable_to,
                                dataset_sha256=sha, source=args.source, cfg=cfg,
                                synthetic=bool(args.synthetic))
    except ValueError as exc:
        print("FAIL: %s" % exc)
        return 1
    dst = calib_cross.save(table, cfg)
    print("OK: %s 已标定（n=%d, p 端点=[%.3f, %.3f], 指纹=%s）→ %s" % (
        args.name, table.n, table.p(min(scores)), table.p(max(scores)), sha[:12], dst))
    return 0


def cmd_status(args: argparse.Namespace, cfg) -> int:
    st = calib_cross.status(cfg)
    print("目录：%s（min_n=%d）" % (st["dir"], st["min_n"]))
    for name, item in st["sources"].items():
        print("  %-14s %-12s n=%-4d %s" % (name, "已标定" if item["calibrated"] else "未标定",
                                          item["n"], item["source"] or ""))
    print("说明：未标定的源在跨模态仲裁里只能 report_only；报告中不得写成已标定。")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="跨模态标定表工具")
    sub = parser.add_subparsers(dest="cmd", required=True)
    fit = sub.add_parser("fit", help="由标定集分生成表")
    fit.add_argument("--csv", required=True, help="CSV(source,score_raw) 或单列分文件")
    fit.add_argument("--name", required=True, choices=list(calib_cross.NAMES))
    fit.add_argument("--applicable-to", required=True, help="适用的模态（image/video/audio/text）")
    fit.add_argument("--source", required=True, help="标定集来源说明（写进表，评审要能看到出处）")
    fit.add_argument("--synthetic", action="store_true", help="标定集是合成的（训练/测试用，如实标注）")
    sub.add_parser("status", help="查看各源标定状态")
    args = parser.parse_args(argv)
    cfg = load_config()
    return cmd_fit(args, cfg) if args.cmd == "fit" else cmd_status(args, cfg)


if __name__ == "__main__":
    raise SystemExit(main())
