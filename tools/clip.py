"""把剪貼簿裡的圖（在 Gemini 按「複製圖片」）存成 _raw/<書名>/<檔名>.prev.png，然後清空剪貼簿。

用法：python tools/clip.py 書名 檔名
例：  python tools/clip.py 春節 人-老爺爺-站
"""
import os
import subprocess
import sys

from PIL import ImageGrab

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(book, name):
    d = os.path.join(ROOT, "_raw", book)
    os.makedirs(d, exist_ok=True)
    im = ImageGrab.grabclipboard()
    if im is None or isinstance(im, list):
        sys.exit("剪貼簿沒有圖片（複製按鈕可能沒按到）")
    im.convert("RGB").save(os.path.join(d, name + ".prev.png"))
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.Clipboard]::Clear()"])
    print("OK", book, name, im.size)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
