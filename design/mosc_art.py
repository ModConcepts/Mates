"""Pictures for Raids' mOSC1 pages: the model display (Braids' four-character name, as an
homage, with the model's full name and family), its waveform, the Timbre x Color dot and the
AD envelope. Frames are drawn at skin_art's scale and returned unfinished: A.strip() finishes them. No Mutable
Instruments artwork is used; the waveforms are Raids' own Braids engine
(data/mosc_waves.npy: 47 models x 4 timbre x 3 color x 1536 samples of A2 at 44.1 kHz,
rendered from src/raids_core.h)."""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import gen_params
import skin_art as A

S = A.S
HERE = os.path.dirname(os.path.abspath(__file__))
FAMILY_HUES = ["#F2A33A", "#F2C14E", "#4ADE9B", "#5AB0FF", "#FF7A59", "#C9A6FF", "#8FE3C8"]
FAMILIES = [(name, a, b, FAMILY_HUES[i]) for i, (name, a, b) in enumerate(gen_params.FAMILIES)]
# What Braids shows on its display for each model, in the module's order.
CODES = ["CSAW", "/\\-_", "//-_", "FOLD", "uuuu", "SUB-", "SUB/", "SYN-", "SYN/", "//x3", "-_x3", "/\\x3",
         "SIx3", "RIx3", "////", "//uu", "TOY*", "ZLPF", "ZPKF", "ZBPF", "ZHPF", "VOSM", "VOWL", "VFOF",
         "HARM", "FM  ", "FBFM", "WTFM", "PLUK", "BOWD", "BLOW", "FLUT", "BELL", "DRUM", "KICK", "CYMB",
         "SNAR", "WTBL", "WMAP", "WLIN", "WTx4", "NOIS", "TWNQ", "CLKN", "CLOU", "PRTC", "QPSK"]
assert len(CODES) == len(gen_params.MODELS) == 47
_WAVES = None


def waves():
    global _WAVES
    if _WAVES is None:
        _WAVES = np.load(os.path.join(HERE, "data", "mosc_waves.npy")).astype(np.float32)
    return _WAVES


def family_of(m):
    for i, (_, a, b, _) in enumerate(FAMILIES):
        if a <= m < b:
            return i
    return 0


def hue_of(m):
    return FAMILIES[family_of(m)][3]


def model_display_frame(m, w, h):
    """The left of mOSC1's hero: the four-character display, the model's name, its family
    and its place in the list."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    hue = hue_of(m)
    x0, y0, x1, y1 = 4, 4, w - 8, 58
    A.rrect(d, (x0, y0, x1, y1), 8, fill=A.hexc("#07090B"), outline=A.hexc("#2A3038"))
    cw = (x1 - x0 - 20) / 4
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for i, ch in enumerate(CODES[m].ljust(4)[:4]):
        cx = x0 + 10 + cw * (i + 0.5)
        A.rrect(d, (cx - cw / 2 + 3, y0 + 8, cx + cw / 2 - 3, y1 - 8), 3, fill=A.hexc("#0D1013"))
        A.text(ld, (cx, (y0 + y1) / 2 + 1), ch, A.F("Bold", 34), A.hexc(hue), "mm")
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6 * S)))
    img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    A.text(d, (6, 80), gen_params.MODELS[m].upper(), A.F("SemiBold", 15), A.INK, "lm", spacing=2)
    A.text(d, (6, 102), FAMILIES[family_of(m)][0], A.F("SemiBold", 10), A.hexc(hue), "lm", spacing=2)
    A.text(d, (6, 138), "MODEL %d / 47" % (m + 1), A.F("SemiBold", 10), A.INK_FAINT, "lm", spacing=1.5)
    return img   # at drawing scale: A.strip() finishes each frame


def wave_frame(m, ti, ci, w, h):
    """About two cycles of the model at this timbre and color, as a glowing trace."""
    img = A.canvas(w, h)
    hue = hue_of(m)
    wv = waves()[m, ti, ci]
    n = 900
    seg = wv[200:200 + n]
    peak = max(0.05, float(np.abs(seg).max()))
    cy = h / 2
    pts = [((2 + (w - 4) * i / (n - 1)) * S, (cy - seg[i] / peak * h * 0.42) * S) for i in range(n)]
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).line(pts, fill=A.hexc(hue), width=3 * S, joint="curve")
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6 * S)))
    lay2 = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay2).line(pts, fill=A.hexc("#FFF4E0"), width=2 * S, joint="curve")
    img.alpha_composite(lay2)
    return img   # at drawing scale: A.strip() finishes each frame


def xy_frame(tb, cb, n, w, h):
    """The Timbre x Color dot, on a transparent frame the size of the map's grid."""
    img = A.canvas(w, h)
    px, py = 6 + (w - 12) * tb / (n - 1), h - 6 - (h - 12) * cb / (n - 1)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse([(px - 9) * S, (py - 9) * S, (px + 9) * S, (py + 9) * S], fill=A.hexc("#F2C14E", 170))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(5 * S)))
    d = ImageDraw.Draw(img)
    d.line([(px * S, 0), (px * S, h * S)], fill=A.hexc("#F2C14E", 50), width=S)
    d.line([(0, py * S), (w * S, py * S)], fill=A.hexc("#F2C14E", 50), width=S)
    d.ellipse([(px - 5) * S, (py - 5) * S, (px + 5) * S, (py + 5) * S], fill=A.hexc("#FFF4E0"))
    return img   # at drawing scale: A.strip() finishes each frame


def env_frame(ab, db, n, w, h, hue="#F2C14E"):
    """The AD envelope for attack bin ab and decay bin db (Braids' 0-15, in n bins)."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    atk, dec = ab / (n - 1), db / (n - 1)
    ta, td = 0.02 + atk * 0.4, 0.12 + dec * 0.86
    span = 1.0                                  # the frame shows a fixed time span
    pts = []
    for i in range(160):
        t = i / 159 * span
        if t < ta:
            v = (t / ta) ** 0.6
        else:
            v = math.exp(-5 * (t - ta) / td)
        pts.append(((2 + (w - 4) * t / span) * S, (h - 3 - (h - 8) * v) * S))
    poly = pts + [((w - 2) * S, (h - 3) * S), (2 * S, (h - 3) * S)]
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).polygon(poly, fill=A.hexc(hue, 40))
    img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    d.line(pts, fill=A.hexc(hue), width=2 * S, joint="curve")
    d.line([(2 * S, (h - 3) * S), ((w - 2) * S, (h - 3) * S)], fill=A.LINE, width=S)
    return img   # at drawing scale: A.strip() finishes each frame


def amount_bar_frame(v, w, h, hue="#F2C14E"):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0, 0, w, h), h / 2, fill=A.hexc("#1E2228"))
    if v > 0:
        A.rrect(d, (0, 0, max(h, w * v), h), h / 2, fill=A.hexc(hue))
    return img   # at drawing scale: A.strip() finishes each frame


def xy_grid(d, gx0, gy0, gx1, gy1):
    for i in range(5):
        X = gx0 + (gx1 - gx0) * i / 4
        Y = gy0 + (gy1 - gy0) * i / 4
        d.line([(X * S, gy0 * S), (X * S, gy1 * S)], fill=A.hexc("#1E2228"), width=S)
        d.line([(gx0 * S, Y * S), (gx1 * S, Y * S)], fill=A.hexc("#1E2228"), width=S)
    A.rrect(d, (gx0, gy0, gx1, gy1), 4, outline=A.hexc("#2A3038"))
