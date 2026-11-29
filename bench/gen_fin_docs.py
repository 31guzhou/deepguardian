"""自建金融单据集（合成，标签完全可控）：发票 / 银行回单 / 对账单。

为什么不用公开集：目标是"金融材料"这一材料域，公开集多是英文表单（FUNSD/XFUND），
材料域不匹配；合成集的标签、退化链、篡改位置都已知，适合做融合算子的 A/B，不适合
宣称准确率（docs/FUSION_V2.md §5 如实写明）。

三类篡改（对齐既有 AIGC 判据的语义边界）：
- `doc_local`：局部改金额（只改一个数字格）→ 局部流形偏离；
- `doc_copy_row`：整行复制粘贴（复制-移动，同一段数字页内出现两次）→ 稀疏通道可抓；
- `doc_whole`：整页按另一套版式参数重排（字号/边距/行距整体偏移）→ 全局分布偏移
  （**代理**：不是扩散模型生成，文档里不得写成"生成式伪造"）。

划分：模板 0-5 → calib 分片（拟合 CDF / 权重 / τ），模板 6-11 → eval 分片（不参与任何拟合）。
全量 240 张 = 60 clean + 180 fake；两个分片各 30 clean + 90 fake。

用法：python -m bench.gen_fin_docs --out D:\\data\\fin_docs --manifest D:\\data\\manifests\\fin_docs_240.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 900, 1270
FONT_TITLE = r"C:\Windows\Fonts\simhei.ttf"
FONT_BODY = r"C:\Windows\Fonts\simsun.ttc"
FONT_NUM = r"C:\Windows\Fonts\msyh.ttc"
TEMPLATES = ("invoice", "receipt", "statement")
DEGRADES = ("png", "qf95", "qf80", "qf60", "resize")
FAKE_KINDS = ("doc_local", "doc_copy_row", "doc_whole")

BASE_STYLE: Dict[str, Any] = {"font": 0, "margin": 0, "leading": 0.0, "gray": 0}
WHOLE_STYLE: Dict[str, Any] = {"font": 3, "margin": 7, "leading": 0.18, "gray": 6}


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def _rng(*parts: Any) -> np.random.Generator:
    return np.random.default_rng(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


def _amounts(rng: np.random.Generator) -> Dict[str, Any]:
    qty = int(rng.integers(1, 9))
    unit = float(np.round(rng.uniform(120, 4800), 2))
    amt = round(qty * unit, 2)
    tax = round(amt * 0.13, 2)
    return {"qty": qty, "unit": unit, "amt": amt, "tax": tax, "total": round(amt + tax, 2),
            "no": "%08d" % int(rng.integers(10 ** 7, 10 ** 8 - 1)),
            "date": "2026-%02d-%02d" % (int(rng.integers(1, 13)), int(rng.integers(1, 29)))}


def _rows(rng: np.random.Generator, n: int) -> List[Tuple[str, float, float]]:
    bal = float(rng.integers(20000, 90000))
    out = []
    for i in range(n):
        delta = round(float(rng.uniform(-8000, 12000)), 2)
        bal = round(bal + delta, 2)
        out.append(("2026-11-%02d" % (3 + i), ("转账" if i % 2 == 0 else "消费") + "%d" % (100 + i), delta, bal))
    return out


def _text(dr: ImageDraw.ImageDraw, xy: Tuple[int, int], s: str, font: ImageFont.FreeTypeFont,
          fill: int = 0) -> None:
    dr.text(xy, s, font=font, fill=(fill, fill, fill))


def _rmb_upper(x: float) -> str:
    """金额大写（整数分算）；必须与小写严格一致，否则整页看起来就像被改过。"""
    d = "零壹贰叁肆伍陆柒捌玖"
    unit = ("", "拾", "佰", "仟")
    group = ("", "万", "亿")
    cents = int(round(float(x) * 100))
    yuan, jiao, fen = cents // 100, (cents % 100) // 10, cents % 10
    parts: List[str] = []
    gi, v = 0, yuan
    while v > 0:
        g, v = v % 10000, v // 10000
        if g == 0:
            if parts:
                parts.insert(0, "零")
        else:
            s, zero = "", False
            for i in range(3, -1, -1):
                dig = (g // 10 ** i) % 10
                if dig == 0:
                    zero = bool(s)
                else:
                    s += ("零" if zero else "") + d[dig] + unit[i]
                    zero = False
            if v > 0 and g < 1000:      # 高位组在前，低位组不足千位要补"零"
                s = "零" + s
            parts.insert(0, s + group[gi])
        gi += 1
    intpart = "".join(parts) if yuan else "零"
    if jiao == 0 and fen == 0:
        return intpart + "元整"
    tail = (d[jiao] + "角" if jiao else "零") + (d[fen] + "分" if fen else "")
    return intpart + "元" + tail


def render(template: str, seed: int, style: Dict[str, Any]) -> Tuple[Image.Image, List[Tuple[int, int, int, int]]]:
    """画一页单据；返回 (图像, 可用于篡改的金额格矩形列表)。"""
    rng = _rng(template, seed)
    fs = int(style["font"])
    m = 40 + int(style["margin"])
    lead = float(style["leading"])
    g = 255 - int(style["gray"])
    img = Image.new("RGB", (W, H), (g, g, g))
    dr = ImageDraw.Draw(img)
    f_title = _font(FONT_TITLE, 30 + fs)
    f_sub = _font(FONT_BODY, 17 + fs)
    f_body = _font(FONT_BODY, 15 + fs)
    f_num = _font(FONT_NUM, 16 + fs)
    cells: List[Tuple[int, int, int, int]] = []

    if template == "invoice":
        a = _amounts(rng)
        _text(dr, (m + 150, m), "广东增值税普通发票", f_title, 20)
        _text(dr, (W - m - 210, m + 6), "发票代码 4400%06d" % int(rng.integers(1, 999999)), f_sub)
        _text(dr, (W - m - 210, m + 30), "发票号码 %s" % a["no"], f_sub)
        y = m + 80
        _text(dr, (m, y), "购买方  名称：广州明鉴科技有限公司" + " " * (4 + fs), f_body)
        _text(dr, (m, y + 26), "纳税人识别号：91440101MA5%08d" % int(rng.integers(1, 99999999)), f_body)
        y += 70
        cols = [m, m + 300, m + 380, m + 500, m + 640, m + 760, W - m]
        dr.line([(m, y), (W - m, y)], fill=(0, 0, 0), width=2)
        heads = ("货物或应税劳务名称", "数量", "单价", "金额", "税率", "税额")
        for i, h in enumerate(heads):
            _text(dr, (cols[i] + 6, y + 8), h, f_sub)
        y += 34
        dr.line([(m, y), (W - m, y)], fill=(0, 0, 0), width=1)
        for r in range(4):
            y += int(38 * (1 + lead))
            name = ("办公用品", "技术服务费", "耗材", "软件订阅")[r]
            _text(dr, (cols[0] + 6, y), "%s-%d" % (name, r + 1), f_body)
            vals = [str(a["qty"]), "%.2f" % a["unit"], "%.2f" % a["amt"], "13%", "%.2f" % a["tax"]]
            for i, v in enumerate(vals):
                _text(dr, (cols[i + 1] + 6, y), v, f_num)
                if i in (2, 4):
                    cells.append((cols[i + 1] + 4, y - 2, 96, 24))
            dr.line([(m, y + 26), (W - m, y + 26)], fill=(150, 150, 150), width=1)
        y += 60
        _text(dr, (m, y), "价税合计（大写） 人民币" + _rmb_upper(a["total"]), f_sub)
        _text(dr, (W - m - 200, y), "（小写）￥%.2f" % a["total"], f_num)
        cells.append((W - m - 130, y - 2, 118, 24))
        y += 50
        _text(dr, (m, y), "销售方  名称：广州穗源商贸有限公司", f_body)
        _text(dr, (m, y + 26), "收款人：李伟    复核：张敏    开票日期：%s" % a["date"], f_body)
        dr.ellipse([W - m - 170, y + 40, W - m - 20, y + 150], outline=(170, 30, 30), width=3)
        _text(dr, (W - m - 148, y + 88), "发票专用章", f_sub, 120)
    elif template == "receipt":
        a = _amounts(rng)
        _text(dr, (m + 120, m), "中国工商银行  电子回单", f_title, 20)
        _text(dr, (W - m - 260, m + 10), "回单编号：%s" % a["no"], f_sub)
        y = m + 90
        for label, val in (("付款人户名", "广州明鉴科技有限公司"), ("付款人账号", "6222 0210 01%09d" % int(rng.integers(1, 999999999))),
                           ("收款人户名", "广州穗源商贸有限公司"), ("收款人账号", "6217 0012 00%09d" % int(rng.integers(1, 999999999))),
                           ("开户行", "中国工商银行广州天河支行")):
            _text(dr, (m, y), label, f_sub)
            _text(dr, (m + 150, y), val, f_body)
            dr.line([(m, y + 28), (W - m, y + 28)], fill=(200, 200, 200), width=1)
            y += 44
        y += 12
        _text(dr, (m, y), "交易金额（小写）", f_sub)
        _text(dr, (m + 190, y), "￥%.2f" % a["total"], _font(FONT_NUM, 26 + fs))
        cells.append((m + 186, y - 2, 190, 34))
        _text(dr, (m, y + 40), "交易金额（大写）  人民币" + _rmb_upper(a["total"]), f_body)
        _text(dr, (m, y + 80), "用途：", f_body)
        _text(dr, (m + 92, y + 80), "%s" % ("货款" if int(rng.integers(0, 2)) else "服务费"), f_body)
        cells.append((m + 90, y + 78, 120, 24))
        _text(dr, (m, y + 110), "交易时间：", f_body)
        _text(dr, (m + 150, y + 110), "%s 09:%02d:%02d" % (a["date"], int(rng.integers(0, 60)),
                                                          int(rng.integers(0, 60))), f_body)
        cells.append((m + 148, y + 108, 200, 24))
        dr.rectangle([m, y + 150, W - m, y + 154], fill=(0, 0, 0))
        _text(dr, (m, y + 170), "本回单为电子凭证，可在中国工商银行网站验证。", f_body, 120)
    else:
        rows = _rows(rng, 9)
        _text(dr, (m + 120, m), "账户交易明细对账单", f_title, 20)
        _text(dr, (W - m - 300, m + 8), "账号 6222 0210 01%09d" % int(rng.integers(1, 999999999)), f_sub)
        y = m + 70
        heads = ("日期", "摘要", "发生额", "余额")
        xs = [m, m + 130, m + 330, m + 560]
        for i, h in enumerate(heads):
            _text(dr, (xs[i] + 6, y), h, f_sub)
        dr.line([(m, y + 28), (W - m, y + 28)], fill=(0, 0, 0), width=2)
        y += 34
        for d, s, delta, bal in rows:
            y += int(34 * (1 + lead))
            for i, v in enumerate((d, s, "%+.2f" % delta, "%.2f" % bal)):
                _text(dr, (xs[i] + 6, y), v, f_num)
            if y + 26 < H - m:
                dr.line([(m, y + 26), (W - m, y + 26)], fill=(190, 190, 190), width=1)
            cells.append((xs[2] + 4, y - 2, 140, 24))
        y += 50
        _text(dr, (m, y), "合计发生额：￥%.2f      账户余额：￥%.2f" % (
            sum(r[2] for r in rows), rows[-1][3]), f_num)
    _text(dr, (W - m - 180, H - m), "第 1 页 / 共 1 页", f_body, 120)
    return img, cells


def _degrade(img: Image.Image, degrade: str, rng: np.random.Generator) -> Image.Image:
    if degrade == "png":
        return img
    if degrade.startswith("qf"):
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=int(degrade[2:]))
        buf.seek(0)
        return Image.open(buf).convert("RGB")
    if degrade == "resize":
        small = img.resize((int(W * 0.72), int(H * 0.72)), Image.BILINEAR)
        img = small.resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(0.6))
        arr = np.asarray(img).astype(np.int16) + rng.normal(0, 2.0, (H, W, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    raise ValueError("未知退化 %s" % degrade)


def _patch_bg(img: Image.Image, box: Tuple[int, int, int, int], rng: np.random.Generator) -> None:
    """用邻域底色 + 噪声盖掉原数字（避免"擦除痕迹"这种一眼可破的漏洞）。"""
    x, y, w, h = box
    dr = ImageDraw.Draw(img)
    dr.rectangle([x, y, x + w, y + h], fill=(255, 255, 255))
    arr = np.asarray(img).astype(np.int16)
    noise = rng.normal(0, 1.2, (h, w, 3))
    arr[y:y + h, x:x + w, :] = np.clip(arr[y:y + h, x:x + w, :] + noise, 0, 255)
    img.paste(Image.fromarray(arr.astype(np.uint8), "RGB"))


def make_local(img: Image.Image, cells: List[Tuple[int, int, int, int]], seed: int,
               style: Dict[str, Any]) -> Tuple[Image.Image, List[Tuple[int, int, int, int]]]:
    rng = _rng("local", seed)
    img = img.copy()
    box = cells[int(rng.integers(0, len(cells)))]
    _patch_bg(img, box, rng)
    dr = ImageDraw.Draw(img)
    new = "%.2f" % float(np.round(rng.uniform(100, 9900), 2))
    _text(dr, (box[0] + 2, box[1]), new, _font(FONT_NUM, 16 + int(style["font"])))
    return img, [box]


def make_row_copy(img: Image.Image, cells: List[Tuple[int, int, int, int]], seed: int,
                  style: Dict[str, Any]) -> Tuple[Image.Image, List[Tuple[int, int, int, int]]]:
    """整行复制粘贴（伪造流水/发票常见手法）：同一段数字在页内出现两次。

    这是本集里**唯一**能被稀疏复制-移动通道抓到的类别——没有它，五种算子都只能靠
    判据族，融合对比就失去意义。
    """
    rng = _rng("rowcopy", seed)
    img = img.copy()
    ys = sorted({int(c[1]) for c in cells})
    if len(ys) < 2:
        raise ValueError("rowcopy 需要至少两行：cells=%s" % (cells,))
    y1, y2 = (int(ys[int(k)]) for k in rng.choice(len(ys), size=2, replace=False))
    h = 30
    band = img.crop((40, y1 - 3, W - 40, y1 - 3 + h))
    img.paste(band, (40, y2 - 3))
    return img, [(40, y2 - 3, W - 80, h)]


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build(out_dir: str, manifest_path: str, seed: int = 20261130) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    rows: List[Dict[str, Any]] = []
    for ti, template in enumerate(TEMPLATES):
        for variant in range(4):
            for di, degrade in enumerate(DEGRADES):
                sid = seed + ti * 100 + variant * 10 + di
                split = "calib" if variant < 2 else "eval"
                style = BASE_STYLE
                img, cells = render(template, sid, style)
                clean = _degrade(img, degrade, _rng("deg", sid, degrade))
                name = "%s_v%d_%s_clean.png" % (template, variant, degrade)
                path = os.path.join(out_dir, name)
                clean.save(path, format="PNG")
                rows.append({"path": path, "label": 0, "generator": "clean", "source": "synthetic:fin_docs_v1",
                             "sha256": _sha256(path), "seed": sid, "gt_path": "", "purpose": split,
                             "split": split, "template": template, "degrade": degrade, "variant": variant,
                             "gt_boxes": ""})
                for kind in FAKE_KINDS:
                    if kind == "doc_whole":
                        fake, boxes = render(template, sid + 1, WHOLE_STYLE)
                        fake = _degrade(fake, degrade, _rng("deg", sid, degrade))
                        boxes = []
                    elif kind == "doc_local":
                        fake, boxes = make_local(clean, cells, sid, style)
                    else:
                        fake, boxes = make_row_copy(clean, cells, sid, style)
                    fname = "%s_v%d_%s_%s.png" % (template, variant, degrade, kind)
                    fpath = os.path.join(out_dir, fname)
                    fake.save(fpath, format="PNG")
                    rows.append({"path": fpath, "label": 1, "generator": kind, "source": "synthetic:fin_docs_v1",
                                 "sha256": _sha256(fpath), "seed": sid, "gt_path": "", "purpose": split,
                                 "split": split, "template": template, "degrade": degrade, "variant": variant,
                                 "gt_boxes": ";".join("%d,%d,%d,%d" % b for b in boxes)})
    os.makedirs(os.path.dirname(manifest_path) or ".", exist_ok=True)
    with open(manifest_path, "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    meta = {"set": "fin_docs_v1", "created_at": "deterministic", "seed": seed, "n": len(rows),
            "clean": sum(1 for r in rows if r["label"] == 0), "fake": sum(1 for r in rows if r["label"] == 1),
            "split": {"calib": sum(1 for r in rows if r["split"] == "calib"),
                      "eval": sum(1 for r in rows if r["split"] == "eval")},
            "note": "合成集；doc_whole 为整页版式重排的代理，不是扩散模型生成"}
    with open(os.path.splitext(manifest_path)[0] + ".json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    return meta


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=r"D:\data\fin_docs")
    ap.add_argument("--manifest", default=r"D:\data\manifests\fin_docs_240.csv")
    ap.add_argument("--seed", type=int, default=20261130)
    args = ap.parse_args(argv)
    meta = build(args.out, args.manifest, args.seed)
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
