#!/usr/bin/env python3
"""アイコンの画像を作ります（favicon.ico と apple-touch-icon.png）。

  python tools/make_icons.py

マーク（輪と点）の形や色を変えたときだけ、作り直してください。
必要なもの: Pillow（pip install pillow）
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
PAPER = (251, 251, 242, 255)
INK = (19, 36, 46, 255)
MAGENTA = (194, 16, 111, 255)


def mark(size: int, background, scale: float) -> Image.Image:
    """輪と点のマークを描く。4 倍の大きさで描いてから縮めて、ふちを滑らかにする。"""
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), background)
    d = ImageDraw.Draw(img)
    c = s / 2
    ring_r = s * 0.397 * scale
    ring_w = max(1, round(s * 0.081 * scale))
    dot_r = s * 0.169 * scale
    d.ellipse([c - ring_r, c - ring_r, c + ring_r, c + ring_r], outline=INK, width=ring_w)
    d.ellipse([c - dot_r, c - dot_r, c + dot_r, c + dot_r], fill=MAGENTA)
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    img_dir = ROOT / "src" / "assets" / "img"
    static_dir = ROOT / "src" / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    # iPhone などのホーム画面用。角は端末が丸めるので、四角のまま紙の色で塗る。
    mark(180, PAPER, 0.74).save(img_dir / "apple-touch-icon.png")
    # 古いブラウザ用の favicon.ico（透明の地）
    mark(48, (0, 0, 0, 0), 1.0).save(static_dir / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    print("apple-touch-icon.png と favicon.ico を作りました。")


if __name__ == "__main__":
    main()
