#!/usr/bin/env python3
"""Tings page-1 concept: a resonator 'hero' display driven by
Structure / Position / Brightness / Damping, plus four Q-Link knob panels.
Renders mock-ups at 1280x628 (the MPC plugin area)."""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
W, H, S = 1280, 628, 2          # S = supersampling
FONT_DIR = "/usr/share/fonts/truetype/google-fonts/ofl/firasans/"

def F(style, px):
    return ImageFont.truetype(FONT_DIR + f"FiraSans-{style}.ttf", int(px * S))

def hexc(h, a=255):
    h = h.lstrip("#"); return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)

def mix(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(len(c1)))

MODELS = [("MODAL", "#F2A33A"), ("SYMPATHETIC", "#2EC4B6"), ("STRING", "#9B7BFF"),
          ("FM VOICE", "#FF6F91"), ("CHORDS", "#A8E05F"), ("STRING + VERB", "#7FD3FF")]
BG, PANEL, LINE = hexc("#0E1013"), hexc("#16191E"), hexc("#2A2E35")
INK, INK_DIM, INK_FAINT = hexc("#ECE8E0"), hexc("#9AA0A8"), hexc("#5C626B")

# ---------------------------------------------------------------- physics-ish
def modes(structure, position, brightness, n=28):
    """Partials of a struck/plucked resonator.
    structure: 0 = ideal string (harmonic) -> 1 = stiff bar / plate (inharmonic)
    position:  excitation point 0..1 along the string -> comb-filters partials
    brightness: spectral tilt"""
    k = np.arange(1, n + 1)
    B = 0.0005 + 0.15 * structure ** 2                      # stiffness / inharmonicity
    freq = k * np.sqrt(1 + B * k ** 2)
    p = 0.03 + 0.94 * position
    amp = np.abs(np.sin(k * np.pi * p))                      # excitation-point comb
    tilt = 2.4 - 2.0 * brightness                            # dark = steep roll-off
    amp = amp / k ** tilt
    amp *= np.exp(-(freq / freq.max()) * (3.0 - 2.6 * brightness))
    return k, freq, amp

def tau(damping):            # decay time constant in 'display seconds'
    return 0.08 + 2.6 * damping ** 2

# ---------------------------------------------------------------- drawing utils
def glow_layer(size, draw_fn, radius):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    g = layer.filter(ImageFilter.GaussianBlur(radius))
    return Image.alpha_composite(g, layer)

def rrect(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle([v * S for v in box], radius=r * S, fill=fill, outline=outline, width=width * S)

def text(d, xy, s, font, fill, anchor="la", spacing=0):
    x, y = xy[0] * S, xy[1] * S
    if spacing:
        total = sum(d.textlength(c, font=font) for c in s) + spacing * S * (len(s) - 1)
        if anchor[0] == "m": x -= total / 2
        elif anchor[0] == "r": x -= total
        for c in s:
            d.text((x, y), c, font=font, fill=fill, anchor="l" + anchor[1])
            x += d.textlength(c, font=font) + spacing * S
    else:
        d.text((x, y), s, font=font, fill=fill, anchor=anchor)

# ---------------------------------------------------------------- hero: the resonator
def draw_resonator(img, box, prm, hue):
    """box in 1x coords. Draws bridges, string/bar body, vibration snapshots,
    excitation marker. Returns nothing (composites into img)."""
    x0, y0, x1, y1 = box
    st, po, br, da = prm["structure"], prm["position"], prm["brightness"], prm["damping"]
    k, f, a = modes(st, po, br)
    cy = (y0 + y1) / 2
    inset = min(46, (x1 - x0) * 0.06)
    L0, L1 = x0 + inset, x1 - inset               # string between the bridges
    xs = np.linspace(0, 1, 700)
    shapes = np.sin(np.outer(k, xs) * np.pi)  # mode shapes
    amp_px = (y1 - y0) * 0.36
    norm = np.sum(a) + 1e-9
    T = tau(da)
    snaps = 14
    rng = np.random.default_rng(3)
    phases = rng.uniform(0, 2 * np.pi, len(k))
    hue_rgb = hexc(hue)

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # faint time grid
    for i in range(1, 12):
        gx = L0 + (L1 - L0) * i / 12
        d.line([(gx * S, (y0 + 18) * S), (gx * S, (y1 - 18) * S)], fill=hexc("#1E2228"), width=S)
    d.line([(L0 * S, cy * S), (L1 * S, cy * S)], fill=hexc("#262B32"), width=S)

    # vibration snapshots: newest bright, older ones fade by the damping envelope
    for j in range(snaps, -1, -1):
        t = j * 0.11
        env = math.exp(-t / T)
        if env < 0.03: continue
        # each partial decays faster when higher & when bright damping is low
        pd = np.exp(-t * (1 + f / f.max() * (6 - 5 * br)) / T)
        disp = (a * pd * np.cos(2 * np.pi * f * (0.37 + t * 1.3) + phases)) @ shapes / norm
        disp *= amp_px * 1.6
        pts = [((L0 + (L1 - L0) * xv) * S, (cy - yv) * S) for xv, yv in zip(xs, disp)]
        alpha = int(255 * (0.18 + 0.82 * env) * (1.0 if j == 0 else 0.55))
        col = mix(hue_rgb, hexc("#FFFFFF"), 0.35 * br if j == 0 else 0)[:3] + (alpha,)
        d.line(pts, fill=col, width=int((2.2 if j == 0 else 1.2) * S), joint="curve")
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(6 * S * (0.4 + br))))
    img.alpha_composite(layer)

    d = ImageDraw.Draw(img)
    # the body: string (thin) -> bar -> plate (thick, with nodal ticks)
    th = 2 + 26 * st ** 1.6
    body = mix(hexc("#8E8778"), hexc("#D9CBB0"), st)
    bl = Image.new("RGBA", img.size, (0, 0, 0, 0)); bd = ImageDraw.Draw(bl)
    bd.rounded_rectangle([L0 * S, (cy - th / 2) * S, L1 * S, (cy + th / 2) * S],
                         radius=min(th / 2, 6) * S, fill=body[:3] + (int(40 + 60 * st),),
                         outline=body[:3] + (170,), width=S)
    if st > 0.35:                                   # nodal lines for bar/plate
        for m in range(1, 9):
            nx = L0 + (L1 - L0) * (m / 9) ** (1 + 0.35 * st)
            bd.line([(nx * S, (cy - th / 2 + 2) * S), (nx * S, (cy + th / 2 - 2) * S)],
                    fill=hexc("#ECE8E0", int(160 * st)), width=S)
    img.alpha_composite(bl)
    d = ImageDraw.Draw(img)
    text(d, (L0 + 14, y1 - 14), ("STRING" if st < .33 else "BAR" if st < .66 else "PLATE"),
         F("SemiBold", 10), INK_FAINT, "ls", spacing=2)
    # bridges
    bh = min(58, (y1 - y0) * 0.36)
    for bx in (L0, L1):
        rrect(d, (bx - 7, cy - bh, bx + 7, cy + bh), 4, fill=hexc("#2B3038"), outline=hexc("#40464F"))
        rrect(d, (bx - 3, cy - bh + 6, bx + 3, cy + bh - 6), 2, fill=hexc("#59606B"))
    # excitation marker (position)
    px = L0 + (L1 - L0) * (0.03 + 0.94 * po)
    mk = glow_layer(img.size, lambda dd: (
        dd.ellipse([(px - 7) * S, (cy - 7) * S, (px + 7) * S, (cy + 7) * S], fill=hue_rgb),
        dd.polygon([(px * S, (y0 + 34) * S), ((px - 8) * S, (y0 + 20) * S), ((px + 8) * S, (y0 + 20) * S)], fill=hue_rgb),
        dd.line([(px * S, (y0 + 36) * S), (px * S, (cy - 12) * S)], fill=hue_rgb[:3] + (110,), width=S)), 8 * S)
    img.alpha_composite(mk)
    d = ImageDraw.Draw(img)
    text(d, (px, y0 + 12), "EXCITE", F("SemiBold", 10), hue_rgb, "ms", spacing=2)

def draw_spectrum(img, box, prm, hue):
    x0, y0, x1, y1 = box
    k, f, a = modes(prm["structure"], prm["position"], prm["brightness"])
    d = ImageDraw.Draw(img)
    rrect(d, box, 10, fill=hexc("#111418"), outline=LINE)
    text(d, (x0 + 14, y0 + 16), "PARTIALS", F("SemiBold", 11), INK_DIM, "lm", spacing=2)
    text(d, (x1 - 14, y0 + 16), "DECAY", F("SemiBold", 11), INK_DIM, "rm", spacing=2)
    gx0, gx1, gy0, gy1 = x0 + 14, x1 - 14, y0 + 34, y1 - 16
    fmax = f[19] * 1.02
    am = a / a.max()
    hue_rgb = hexc(hue)
    bars = Image.new("RGBA", img.size, (0, 0, 0, 0)); bd = ImageDraw.Draw(bars)
    for fi, ai, ki in zip(f, am, k):
        if fi > fmax: continue
        bx = gx0 + (gx1 - gx0) * (fi / fmax)
        h = (gy1 - gy0) * (0.04 + 0.96 * ai ** 0.6)
        harmonic = abs(fi - round(fi)) < 0.08
        col = hue_rgb if harmonic else mix(hue_rgb, hexc("#FFFFFF"), 0.5)
        bd.line([(bx * S, gy1 * S), (bx * S, (gy1 - h) * S)], fill=col[:3] + (230,), width=3 * S)
    img.alpha_composite(bars.filter(ImageFilter.GaussianBlur(4 * S)))
    img.alpha_composite(bars)
    # decay envelope overlay
    T = tau(prm["damping"])
    pts = []
    for i in range(120):
        t = i / 119 * 3.0
        pts.append(((gx0 + (gx1 - gx0) * i / 119) * S, (gy0 + (gy1 - gy0) * (1 - math.exp(-t / T))) * S))
    d = ImageDraw.Draw(img)
    d.line(pts, fill=hexc("#ECE8E0", 170), width=int(1.5 * S))
    d.line([(gx0 * S, gy1 * S), (gx1 * S, gy1 * S)], fill=LINE, width=S)

# ---------------------------------------------------------------- knobs & icons
def draw_knob(img, cx, cy, r, v, hue, bipolar=False):
    d = ImageDraw.Draw(img)
    a0, a1 = 135, 405
    # shadow
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([(cx - r) * S, (cy - r + 6) * S, (cx + r) * S, (cy + r + 6) * S], fill=(0, 0, 0, 180))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8 * S)))
    d = ImageDraw.Draw(img)
    R = r + 12
    bb = [(cx - R) * S, (cy - R) * S, (cx + R) * S, (cy + R) * S]
    d.arc(bb, a0, a1, fill=hexc("#262A31"), width=5 * S)
    start = a0 if not bipolar else 270
    end = a0 + (a1 - a0) * v
    arc = glow_layer(img.size, lambda dd: dd.arc(bb, min(start, end), max(start, end), fill=hexc(hue), width=5 * S), 5 * S)
    img.alpha_composite(arc)
    d = ImageDraw.Draw(img)
    # body with radial-ish shading
    for i in range(r, 0, -1):
        t = i / r
        c = mix(hexc("#3A3F47"), hexc("#1A1D22"), t ** 0.7)
        off = (1 - t) * r * 0.25
        d.ellipse([(cx - i - off * 0.3) * S, (cy - i - off) * S, (cx + i - off * 0.3) * S, (cy + i - off) * S], fill=c)
    d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], outline=hexc("#4A505A"), width=S)
    ang = math.radians(a0 + (a1 - a0) * v)
    px, py = cx + math.cos(ang) * r * 0.78, cy + math.sin(ang) * r * 0.78
    d.line([((cx + math.cos(ang) * r * 0.3) * S, (cy + math.sin(ang) * r * 0.3) * S), (px * S, py * S)],
           fill=INK, width=int(3.2 * S))

def icon(img, kind, box, hue):
    x0, y0, x1, y1 = box; d = ImageDraw.Draw(img); c = hexc(hue)
    cy = (y0 + y1) / 2; w = x1 - x0
    if kind == "structure":      # string -> bar -> plate
        d.line([(x0 * S, cy * S), ((x0 + w * .26) * S, cy * S)], fill=c, width=S)
        rrect(d, (x0 + w * .36, cy - 2, x0 + w * .62, cy + 2), 2, fill=c)
        rrect(d, (x0 + w * .72, cy - 7, x1, cy + 7), 2, outline=c, width=1)
    elif kind == "position":
        d.line([(x0 * S, cy * S), (x1 * S, cy * S)], fill=INK_FAINT, width=S)
        for b in (x0, x1): d.line([(b * S, (cy - 6) * S), (b * S, (cy + 6) * S)], fill=INK_FAINT, width=2 * S)
        px = x0 + w * .3; d.ellipse([(px - 3.5) * S, (cy - 3.5) * S, (px + 3.5) * S, (cy + 3.5) * S], fill=c)
    elif kind == "brightness":
        for i in range(7):
            bx = x0 + w * (i + .5) / 7; h = 14 * (1 - i / 8) ** 1.2
            d.line([(bx * S, (cy + 7) * S), (bx * S, (cy + 7 - h) * S)], fill=c, width=2 * S)
    elif kind == "damping":
        pts = [((x0 + w * i / 30) * S, (cy - 7 + 14 * (1 - math.exp(-i / 9))) * S) for i in range(31)]
        d.line(pts, fill=c, width=int(1.5 * S))

# ---------------------------------------------------------------- page
def fmt(prm):
    st = prm["structure"]
    body = "STRING" if st < .33 else "BAR" if st < .66 else "PLATE"
    dec = 0.1 * (100 ** prm["damping"])   # Rings: <100 ms .. ~10 s
    return {
        "structure": f"{st*100:.0f}%  ·  {body}",
        "position": f"{prm['position']*100:.0f}%  ·  {'BRIDGE' if prm['position']<.2 or prm['position']>.8 else 'MIDDLE' if .4<prm['position']<.6 else 'BODY'}",
        "brightness": f"{prm['brightness']*100:.0f}%",
        "damping": f"{dec:.1f} s" if dec >= 1 else f"{dec*1000:.0f} ms",
    }

def page(prm, model=0, patch="PLUCK", poly=1, name="page"):
    hue = MODELS[model][1]
    img = Image.new("RGBA", (W * S, H * S), BG)
    d = ImageDraw.Draw(img)
    # subtle top vignette in model hue
    vg = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(vg).ellipse([-200 * S, -420 * S, (W + 200) * S, 260 * S], fill=hexc(hue, 26))
    img.alpha_composite(vg.filter(ImageFilter.GaussianBlur(80 * S)))
    d = ImageDraw.Draw(img)

    # header ---------------------------------------------------------------
    text(d, (28, 32), "TINGS", F("Bold", 26), INK, "lm", spacing=6)
    text(d, (152, 34), "LEIGHTY", F("Light", 14), INK_DIM, "lm", spacing=1.5)
    rrect(d, (470, 12, 810, 52), 20, fill=PANEL, outline=LINE)
    text(d, (492, 32), "‹", F("Regular", 24), INK_DIM, "mm")
    text(d, (788, 32), "›", F("Regular", 24), INK_DIM, "mm")
    text(d, (640, 32), patch, F("SemiBold", 18), INK, "mm", spacing=3)
    text(d, (530, 32), "PD", F("Bold", 11), hexc(hue), "mm")
    # poly segmented
    text(d, (936, 32), "POLY", F("SemiBold", 11), INK_DIM, "rm", spacing=2)
    for i, v in enumerate(("1", "2", "4")):
        bx = 948 + i * 44
        on = (v == str(poly))
        rrect(d, (bx, 14, bx + 40, 50), 8, fill=hexc(hue) if on else PANEL, outline=None if on else LINE)
        text(d, (bx + 20, 32), v, F("SemiBold", 17), BG if on else INK_DIM, "mm")
    rrect(d, (1096, 14, 1252, 50), 8, fill=PANEL, outline=LINE)
    text(d, (1110, 32), "FREQ", F("SemiBold", 11), INK_DIM, "lm", spacing=2)
    text(d, (1238, 32), "C3  +0 st", F("SemiBold", 16), INK, "rm")

    # hero display -----------------------------------------------------------
    hb = (24, 64, 1256, 352)
    rrect(d, hb, 16, fill=hexc("#0B0D10"), outline=LINE)
    draw_resonator(img, (32, 70, 920, 346), prm, hue)
    draw_spectrum(img, (934, 80, 1240, 336), prm, hue)
    d = ImageDraw.Draw(img)

    # model chips --------------------------------------------------------------
    cw = (1232 - 5 * 8) / 6
    for i, (mname, mh) in enumerate(MODELS):
        bx = 24 + i * (cw + 8)
        on = i == model
        rrect(d, (bx, 362, bx + cw, 400), 10, fill=hexc(mh, 255) if on else PANEL,
              outline=None if on else LINE)
        if not on:
            d.ellipse([(bx + 14) * S, 377 * S, (bx + 22) * S, 385 * S], fill=hexc(mh))
        text(d, (bx + cw / 2 + (0 if on else 6), 381), mname, F("SemiBold", 13), BG if on else INK_DIM, "mm", spacing=1.5)

    # Q-Link bank: four panels ------------------------------------------------
    labels = [("STRUCTURE", "structure"), ("POSITION", "position"), ("BRIGHTNESS", "brightness"), ("DAMPING", "damping")]
    vals = fmt(prm)
    pw = (1232 - 3 * 10) / 4
    for i, (lab, key) in enumerate(labels):
        bx = 24 + i * (pw + 10)
        rrect(d, (bx, 410, bx + pw, 616), 14, fill=PANEL, outline=LINE)
        rrect(d, (bx + 16, 410, bx + 52, 413), 1, fill=hexc(hue))
        text(d, (bx + 18, 432), f"Q{i+1}", F("Bold", 11), hexc(hue), "lm")
        text(d, (bx + 44, 432), lab, F("SemiBold", 13), INK, "lm", spacing=2)
        icon(img, key, (bx + pw - 64, 424, bx + pw - 16, 440), hue)
        d = ImageDraw.Draw(img)
        draw_knob(img, bx + pw / 2, 515, 46, prm[key], hue)
        d = ImageDraw.Draw(img)
        text(d, (bx + pw / 2, 596), vals[key], F("Medium", 15), INK_DIM, "mm", spacing=0.5)
    # MPC Q-Link bank frame (what the hardware highlights for bank 1)
    out = img.resize((W, H), Image.LANCZOS).convert("RGB")
    fn = os.path.join(OUT, name + ".png"); out.save(fn); return fn

# ---------------------------------------------------------------- sweep sheet
def sweep_sheet(name="sweeps"):
    base = dict(structure=0.25, position=0.35, brightness=0.55, damping=0.6)
    rows = ["structure", "position", "brightness", "damping"]
    vals = [0.0, 0.25, 0.5, 0.75, 1.0]
    cw, ch, lw = 300, 120, 150
    sheet = Image.new("RGBA", ((lw + cw * 5 + 6 * 8) * S, (40 + len(rows) * (ch + 10)) * S), BG)
    d = ImageDraw.Draw(sheet)
    for j, v in enumerate(vals):
        text(d, (lw + 8 + j * (cw + 8) + cw / 2, 22), f"{int(v*100)}%", F("SemiBold", 14), INK_DIM, "mm")
    for i, key in enumerate(rows):
        y = 40 + i * (ch + 10)
        text(d, (16, y + ch / 2), key.upper(), F("SemiBold", 15), INK, "lm", spacing=2)
        for j, v in enumerate(vals):
            prm = dict(base); prm[key] = v
            x = lw + 8 + j * (cw + 8)
            rrect(d, (x, y, x + cw, y + ch), 10, fill=hexc("#0B0D10"), outline=LINE)
            draw_resonator(sheet, (x + 2, y + 4, x + cw - 2, y + ch - 4), prm, MODELS[0][1])
            d = ImageDraw.Draw(sheet)
    out = sheet.resize((sheet.width // S, sheet.height // S), Image.LANCZOS).convert("RGB")
    fn = os.path.join(OUT, name + ".png"); out.save(fn); return fn

if __name__ == "__main__":
    print(page(dict(structure=0.18, position=0.5, brightness=0.55, damping=0.72), model=0, patch="PLUCK", name="concept_A_modal_pluck"))
    print(page(dict(structure=0.82, position=0.12, brightness=0.88, damping=0.38), model=2, patch="GLASS BAR", poly=4, name="concept_B_bright_bar"))
    print(sweep_sheet())
