"""Mates' Sounds-mode tile and Track Edit icon artwork (1.4): MOSC's display, its waves in the
four bank colours, on the slate of the hardware panels' displays. make_tile.py adds the name,
the MPE corner and the round icon. Run from the project: python3 design/tile/make_art.py"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1080, 440          # 4x the 270 x 110 tile


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def wave(kind, x):
    p = x % 1.0
    if kind == "saw":
        return 1 - 2 * p
    if kind == "sq":
        return 0.8 if p < 0.5 else -0.8
    if kind == "sine":
        return math.sin(2 * math.pi * p)
    return math.sin(2 * math.pi * p + 1.8 * math.sin(2 * math.pi * p * 3)) * 0.9   # fm


def main(out):
    img = Image.new("RGBA", (W, H), hexc("#161A20"))
    d = ImageDraw.Draw(img)
    for y in range(H):   # a soft vertical gradient
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(28 - 10 * t), int(33 - 12 * t), int(42 - 14 * t), 255))
    for k in range(1, 12):
        x = W * k / 12
        d.line([(x, 0), (x, H)], fill=hexc("#2B323D"), width=2)
    for k in range(1, 5):
        y = H * k / 5
        d.line([(0, y), (W, y)], fill=hexc("#2B323D"), width=2)
    lines = [("#57D98A", "saw", 2.2, 0.36, 0.0), ("#FF6B6B", "sq", 1.6, 0.52, 0.15),
             ("#F5B83D", "sine", 3.0, 0.64, 0.3), ("#A98BFF", "fm", 1.3, 0.46, 0.5)]
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    sharp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sharp)
    for col, kind, cycles, cy, ph in lines:
        pts = []
        for i in range(0, W + 1, 3):
            x = i / W
            y = H * cy - wave(kind, x * cycles + ph) * H * 0.17
            pts.append((i, y))
        gd.line(pts, fill=hexc(col, 200), width=16, joint="curve")
        sd.line(pts, fill=hexc(col, 235), width=7, joint="curve")
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(14)))
    img.alpha_composite(sharp)
    img.convert("RGB").save(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "art.png"))
