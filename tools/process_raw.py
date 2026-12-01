"""把 _raw/<書名>/ 的原圖做成 <書名>/圖/ 的 WebP（規格見 素材清單/總則.md）。

用法：python tools/process_raw.py 書名 [選項]
  --pair 甲+乙,丙+丁   換圖配對，用同一個裁切框（疊起來不跳動）
  --flip 名稱,名稱      處理完左右翻轉（人物朝向畫反了時用）
  --magenta 名稱,名稱   該圖是洋紅背景 #FF00FF
  --full 名稱,名稱      滿版疊圖：去背但不裁切，直接縮成 1600x1200（例：海浪前景）
  --only 名稱,名稱      只處理這幾張

_raw/<書名>/ 裡每張圖可以有兩種來源：
  名稱.jpg/.png       Gemini「下載原尺寸」的檔（有時會混進前一張圖的內容）
  名稱.prev.png       Gemini「複製圖片」用 tools/clip.py 存下的預覽圖（1024 或 896x1200 / 1200x896）
兩者都有時自動比對，差太多就改用放大的預覽圖；只有預覽圖時放大兩倍再處理。

檔名規則：底* → 1600x1200；封面 → 1000x1200 透明畫布；其餘交給 tools/cutout.py（人* 高 1200、物* 長邊 800）。
"""
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import cutout  # noqa: E402


def save(im, path, limit, qs=(86, 80, 74, 66, 58)):
    for q in qs:
        im.save(path, quality=q, method=6)
        kb = os.path.getsize(path) / 1024
        if kb <= limit:
            break
    print(f"{os.path.basename(path)} {im.size} {kb:.0f} KB（上限 {limit}）")


def resolve(src):
    origs, prevs = {}, {}
    for f in os.listdir(src):
        p = os.path.join(src, f)
        if f.endswith(".prev.png"):
            prevs[f[:-9]] = p
        elif os.path.isfile(p):
            origs[os.path.splitext(f)[0]] = p
    use = os.path.join(src, "_use")
    os.makedirs(use, exist_ok=True)
    out = {}
    for name in sorted(set(origs) | set(prevs)):
        o, pv = origs.get(name), prevs.get(name)
        if o and not pv:
            out[name] = o
            continue
        b = Image.open(pv).convert("RGB")
        if o:
            a = Image.open(o).convert("RGB")
            d = np.asarray(ImageChops.difference(a.resize((256, 256)), b.resize((256, 256)))).mean(2)
            blk = d.reshape(16, 16, 16, 16).mean((1, 3)).max()
            if blk <= 20:
                out[name] = o
                continue
            size = a.size
            print(f"原尺寸檔不一致（{blk:.0f}），改用預覽圖：{name}")
        else:
            size = (b.width * 2, b.height * 2)
        q = os.path.join(use, name + ".png")
        b.resize(size, Image.LANCZOS).save(q)
        out[name] = q
    return out


def opt(args, flag):
    return args[args.index(flag) + 1].split(",") if flag in args else []


def main(args):
    if not args:
        sys.exit(__doc__)
    book = args[0]
    flips, magentas, fulls, only = (opt(args, f) for f in ("--flip", "--magenta", "--full", "--only"))
    pairs = [p.split("+") for p in opt(args, "--pair")]
    src = os.path.join(ROOT, "_raw", book)
    out = os.path.join(ROOT, book, "圖")
    os.makedirs(out, exist_ok=True)
    files = resolve(src)
    paired = {n for p in pairs for n in p}
    for name, path in sorted(files.items()):
        if only and name not in only:
            continue
        mag = name in magentas
        if name.startswith("底"):
            im = Image.open(path).convert("RGB").resize((1600, 1200), Image.LANCZOS)
            save(im, os.path.join(out, name + ".webp"), 250)
        elif name in fulls:
            im = cutout.shrink(cutout.key(path, mag), (1600, 1200))
            save(im, os.path.join(out, name + ".webp"), 150)
        elif name == "封面":
            im = cutout.key(path, mag)
            im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 60 else 0).getbbox())
            q = min(1000 * 0.94 / im.width, 1200 * 0.94 / im.height)
            im = cutout.shrink(im, (round(im.width * q), round(im.height * q)))
            canvas = Image.new("RGBA", (1000, 1200), (0, 0, 0, 0))
            canvas.paste(im, ((1000 - im.width) // 2, (1200 - im.height) // 2))
            save(canvas, os.path.join(out, "封面.webp"), 120)
        elif name not in paired:
            cutout.main((["--magenta"] if mag else []) + [out, f"{name}={path}"])
    for p in pairs:
        if only and not set(p) & set(only):
            continue
        mag = any(n in magentas for n in p)
        cutout.main((["--magenta"] if mag else []) + [out, "+".join(p) + "=" + "+".join(files[n] for n in p)])
    for name in flips:
        if only and name not in only:
            continue
        f = os.path.join(out, name + ".webp")
        ImageOps.mirror(Image.open(f)).save(f, quality=86, method=6, exact=True)
        print("左右翻轉", name)


if __name__ == "__main__":
    main(sys.argv[1:])
