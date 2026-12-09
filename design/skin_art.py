"""Tings skin artwork: palette, fonts and the drawing used by build_skin.py.

Everything is drawn at 2x and reduced, so lines and text are smooth. The look follows
the agreed mock-ups in design/concepts/ (res_page.png, fg_page.png, route_page.png).
Fira Sans is bundled in design/fonts (SIL Open Font Licence, see fonts/OFL.txt).
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
S = 2  # supersampling

# ---------------------------------------------------------------- palette
MODELS = [("MODAL", "#F2A33A"), ("SYMPATHETIC", "#2EC4B6"), ("STRING", "#9B7BFF"),
          ("FM VOICE", "#FF6F91"), ("CHORDS", "#A8E05F"), ("STRING + VERB", "#7FD3FF")]
FG_HUES = ["#FF7A59", "#F5C542", "#4ADE9B", "#5AB0FF"]
CREAM = "#ECE8E0"
BG_HEX, PANEL_HEX, LINE_HEX, DISPLAY_HEX = "#0E1013", "#16191E", "#2A2E35", "#0B0D10"
INK_DIM_HEX, INK_FAINT_HEX = "#9AA0A8", "#5C626B"


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def argb(h, a=255):
    """'AARRGGBB' for TUI.json."""
    r, g, b, _ = hexc(h)
    return "%02x%02x%02x%02x" % (a, r, g, b)


def mix(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(len(c1)))


BG, PANEL, LINE, DISPLAY = hexc(BG_HEX), hexc(PANEL_HEX), hexc(LINE_HEX), hexc(DISPLAY_HEX)
INK, INK_DIM, INK_FAINT = hexc(CREAM), hexc(INK_DIM_HEX), hexc(INK_FAINT_HEX)

_fonts = {}


def F(style, px):
    key = (style, px)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(os.path.join(HERE, "fonts", "FiraSans-%s.ttf" % style), int(round(px * S)))
    return _fonts[key]


# ---------------------------------------------------------------- canvas helpers
def canvas(w, h, fill=(0, 0, 0, 0)):
    return Image.new("RGBA", (int(round(w * S)), int(round(h * S))), fill)


def finish(img):
    """Reduce a 2x canvas to its real size."""
    return img.resize((img.width // S, img.height // S), Image.LANCZOS)


def rrect(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle([v * S for v in box], radius=r * S, fill=fill, outline=outline, width=int(width * S))


def text(d, xy, s, font, fill, anchor="la", spacing=0.0):
    x, y = xy[0] * S, xy[1] * S
    if spacing:
        total = sum(d.textlength(c, font=font) for c in s) + spacing * S * (len(s) - 1)
        if anchor[0] == "m":
            x -= total / 2
        elif anchor[0] == "r":
            x -= total
        for c in s:
            d.text((x, y), c, font=font, fill=fill, anchor="l" + anchor[1])
            x += d.textlength(c, font=font) + spacing * S
    else:
        d.text((x, y), s, font=font, fill=fill, anchor=anchor)


def glow(img, draw_fn, radius):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(radius * S)))
    img.alpha_composite(layer)


def vignette(img, hue, w, h):
    vg = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(vg).ellipse([-200 * S, -420 * S, (w + 200) * S, 260 * S], fill=hexc(hue, 26))
    img.alpha_composite(vg.filter(ImageFilter.GaussianBlur(80 * S)))


def strip(frames_fn, n, w, h):
    """Stack n frames of w x h (drawn at 2x by frames_fn(i) -> 2x canvas) vertically."""
    out = Image.new("RGBA", (w, h * n), (0, 0, 0, 0))
    for i in range(n):
        out.paste(finish(frames_fn(i)), (0, h * i))
    return out


# ---------------------------------------------------------------- knobs
def knob_body(img, cx, cy, r):
    """The static knob (shadow, body, rim, track ring), drawn into a page background."""
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([(cx - r) * S, (cy - r + 6) * S, (cx + r) * S, (cy + r + 6) * S], fill=(0, 0, 0, 180))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(max(3, r * 0.17) * S)))
    d = ImageDraw.Draw(img)
    R = ring_radius(r)
    tw = ring_width(r)
    d.arc([(cx - R) * S, (cy - R) * S, (cx + R) * S, (cy + R) * S], 135, 405, fill=hexc("#262A31"), width=int(tw * S))
    steps = max(8, int(r))
    for i in range(steps, 0, -1):
        rr = r * i / steps
        t = i / steps
        c = mix(hexc("#3A3F47"), hexc("#1A1D22"), t ** 0.7)
        off = (1 - t) * r * 0.25
        d.ellipse([(cx - rr - off * 0.3) * S, (cy - rr - off) * S, (cx + rr - off * 0.3) * S, (cy + rr - off) * S], fill=c)
    d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], outline=hexc("#4A505A"), width=S)


def mi_knob_body(img, cx, cy, r):
    """RES page knobs: a nod to the knobs on Emilie Gillet's Mutable Instruments modules,
    whose Rings and Beads code Tings runs. A dark flat cap with a soft bevel, a finely
    ridged skirt, and (in the film strip) a white line that runs nearly edge to edge.
    Drawn from scratch; no Mutable Instruments artwork is used."""
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([(cx - r) * S, (cy - r + 6) * S, (cx + r) * S, (cy + r + 6) * S], fill=(0, 0, 0, 190))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(max(3, r * 0.17) * S)))
    d = ImageDraw.Draw(img)
    R = ring_radius(r)
    d.arc([(cx - R) * S, (cy - R) * S, (cx + R) * S, (cy + R) * S], 135, 405, fill=hexc("#262A31"),
          width=int(ring_width(r) * S))
    # ridged skirt
    d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=hexc("#1B1D21"))
    ridges = max(36, int(r * 1.6))
    for i in range(ridges):
        a = 2 * math.pi * i / ridges
        light = 0.5 + 0.5 * math.cos(a + math.pi * 0.75)  # lit from the top left
        c = mix(hexc("#202328"), hexc("#3A3E45"), light * (0.6 if i % 2 else 1.0))
        d.line([((cx + math.cos(a) * r * 0.82) * S, (cy + math.sin(a) * r * 0.82) * S),
                ((cx + math.cos(a) * r * 0.99) * S, (cy + math.sin(a) * r * 0.99) * S)],
               fill=c, width=max(1, int(r * 0.045 * S)))
    # flat cap with a soft bevel and a faint top-left sheen
    rc = r * 0.80
    d.ellipse([(cx - rc - 1) * S, (cy - rc - 1) * S, (cx + rc + 1) * S, (cy + rc + 1) * S], fill=hexc("#121417"))
    steps = max(10, int(rc))
    for i in range(steps, 0, -1):
        t = i / steps
        rr = rc * t
        c = mix(hexc("#33373D"), hexc("#26292E"), t ** 2.2)
        off = (1 - t) * rc * 0.18
        d.ellipse([(cx - rr - off) * S, (cy - rr - off) * S, (cx + rr - off) * S, (cy + rr - off) * S], fill=c)
    d.ellipse([(cx - rc) * S, (cy - rc) * S, (cx + rc) * S, (cy + rc) * S], outline=hexc("#40454C"), width=S)


def ring_radius(r):
    return r + max(6, r * 0.26)


def ring_width(r):
    return max(3, r * 0.11)


def knob_size(r):
    """Square size of a knob's film-strip frame (ring plus glow margin)."""
    return int(math.ceil(2 * (ring_radius(r) + ring_width(r) + 4)))


def knob_arc_frame(r, v, hue, bipolar, line=False):
    """One frame of a knob's moving parts: value arc (with glow) and pointer."""
    size = knob_size(r)
    img = canvas(size, size)
    c = size / 2
    R = ring_radius(r)
    tw = ring_width(r)
    a0, a1 = 135, 405
    start = 270 if bipolar else a0
    end = a0 + (a1 - a0) * v
    bb = [(c - R) * S, (c - R) * S, (c + R) * S, (c + R) * S]
    if abs(end - start) > 2.5:
        glow(img, lambda d: d.arc(bb, min(start, end), max(start, end), fill=hexc(hue), width=int(tw * S)), tw * 0.9)
    d = ImageDraw.Draw(img)
    ang = math.radians(a0 + (a1 - a0) * v)
    if line:  # the long white indicator line of the RES knobs
        w = max(2.0, r * 0.085)
        p0 = (c + math.cos(ang) * r * 0.06, c + math.sin(ang) * r * 0.06)
        p1 = (c + math.cos(ang) * r * 0.95, c + math.sin(ang) * r * 0.95)
        d.line([(p0[0] * S, p0[1] * S), (p1[0] * S, p1[1] * S)], fill=hexc("#F3F1EB"), width=int(w * S))
        for px, py in (p0, p1):
            d.ellipse([(px - w / 2) * S, (py - w / 2) * S, (px + w / 2) * S, (py + w / 2) * S], fill=hexc("#F3F1EB"))
        return img
    d.line([((c + math.cos(ang) * r * 0.3) * S, (c + math.sin(ang) * r * 0.3) * S),
            ((c + math.cos(ang) * r * 0.78) * S, (c + math.sin(ang) * r * 0.78) * S)],
           fill=INK, width=int(max(2, r * 0.07) * S))
    return img


def knob_strip(r, hue, bipolar, frames, line=False):
    size = knob_size(r)
    return strip(lambda i: knob_arc_frame(r, i / (frames - 1), hue, bipolar, line), frames, size, size)


# ---------------------------------------------------------------- chips and toggles
def chip(w, h, label, on, on_fill, size=13, dot=None, radius=10, off_fill=PANEL_HEX, on_text=BG_HEX):
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    if on:
        rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), radius, fill=hexc(on_fill))
        text(d, (w / 2, h / 2), label, F("SemiBold", size), hexc(on_text), "mm", spacing=1.2)
    else:
        rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), radius, fill=hexc(off_fill), outline=LINE, width=1)
        dx = 0
        if dot:
            d.ellipse([10 * S, (h / 2 - 4) * S, 18 * S, (h / 2 + 4) * S], fill=hexc(dot))
            dx = 6
        text(d, (w / 2 + dx, h / 2), label, F("SemiBold", size), INK_DIM, "mm", spacing=1.2)
    return finish(img)


# ---------------------------------------------------------------- resonator (RES hero)
def modes(structure, position, brightness, n=28):
    """Partials of a struck/plucked resonator (display model, after Rings' modal idea):
    structure bends the partials from harmonic (string) to inharmonic (bar, plate),
    position comb-filters them, brightness tilts the spectrum."""
    k = np.arange(1, n + 1)
    B = 0.0005 + 0.15 * structure ** 2
    freq = k * np.sqrt(1 + B * k ** 2)
    p = 0.03 + 0.94 * position
    amp = np.abs(np.sin(k * np.pi * p))
    amp = amp / k ** (2.4 - 2.0 * brightness)
    amp *= np.exp(-(freq / freq.max()) * (3.0 - 2.6 * brightness))
    return k, freq, amp


def tau(damping):
    return 0.08 + 2.6 * damping ** 2


def vibration_frame(w, h, cy, L0, L1, structure, position, brightness, damping, tint="#F4EBDD"):
    """String snapshots: newest bright, older ones fading with the damping."""
    img = canvas(w, h)
    k, f, a = modes(structure, position, brightness)
    xs = np.linspace(0, 1, 600)
    shapes = np.sin(np.outer(k, xs) * np.pi)
    amp_px = h * 0.40
    norm = np.sum(a) + 1e-9
    T = tau(damping)
    phases = np.random.default_rng(3).uniform(0, 2 * np.pi, len(k))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    base = hexc(tint)
    for j in range(14, -1, -1):
        t = j * 0.11
        env = math.exp(-t / T)
        if env < 0.03:
            continue
        pd = np.exp(-t * (1 + f / f.max() * (6 - 5 * brightness)) / T)
        disp = (a * pd * np.cos(2 * np.pi * f * (0.37 + t * 1.3) + phases)) @ shapes / norm
        disp *= amp_px * 1.6
        disp = np.clip(disp, -h / 2 + 3, h / 2 - 3)
        pts = [((L0 + (L1 - L0) * xv) * S, (cy - yv) * S) for xv, yv in zip(xs, disp)]
        alpha = int(255 * (0.18 + 0.82 * env) * (1.0 if j == 0 else 0.5))
        col = mix(base, hexc("#FFFFFF"), 0.3 * brightness if j == 0 else 0)[:3] + (alpha,)
        d.line(pts, fill=col, width=int((2.2 if j == 0 else 1.2) * S), joint="curve")
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(5 * S * (0.4 + brightness))))
    img.alpha_composite(layer)
    return img


def body_frame(w, h, cy, L0, L1, structure):
    """String -> bar -> plate: the resonating body, with nodal lines once it is stiff."""
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    th = 2 + 26 * structure ** 1.6
    body = mix(hexc("#8E8778"), hexc("#D9CBB0"), structure)
    d.rounded_rectangle([L0 * S, (cy - th / 2) * S, L1 * S, (cy + th / 2) * S], radius=min(th / 2, 6) * S,
                        fill=body[:3] + (int(40 + 60 * structure),), outline=body[:3] + (170,), width=S)
    if structure > 0.35:
        for m in range(1, 9):
            nx = L0 + (L1 - L0) * (m / 9) ** (1 + 0.35 * structure)
            d.line([(nx * S, (cy - th / 2 + 2) * S), (nx * S, (cy + th / 2 - 2) * S)],
                   fill=hexc(CREAM, int(160 * structure)), width=S)
    name = "STRING" if structure < .33 else "BAR" if structure < .66 else "PLATE"
    text(d, (L0 + 14, h - 8), name, F("SemiBold", 10), INK_FAINT, "ls", spacing=2)
    return img


def marker_frame(w, h, cy, L0, L1, position, hue):
    """The excitation point: label, pointer and the struck spot on the string."""
    img = canvas(w, h)
    px = L0 + (L1 - L0) * (0.03 + 0.94 * position)
    c = hexc(hue)
    glow(img, lambda d: (
        d.ellipse([(px - 7) * S, (cy - 7) * S, (px + 7) * S, (cy + 7) * S], fill=c),
        d.polygon([(px * S, 34 * S), ((px - 8) * S, 20 * S), ((px + 8) * S, 20 * S)], fill=c),
        d.line([(px * S, 36 * S), (px * S, (cy - 12) * S)], fill=c[:3] + (110,), width=S)), 8)
    text(ImageDraw.Draw(img), (min(max(px, L0 + 20), L1 - 20), 12), "EXCITE", F("SemiBold", 10), c, "ms", spacing=2)
    return img


def spectrum_frame(w, h, structure, position, brightness, hue):
    img = canvas(w, h)
    k, f, a = modes(structure, position, brightness)
    fmax = f[19] * 1.02
    am = a / a.max()
    c = hexc(hue)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for fi, ai in zip(f, am):
        if fi > fmax:
            continue
        bx = 4 + (w - 8) * (fi / fmax)
        bh = (h - 6) * (0.04 + 0.96 * ai ** 0.6)
        harmonic = abs(fi - round(fi)) < 0.08
        col = c if harmonic else mix(c, hexc("#FFFFFF"), 0.5)
        d.line([(bx * S, (h - 2) * S), (bx * S, (h - 2 - bh) * S)], fill=col[:3] + (230,), width=3 * S)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(4 * S)))
    img.alpha_composite(layer)
    return img


def decay_frame(w, h, damping):
    img = canvas(w, h)
    T = tau(damping)
    pts = [((4 + (w - 8) * i / 119) * S, (4 + (h - 8) * (1 - math.exp(-(i / 119 * 3.0) / T))) * S) for i in range(120)]
    ImageDraw.Draw(img).line(pts, fill=hexc(CREAM, 170), width=int(1.5 * S))
    return img


# ---------------------------------------------------------------- function generators
def ad_shape(slope):
    s = max(-1.0, min(1.0, slope))
    return s * 4.5 if s >= 0 else s * 3.2


def fg_curve(tau_, k, rising):
    """The engine's AD curve (tings_core.h ad_go) at normalised time tau_ (0..1)."""
    if abs(k) < 1e-4:
        return tau_ if rising else 1 - tau_
    e = math.exp(-k)
    if rising:
        return -math.log(1 - (1 - e) * tau_) / k
    return -math.log(e + (1 - e) * tau_) / k


def fg_shape_frame(w, h, rise_frac, slope, hue, pad=6, fill=1.0, top=8, bottom=6):
    """One rise and fall across `fill` of the width (its length on a log time scale),
    rising for rise_frac of that, then flat at zero to the right edge."""
    img = canvas(w, h)
    k = ad_shape(slope)
    n = 300
    gx0, gx1, gy0, gy1 = pad, w - pad, top, h - bottom
    pts = []
    for i in range(n + 1):
        u = i / n
        c = u / fill
        if c > 1.0:
            v = 0.0
        elif c <= rise_frac and rise_frac > 0:
            v = fg_curve(c / rise_frac, k, True)
        else:
            v = fg_curve((c - rise_frac) / max(1e-6, 1 - rise_frac), k, False)
        pts.append((gx0 + (gx1 - gx0) * u, gy1 - (gy1 - gy0) * v))
    c = hexc(hue)
    d = ImageDraw.Draw(img)
    d.polygon([(gx0 * S, gy1 * S)] + [(x * S, y * S) for x, y in pts] + [(gx1 * S, gy1 * S)], fill=c[:3] + (46,))
    xr = gx0 + (gx1 - gx0) * rise_frac * fill
    for yy in range(int(gy0), int(gy1), 6):
        d.line([(xr * S, yy * S), (xr * S, (yy + 3) * S)], fill=hexc("#3A404A"), width=S)
    glow(img, lambda dd: dd.line([(x * S, y * S) for x, y in pts], fill=c, width=int(2.2 * S), joint="curve"), 4)
    return img


def fg_phase_frame(w, h, ph, hue, pad=6):
    img = canvas(w, h)
    if ph is None:
        return img
    x = pad + (w - 2 * pad) * ph
    c = hexc(hue)
    glow(img, lambda d: (d.line([(x * S, 4 * S), (x * S, (h - 4) * S)], fill=(255, 255, 255, 200), width=int(1.5 * S)),
                         d.ellipse([(x - 4) * S, 0, (x + 4) * S, 8 * S], fill=(255, 255, 255, 255))), 4)
    return img


def led_frame(size, on, hue):
    img = canvas(size, size)
    c = size / 2
    if on:
        glow(img, lambda d: d.ellipse([(c - 5) * S, (c - 5) * S, (c + 5) * S, (c + 5) * S], fill=hexc(hue)), 3)
    else:
        ImageDraw.Draw(img).ellipse([(c - 5) * S, (c - 5) * S, (c + 5) * S, (c + 5) * S], fill=hexc("#2A2F37"))
    return img


# ---------------------------------------------------------------- routing meters
def bar_frame(w, h, v, hue):
    """A bipolar depth bar: v in -1..1 from the centre."""
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    mid = w / 2
    rrect(d, (0, h / 2 - 2, w, h / 2 + 2), 2, fill=hexc("#0F1215"))
    d.line([(mid * S, 0), (mid * S, h * S)], fill=hexc("#3A404A"), width=S)
    if abs(v) > 0.004:
        end = mid + (w / 2 - 1) * v
        glow(img, lambda dd: dd.rounded_rectangle([min(mid, end) * S, (h / 2 - 3) * S, max(mid, end) * S, (h / 2 + 3) * S],
                                                    radius=3 * S, fill=hexc(hue)), 2)
    return img


def range_frame(w, h, lo, hi):
    """The span the mixed signal can cover: a band from lo to hi (-1..1)."""
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    mid = w / 2
    rrect(d, (0, 2, w, h - 2), 5, fill=hexc("#0F1215"), outline=LINE)
    if hi - lo > 0.004:
        x0, x1 = mid + (w / 2 - 3) * lo, mid + (w / 2 - 3) * hi
        rrect(d, (x0, 5, x1, h - 5), 3, fill=hexc(CREAM, 70), outline=hexc(CREAM, 170), width=1)
    d.line([(mid * S, 2 * S), (mid * S, (h - 2) * S)], fill=hexc("#4A505A"), width=S)
    return img


def out_frame(w, h, v):
    img = canvas(w, h)
    if v is None:
        return img
    x = w / 2 + (w / 2 - 3) * v
    glow(img, lambda d: d.rounded_rectangle([(x - 2) * S, 0, (x + 2) * S, h * S], radius=2 * S, fill=(255, 255, 255, 255)), 3)
    return img


# ---------------------------------------------------------------- MRBLES
T_HUE, X_HUE, DV_HUE = "#FF7A59", "#5AB0FF", "#C9A0FF"
MRB_SCALES = [("MAJOR", [0, 2, 4, 5, 7, 9, 11]), ("MINOR", [0, 2, 3, 5, 7, 8, 10]), ("PENTA", [0, 2, 4, 7, 9]),
              ("PELOG", [0, 1, 3, 7, 8]), ("BHAIRAV", [0, 1, 4, 5, 7, 8, 11]), ("SHRI", [0, 1, 4, 6, 7, 8, 11])]


def marble(img, cx, cy, r, hue, alpha=255, lit=True):
    """A glossy marble: body, shading, specular highlight."""
    c = hexc(hue)
    if lit:
        glow(img, lambda d: d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
                                      fill=c[:3] + (int(alpha * .5),)), 5)
    d = ImageDraw.Draw(img)
    steps = max(4, int(r * 1.5))
    for i in range(steps, 0, -1):
        t = i / steps
        rr = r * t
        col = mix(mix(c, hexc("#FFFFFF"), 0.35), mix(c, hexc("#000000"), 0.45), t ** 1.6)
        off = (1 - t) * r * 0.35
        d.ellipse([(cx - rr - off) * S, (cy - rr - off) * S, (cx + rr - off) * S, (cy + rr - off) * S],
                  fill=col[:3] + (alpha,))
    hr = r * 0.28
    d.ellipse([(cx - r * .42 - hr) * S, (cy - r * .42 - hr) * S, (cx - r * .42 + hr) * S, (cy - r * .42 + hr) * S],
              fill=(255, 255, 255, int(alpha * .85)))


# 2.1: Marbles' three outputs, t1-t3 with X1-X3, each in its own colours
T_HUES = [T_HUE, "#F5C84A", "#FF6FB5"]
X_HUES = [X_HUE, "#4FD1C5", "#B48CFF"]
LANE_DX = [-8, 0, 8]       # X1-X3 sit side by side in a step's column
LANE_R = [8, 6, 7]


def mrb_column_frame(w, h, frame, py0, py1, ty0, ty1, lane=0):
    """One step of output lane (0: t1/X1, 1: t2/X2, 2: t3/X3). Lane 0: frame 0 empty, 1..25 a
    held pitch (no trigger), 26..50 a struck pitch with its trigger. Lanes 1 and 2: frame 0
    empty, 1..25 a struck pitch. Rows run from py1 (low) to py0 (high)."""
    img = canvas(w, h)
    if frame == 0:
        return img
    if lane:
        struck, row = True, frame - 1
    else:
        struck = frame >= 26
        row = (frame - 26) if struck else (frame - 1)
    cx = w / 2
    x = cx + LANE_DX[lane]
    y = py1 - (py1 - py0) * row / 24
    d = ImageDraw.Draw(img)
    if struck:
        rrect(d, (cx - w * 0.3, ty0, cx + w * 0.3, ty1), 3, fill=hexc(T_HUES[lane]))
        marble(img, x, y, LANE_R[lane], X_HUES[lane], 255, lit=True)
    else:
        rrect(d, (cx - w * 0.3, ty1 - 3, cx + w * 0.3, ty1), 1.5, fill=hexc("#2A2F37"))
        marble(img, x, y, 5, X_HUE, 110, lit=False)
    return img


def mrb_meter_frame(w, h, frame, frames, hue):
    """A bipolar meter: -1 at the left, 0 in the middle, +1 at the right (Turing X now)."""
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    rrect(d, (0, 0, w, h), h / 2, fill=hexc("#1E2228"))
    v = frame / (frames - 1)
    if frame > 0:
        rrect(d, (0, 0, max(h, w * v), h), h / 2, fill=hexc(hue))
    return img


def mrb_head_frame(w, h, cw, frame):
    """The current step: a soft vertical line through its column (frame 0: none)."""
    img = canvas(w, h)
    if frame == 0:
        return img
    x = cw * (frame - 1 + 0.5)
    glow(img, lambda d: d.line([(x * S, 2 * S), (x * S, (h - 2) * S)], fill=(255, 255, 255, 110), width=S), 4)
    return img


def mrb_loop_frame(w, h, cw, frame):
    """The deja vu loop: a band over the last `length` steps up to the current one,
    wrapping round the ring (frame 0: no loop)."""
    img = canvas(w, h)
    if frame == 0:
        return img
    pos, length = (frame - 1) // 16, (frame - 1) % 16 + 1
    cols = [(pos - k) % 16 for k in range(length)]
    d = ImageDraw.Draw(img)
    segs, start = [], None
    for c in range(17):
        if c < 16 and c in cols:
            start = c if start is None else start
        elif start is not None:
            segs.append((start, c - 1))
            start = None
    for a, b in segs:
        rrect(d, (a * cw + 3, 2, (b + 1) * cw - 3, h - 2), 6, fill=hexc(DV_HUE, 70), outline=hexc(DV_HUE, 200))
    a, b = max(segs, key=lambda s: s[1] - s[0])
    label = "DÉJÀ VU · %d" % length
    if (b - a + 1) * cw > 110:
        text(d, (a * cw + 12, h / 2 + 0.5), label, F("SemiBold", 9), hexc(DV_HUE), "lm", spacing=1.2)
    return img


def mrb_dist_frame(w, h, spread, bias):
    """The distribution Marbles draws pitches from: spread sets its width, bias its lean."""
    img = canvas(w, h)
    xs = np.linspace(0.002, 0.998, 200)
    if spread < 0.5:
        k = 2 + 160 * (0.5 - spread) ** 2
        a, b = k * bias + 1, k * (1 - bias) + 1
    else:
        k = 1 - (spread - 0.5) * 1.6
        a, b = max(0.25, k * (0.5 + bias)), max(0.25, k * (1.5 - bias))
    pdf = xs ** (a - 1) * (1 - xs) ** (b - 1)
    pdf = pdf / (pdf[5:-5].max() + 1e-9)
    pts = [((2 + (w - 4) * x) * S, (h - 2 - (h - 6) * min(1.0, p)) * S) for x, p in zip(xs, pdf)]
    d = ImageDraw.Draw(img)
    d.polygon([(2 * S, (h - 2) * S)] + pts + [((w - 2) * S, (h - 2) * S)], fill=hexc(X_HUE, 50))
    glow(img, lambda dd: dd.line(pts, fill=hexc(X_HUE), width=int(2 * S)), 3)
    return img


def mrb_keyboard(w, h, scale_index):
    """One octave with the scale's notes lit, and the scale's name above."""
    name, notes = MRB_SCALES[scale_index]
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    text(d, (0, 6), "SCALE · " + name, F("SemiBold", 10), INK_DIM, "lm", spacing=1.5)
    ky0, ky1 = 16, h - 1
    kw = w / 7
    for i, n in enumerate([0, 2, 4, 5, 7, 9, 11]):
        rrect(d, (i * kw + 1, ky0, (i + 1) * kw - 1, ky1), 3, fill=hexc(X_HUE) if n in notes else hexc("#D9D4CA"))
    for n, pos in ((1, 1), (3, 2), (6, 4), (8, 5), (10, 6)):
        bx = pos * kw
        rrect(d, (bx - kw * 0.3, ky0, bx + kw * 0.3, ky0 + (ky1 - ky0) * 0.6), 2,
              fill=mix(hexc(X_HUE), hexc("#000000"), 0.25) if n in notes else hexc("#22262C"))
    return img


# ---------------------------------------------------------------- RIPLE
FILT_HUE, FGA_HUE, FGB_HUE = "#F2C14E", "#FF8FB1", "#7FD3FF"
RIPLE_MODES = ["BP2", "LP2", "LP4", "HP2", "BP4"]   # in parameter order (gen_params.py rmode)
F_MIN, F_MAX = 20.0, 20000.0
DB_TOP, DB_BOT = 18.0, -36.0


def riple_response(freqs, fc, res, mode):
    """|H| in dB of the 4-pole cascade with feedback, tapped as RIPLE taps it."""
    s_ = 1j * freqs / fc
    k = 4.25 * res
    den = (1 + s_) ** 4 + k
    num = {"LP4": 1, "LP2": (1 + s_) ** 2, "BP2": 2 * s_ * (1 + s_) ** 2, "HP2": s_ ** 2 * (1 + s_) ** 2}[mode]
    h = np.abs(num * (1 + 0.65 * k) / den)
    return 20 * np.log10(np.maximum(h, 1e-6))


def riple_curve_frame(w, h, fc, res, mode, hue):
    img = canvas(w, h)
    freqs = np.logspace(math.log10(F_MIN), math.log10(F_MAX), 360)
    db = riple_response(freqs, fc, res, mode)
    fx = lambda f: w * math.log(f / F_MIN) / math.log(F_MAX / F_MIN)
    fy = lambda v: h * (DB_TOP - max(DB_BOT, min(DB_TOP, v))) / (DB_TOP - DB_BOT)
    pts = [(fx(f) * S, fy(v) * S) for f, v in zip(freqs, db)]
    d = ImageDraw.Draw(img)
    d.polygon([(0, h * S)] + pts + [(w * S, h * S)], fill=hexc(hue, 40))
    glow(img, lambda dd: dd.line(pts, fill=hexc(hue), width=int(2.4 * S), joint="curve"), 4)
    return img


def riple_cutoff_frame(w, h, v, hue):
    """The cutoff: a line on the log axis, with its frequency."""
    img = canvas(w, h)
    x = w * v
    hz = F_MIN * (F_MAX / F_MIN) ** v
    d = ImageDraw.Draw(img)
    d.line([(x * S, 0), (x * S, h * S)], fill=hexc(hue, 150), width=S)
    label = ("%.1f kHz" % (hz / 1000)) if hz >= 1000 else ("%d Hz" % hz)
    right = x > w - 70
    text(d, (x - 6 if right else x + 6, h - 10), label, F("SemiBold", 10), hexc(hue), "rm" if right else "lm")
    return img


def riple_sweep_frame(w, h, frame, n, hue):
    """The span FG A / FG B / FM sweep the cutoff over (frame 0: none)."""
    img = canvas(w, h)
    if frame == 0:
        return img
    lo, hi = (frame - 1) // n, (frame - 1) % n
    x0, x1 = w * lo / (n - 1), w * hi / (n - 1)
    if x1 - x0 < 6:
        x0, x1 = (x0 + x1) / 2 - 3, (x0 + x1) / 2 + 3
    d = ImageDraw.Draw(img)
    rrect(d, (x0, 1, x1, h - 1), 4, fill=hexc(hue, 70), outline=hexc(hue, 200))
    if x1 - x0 > 60:
        text(d, ((x0 + x1) / 2, h / 2 + 0.5), "SWEEP", F("SemiBold", 9), hexc(hue), "mm", spacing=1.5)
    return img


# ---------------------------------------------------------------- GRAIN
GRN_HUE, GRN_RND_HUE, GRN_MIX_HUE = "#C9A6FF", "#8FE3C8", "#F2A33A"


def grain_cloud_frame(w, h, time, t_amount, size_class, p_amount, hue=GRN_HUE, empty=False):
    """One frame of GRAIN's cloud, over the buffer: NOW at the right edge, the oldest audio at
    the left. TIME sets where the grains read; its amount spreads them toward anywhere in the
    buffer (Beads draws base + amount * (uniform - base)). Height is pitch, +/- 24 semitones
    across the frame; the pitch amount scatters grains up to 24 semitones either way. Width
    is the grain's length (short, medium, long). The same grains are drawn in every frame
    (one fixed random draw), so moving a knob slides or spreads them rather than reshuffling."""
    import random
    img = canvas(w, h)
    if empty:
        return img
    d = ImageDraw.Draw(img)
    pos = lambda u: w - 4 - (w - 8) * u          # 0 = now (right), 1 = oldest (left)
    lo = time * (1 - t_amount)
    hi = lo + t_amount
    band = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(band).rectangle([pos(hi) * S, 0, pos(lo) * S + 1, h * S], fill=hexc(GRN_RND_HUE, 20))
    img.alpha_composite(band)
    d = ImageDraw.Draw(img)
    x = pos(time)
    d.line([(x * S, 12 * S), (x * S, h * S)], fill=hexc(GRN_RND_HUE, 140), width=S)
    text(d, (x, 6), "TIME", F("SemiBold", 9), hexc(GRN_RND_HUE), "mm", spacing=1.5)
    mid = h / 2 + 4
    gw = [6.0, 22.0, 64.0][size_class]
    rng = random.Random(7)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for _ in range(22):
        u, v, a = rng.random(), rng.uniform(-1, 1), rng.uniform(0.45, 1.0)
        gx = pos(time + t_amount * (u - time))
        gy = mid - v * p_amount * (h / 2 - 14)
        top, bot = [], []
        for k in range(25):
            q = k / 24
            e = 1 - abs(2 * q - 1)
            e = e ** 0.6
            hh = 1.5 + 8 * e
            X = gx - gw / 2 + gw * q
            top.append((X * S, (gy - hh) * S))
            bot.append((X * S, (gy + hh) * S))
        ld.polygon(top + bot[::-1], fill=hexc(hue, int(160 * a)))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(3 * S)))
    img.alpha_composite(layer)
    return img
