"""Tiny-GenImage 子集构建：每生成器 500 真 + 500 假。

输入：D:\\data\\generated\\genimage\\_raw\\validation-*.parquet（pyarrow 读取；HF Image 特征存
在 `image` 结构体的 `bytes` 字段里）
输出：D:\\data\\generated\\genimage\\<generator>\\{real,fake}\\*.png|jpg + 清单 CSV

口径：
- 真实图按 sha256 去重后取 500 张，**硬链接**到每个生成器目录（同一批真图，不重复占空间）；
- 假图按生成器各取 500，sha256 去重；
- 抽样顺序固定（按 parquet 行序 + 确定性抽样索引），同参数两次运行结果一致；
- 许可 CC BY-NC-SA 4.0：仅研究/评测用，不得随产品分发（写进 D:\\data\\README.md）。

用法：
    python scripts/build_genimage_subset.py --per-class 500 --seed 20261129
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

RAW = Path(r"D:\data\generated\genimage\_raw")
OUT = Path(r"D:\data\generated\genimage")
MAN = Path(r"D:\data\manifests")

GENERATORS = {1: "ADM", 2: "BigGAN", 3: "GLIDE", 4: "Midjourney",
              5: "SD14", 6: "SD15", 7: "VQDM", 8: "Wukong"}


def shards() -> list[Path]:
    return sorted(RAW.glob("validation-*.parquet"))


def available_generators(paths: list[Path]) -> dict:
    """只读 generator 列，返回本批分片里真实存在的生成器 {id: name}。"""
    seen = set()
    for path in paths:
        try:
            tbl = pq.read_table(str(path), columns=["generator"])
        except Exception as exc:  # noqa: BLE001
            print("跳过分片 %s：%s" % (path.name, exc))
            continue
        seen.update(int(v) for v in tbl.column("generator").to_pylist())
    return {g: name for g, name in GENERATORS.items() if g in seen}


def iter_rows(paths: list[Path]):
    for p in paths:
        try:
            tbl = pq.read_table(str(p), columns=["image", "label", "generator"])
        except Exception as exc:  # noqa: BLE001  未下完/损坏的分片必须跳过，而不是中断整批
            print("跳过分片 %s：%s" % (p.name, exc))
            continue
        img_col = tbl.column("image").combine_chunks()
        try:
            bytes_col = img_col.field("bytes")          # struct<bytes, path>
        except (AttributeError, KeyError, ValueError):
            bytes_col = img_col.flatten()[0]
        raw = bytes_col.to_pylist()
        lab = tbl.column("label").to_pylist()
        gen = tbl.column("generator").to_pylist()
        if raw is None:
            raise RuntimeError("Image 列结构不符合预期")
        for i, (b, l, g) in enumerate(zip(raw, lab, gen)):
            yield b, int(l), int(g), p.name, i


def save_image(blob: bytes, dst: Path) -> None:
    with Image.open(io.BytesIO(blob)) as im:
        im = im.convert("RGB")
        w, h = im.size
        fmt = "PNG" if dst.suffix.lower() == ".png" else "JPEG"
        im.save(dst, fmt, quality=95 if fmt == "JPEG" else None)


def pick(target: int, seen: set[str]) -> int:
    return target


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=500)
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--limit-scan", type=int, default=0, help="只扫前 N 个 parquet（调试）")
    ap.add_argument("--raw", default=str(RAW))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--manifest-dir", default=str(MAN))
    ap.add_argument("--shard-glob", default="validation-*.parquet",
                    help="只使用匹配的分片（如 *00001* 做 holdout）")
    args = ap.parse_args()

    paths = sorted(Path(args.raw).glob(args.shard_glob))
    # 只使用已完成的分片（与下载脚本的 .done 约定一致）；若没有任何 .done 则退回全部分片
    done = {p.stem for p in Path(args.raw).glob("*.parquet.done")} | {
        p.name[:-5] for p in Path(args.raw).glob("*.parquet.done")}
    if done:
        paths = [p for p in paths if p.name in done or p.stem in done]
    if not paths:
        print("没有可用的已完成分片（%s）" % args.raw)
        return 2
    out_root = Path(args.out)
    man_dir = Path(args.manifest_dir)
    if not paths:
        print("没有找到 _raw/validation-*.parquet，先跑 D:\\work\\scripts\\dl_parallel.py")
        return 2
    if args.limit_scan:
        paths = paths[: args.limit_scan]
    print("读取 %d 个分片：%s" % (len(paths), [p.name for p in paths]))

    real, fake = [], []
    seen: set[str] = set()
    gens = available_generators(paths)
    print("可用生成器 %s" % gens)
    gen_count: dict[int, int] = {g: 0 for g in gens}   # 每生成器独立计数（不能按全局数封顶）
    for blob, lab, gen, shard, row in iter_rows(paths):
        if not blob:
            continue
        h = hashlib.sha256(blob).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        item = {"blob": blob, "sha256": h, "label": lab, "generator": gen, "shard": shard, "row": row}
        if lab == 0:
            if len(real) < args.per_class:
                real.append(item)
        elif gen in gens and gen_count[gen] < args.per_class:
            fake.append(item)
            gen_count[gen] += 1
        if len(real) >= args.per_class and all(v >= args.per_class for v in gen_count.values()):
            break

    per_gen = {g: [f for f in fake if f["generator"] == g][: args.per_class] for g in gens}
    print("真图 %d 张；假图各生成器 %s" % (len(real),
          {GENERATORS[g]: len(v) for g, v in per_gen.items()}))

    rows = []
    real_master = out_root / "_real_master"
    real_master.mkdir(parents=True, exist_ok=True)
    for item in real:
        p = real_master / ("%s.png" % item["sha256"][:16])
        if not p.exists():
            save_image(item["blob"], p)
    for g, name in gens.items():
        for split in ("real", "fake"):
            (out_root / name / split).mkdir(parents=True, exist_ok=True)
        for item in real:
            src = real_master / ("%s.png" % item["sha256"][:16])
            dst = out_root / name / "real" / src.name
            if not dst.exists():
                try:
                    os.link(src, dst)
                except OSError:
                    save_image(item["blob"], dst)
            rows.append({"path": str(dst), "label": 0, "generator": name, "source": "Tiny-GenImage/validation",
                         "sha256": item["sha256"], "seed": args.seed, "gt_path": "", "purpose": "eval"})
        for item in per_gen[g]:
            dst = out_root / name / "fake" / ("%s.png" % item["sha256"][:16])
            if not dst.exists():
                save_image(item["blob"], dst)
            rows.append({"path": str(dst), "label": 1, "generator": name, "source": "Tiny-GenImage/validation",
                         "sha256": item["sha256"], "seed": args.seed, "gt_path": "", "purpose": "eval"})

    man_dir.mkdir(parents=True, exist_ok=True)
    csv_path = man_dir / ("genimage_subset_%d.csv" % args.per_class)
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    summary = {"csv": str(csv_path), "rows": len(rows), "per_class": args.per_class,
               "seed": args.seed, "generators": list(gens.values()),
               "shards": [p.name for p in paths]}
    (man_dir / ("genimage_subset_%d.json" % args.per_class)).write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
