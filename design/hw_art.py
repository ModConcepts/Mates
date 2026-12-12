"""ModConcepts hardware-panel art, after Friends 1.3.8 (design/build_skin_1.3.8.py): enamel and
brushed-silver panels with oval rack slots and a glyph by the name, black dot knobs with a tick
ring, cream knurled and chicken-head knobs. Drawn at skin_art's 2x."""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

import skin_art as A

S = A.S
GOLD = "#E9B949"
TH_BLACK = dict(name="black", c0="#1B1B1C", c1="#0C0C0D", edge="#2A2A2B", gold=GOLD, title="#F6F1E4", slot=GOLD,
                slot_fill="#08090A", tick="#E9E4D6", label="#F3EEE2", val="#F6F1E4", faint="#9C978C", hi="#FFE3A0",
                brushed=False, glyph=GOLD, ink="#111111", grain=14, bevel=16, dark=True)
TH_PURPLE = dict(TH_BLACK, name="purple", c0="#3A1F5C", c1="#1C0F30", edge="#4E2F78", tick="#D9C9F0", faint="#A898C4")
TH_TEAL = dict(TH_BLACK, name="teal", c0="#2B6F86", c1="#163C4A", edge="#0B1A20", tick="#BFE3EE", faint="#8FBFCD",
               label="#E6F4F8", slot="#BFE3EE", glyph="#BFE3EE")
TH_SILVER = dict(name="silver", c0="#E4E7EA", c1="#B3B8BE", edge="#7D838A", gold="#16181B", title="#16181B",
                 slot="#16181B", slot_fill="#9AA0A7", tick="#2A2D31", label="#16181B", val="#16181B", faint="#4A4F57",
                 hi="#C8700F", brushed=True, glyph="#16181B", ink="#E4E7EA", grain=10, bevel=110, dark=False)
AMBER = "#D97F12"


def hexc(h, a=255):
    return A.hexc(h, a)


def rr(d, box, r, **kw):
    A.rrect(d, box, r, **kw)


def _pt(cx, cy, r, a):
    return cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a))


def _ln(d, pts, col, w):
    d.line([(px * S, py * S) for px, py in pts], fill=hexc(col), width=int(round(w * S)), joint="curve")


def hw_panel(img, x, w, title, th, glyph=None, y=62, h=556):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x * S, (y + 4) * S, (x + w) * S, (y + h + 4) * S], radius=9 * S, fill=(0, 0, 0, 170))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5 * S)))
    gw, gh = int(w * S), int(h * S)
    grad = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    a, b = hexc(th["c0"]), hexc(th["c1"])
    rnd = random.Random(hash(title) & 0xFFFF)
    for k in range(gh):
        t = k / gh
        base = [a[i] + (b[i] - a[i]) * t for i in range(3)]
        j = rnd.uniform(-6, 6) if th["brushed"] else 0
        gd.line([(0, k), (gw, k)], fill=tuple(max(0, min(255, int(c + j))) for c in base) + (255,))
    noise = Image.effect_noise((gw, gh), 64).point(lambda v: int(min(255, abs(v - 128) * th["grain"] / 64)))
    speck = Image.new("RGBA", (gw, gh), (255, 255, 255, 0))
    speck.putalpha(noise)
    grad.alpha_composite(speck)
    mask = Image.new("L", grad.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, gw - 1, gh - 1], radius=9 * S, fill=255)
    img.paste(grad, (int(x * S), int(y * S)), mask)
    d = ImageDraw.Draw(img)
    rr(d, (x, y, x + w, y + h), 9, outline=hexc(th["edge"]), width=1.2)
    rr(d, (x + 1.5, y + 1.5, x + w - 1.5, y + h - 1.5), 8, outline=hexc("#FFFFFF", th["bevel"]), width=1)
    for sx, sy in ((x + 16, y + 12), (x + w - 58, y + h - 26)):
        rr(d, (sx, sy, sx + 42, sy + 15), 7.5, fill=hexc(th["slot_fill"]), outline=hexc(th["slot"]), width=2.4)
    A.text(d, (x + w - 40, y + 30), title, A.F("Bold", 21), hexc(th["title"]), "rs", spacing=1.5)
    gx, gy = x + w - 22, y + 23
    d.ellipse([(gx - 9.5) * S, (gy - 9.5) * S, (gx + 9.5) * S, (gy + 9.5) * S], fill=hexc(th["glyph"]))
    (glyph or g_wave)(d, gx, gy, th["ink"])
    return d


# ---- glyphs
def g_wave(d, cx, cy, ink):
    _ln(d, [(cx - 6 + 12 * k / 20, cy - 3.5 * math.sin(2 * math.pi * k / 20)) for k in range(21)], ink, 2.0)


def g_fold(d, cx, cy, ink):
    _ln(d, [(cx - 6, cy + 3), (cx - 3, cy - 3), (cx, cy + 3), (cx + 3, cy - 3), (cx + 6, cy + 3)], ink, 1.8)


def g_bars(d, cx, cy, ink):
    for dx, hh in ((-4, 3.5), (0, 5.5), (4, 3.5)):
        d.rectangle([(cx + dx - 1.4) * S, (cy - hh + 1) * S, (cx + dx + 1.4) * S, (cy + 4) * S], fill=hexc(ink))


def g_env(d, cx, cy, ink):
    _ln(d, [(cx - 6, cy + 4), (cx - 3, cy - 4), (cx, cy), (cx + 3, cy), (cx + 6, cy + 4)], ink, 1.8)


def g_note(d, cx, cy, ink):
    d.ellipse([(cx - 4.6) * S, (cy + 0.6) * S, (cx + 0.6) * S, (cy + 5) * S], fill=hexc(ink))
    _ln(d, [(cx + 0.2, cy + 3), (cx + 0.2, cy - 6), (cx + 4, cy - 4)], ink, 1.7)


def g_dots(d, cx, cy, ink):
    for dx, dy in ((-3.5, -3.5), (3.5, -3.5), (0, 0), (-3.5, 3.5), (3.5, 3.5)):
        d.ellipse([(cx + dx - 1.5) * S, (cy + dy - 1.5) * S, (cx + dx + 1.5) * S, (cy + dy + 1.5) * S], fill=hexc(ink))


def g_lp(d, cx, cy, ink):
    _ln(d, [(cx - 6, cy - 2), (cx, cy - 2), (cx + 2, cy - 3.5), (cx + 6, cy + 4)], ink, 1.8)


def g_loop(d, cx, cy, ink):
    d.arc([(cx - 5) * S, (cy - 5) * S, (cx + 5) * S, (cy + 5) * S], 30, 330, fill=hexc(ink), width=int(1.8 * S))
    _ln(d, [(cx + 4.3, cy - 2.5), (cx + 4.6, cy + 0.6), (cx + 1.8, cy - 0.6)], ink, 1.6)


# ---- knobs
def hw_arc(d, cx, cy, r, a0, a1, col, w):
    if a1 < a0:
        a0, a1 = a1, a0
    if a1 - a0 < 0.5:
        return
    box = [(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S]
    d.arc(box, a0 - 90, a1 - 90, fill=hexc(col), width=int(round(w * S)))
    for an in (a0, a1):
        ex, ey = _pt(cx, cy, r, an)
        d.ellipse([(ex - w / 2) * S, (ey - w / 2) * S, (ex + w / 2) * S, (ey + w / 2) * S], fill=hexc(col))


def radial_disc(img, cx, cy, r, c_in, c_out, off=(-0.25, -0.35)):
    d = ImageDraw.Draw(img)
    a, b = hexc(c_out), hexc(c_in)
    n = max(8, int(r * S))
    for k in range(n):
        t = k / n
        rk = r * (1 - t)
        ox, oy = cx + off[0] * r * t, cy + off[1] * r * t
        d.ellipse([(ox - rk) * S, (oy - rk) * S, (ox + rk) * S, (oy + rk) * S],
                  fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,))


def knob_shadow(img, cx, cy, r, dy=4, blur=4, alpha=190):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([(cx - r) * S, (cy - r + dy) * S, (cx + r) * S, (cy + r + dy) * S], fill=(0, 0, 0, alpha))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur * S)))


def hw_ticks(d, cx, cy, r, th, n=21, major=5):
    for i in range(n):
        a = -135 + 270 * i / (n - 1)
        big = i % major == 0
        p0, p1 = _pt(cx, cy, r + 6, a), _pt(cx, cy, r + (12 if big else 10), a)
        _ln(d, [p0, p1], th["gold"] if big else th["tick"], 2.4 if big else 1.8)


def side_arcs(d, cx, cy, r, th):
    for k, (a0, a1) in enumerate(((-122, -78), (78, 122))):
        hw_arc(d, cx, cy, r, a0, a1, th["gold"], 3)
        px, py = _pt(cx, cy, r, a0 if k == 0 else a1)
        d.ellipse([(px - 5) * S, (py - 5) * S, (px + 5) * S, (py + 5) * S], fill=hexc(th["gold"]))


def _strip(fr, frames, size):
    def one(i):
        img = A.canvas(size, size)
        fr(i, img)
        return img
    return A.strip(one, frames, size, size)


def dot_knob_size(r):
    return int(2 * r + 10)


def dot_knob_strip(r, acc, bipolar, frames):
    size = dot_knob_size(r)

    def fr(i, img):
        c = size / 2
        v = i / (frames - 1)
        a = -135 + 270 * v
        d = ImageDraw.Draw(img)
        if acc:
            hw_arc(d, c, c, r + 2.6, 0 if bipolar else -135, a, acc, 2.6)
        d.ellipse([(c - r) * S, (c - r) * S, (c + r) * S, (c + r) * S], fill=hexc("#000000"))
        radial_disc(img, c, c, r - 1, "#34373C", "#08090A")
        d = ImageDraw.Draw(img)
        ri = r * 0.72
        d.ellipse([(c - ri) * S, (c - ri) * S, (c + ri) * S, (c + ri) * S], fill=hexc("#16181B"), outline=hexc("#3C4046"), width=S)
        p0, p1 = _pt(c, c, r * 0.15, a), _pt(c, c, r * 0.9, a)
        _ln(d, [p0, p1], "#F4EFE2", 3.4)
        for px, py in (p0, p1):
            d.ellipse([(px - 1.7) * S, (py - 1.7) * S, (px + 1.7) * S, (py + 1.7) * S], fill=hexc("#F4EFE2"))
    return _strip(fr, frames, size)


def cream_knob_strip(r, frames, edge="#D9D2C3"):
    size = int(2 * r + 12)

    def fr(i, img):
        c = size / 2
        a = -135 + 270 * i / (frames - 1)
        d = ImageDraw.Draw(img)
        n = 44
        pts = []
        for k in range(n):
            a0 = 360 * k / n
            a1 = a0 + 360 / n / 2
            pts += [_pt(c, c, r + 4, a0), _pt(c, c, r + 4, a1), _pt(c, c, r - 1, a1), _pt(c, c, r - 1, a0 + 360 / n)]
        d.polygon([(px * S, py * S) for px, py in pts], fill=hexc(edge), outline=hexc("#1A1A1A"))
        radial_disc(img, c, c, r - 2, "#FFFDF7", "#CFC7B6", (-0.24, -0.4))
        d = ImageDraw.Draw(img)
        p0, p1 = _pt(c, c, r * 0.1, a), _pt(c, c, r * 0.86, a)
        _ln(d, [p0, p1], "#151515", 4)
        for px, py in (p0, p1):
            d.ellipse([(px - 2) * S, (py - 2) * S, (px + 2) * S, (py + 2) * S], fill=hexc("#151515"))
    return _strip(fr, frames, size)


def chicken_strip(r, frames, pointer="#F4EFE2"):
    size = int(2 * r + 6)

    def fr(i, img):
        c = size / 2
        a = -135 + 270 * i / max(1, frames - 1)
        d = ImageDraw.Draw(img)
        d.ellipse([(c - r) * S, (c - r) * S, (c + r) * S, (c + r) * S], fill=hexc("#000000"))
        radial_disc(img, c, c, r - 0.8, "#3A3D42", "#0B0C0D")
        d = ImageDraw.Draw(img)
        pts = []
        n = 7
        for k in range(n * 24 + 1):
            an = k / (n * 24) * 360
            rr_ = r * 0.74 + r * 0.07 * math.cos(math.radians(an * n))
            pts.append(tuple(v * S for v in _pt(c, c, rr_, an + a)))
        d.polygon(pts, fill=hexc("#17191C"), outline=hexc("#4A4E55"))
        hl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(hl).ellipse([(c - r * 0.58) * S, (c - r * 0.52) * S, (c + r * 0.18) * S, (c - r * 0.2) * S],
                                   fill=(255, 255, 255, 20))
        img.alpha_composite(hl)
        d = ImageDraw.Draw(img)
        p0, p1 = _pt(c, c, r * 0.12, a), _pt(c, c, r * 0.64, a)
        _ln(d, [p0, p1], pointer, 6)
        for px, py in (p0, p1):
            d.ellipse([(px - 3) * S, (py - 3) * S, (px + 3) * S, (py + 3) * S], fill=hexc(pointer))
    return _strip(fr, frames, size)


# ---------------------------------------------------------------- 1.2: Eurorack white-panel style
# Light aluminium, black type, black-skirted knobs with white caps, slate display windows,
# dotted patch lines. Our own take on the classic white-panel look (no maker's marks).
TH_MI = dict(name="mi", c0="#F6F6F4", c1="#E8E9E7", edge="#BFC2C6", gold="#111214", title="#111214", tick="#9A9EA4",
             label="#111214", val="#111214", faint="#6E7279", hi="#D97F12", brushed=False, grain=5, dark=False,
             mutable=True, slate="#2A303A", track="#CDD0D4")


def g_square(d, cx, cy, ink, s=11):
    """The panel's name mark: a square of dots."""
    rr(d, (cx - s, cy - s, cx + s, cy + s), 2, outline=hexc(ink), width=1.6)
    for i in range(4):
        for j in range(4):
            r = 1.3 if (i in (1, 2) or j in (1, 2)) else 0.9
            px, py = cx - 6 + i * 4, cy - 6 + j * 4
            d.ellipse([(px - r) * S, (py - r) * S, (px + r) * S, (py + r) * S], fill=hexc(ink))


def mi_panel(img, x, w, title, th=TH_MI, y=62, h=556, tag=None):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x * S, (y + 3) * S, (x + w) * S, (y + h + 3) * S], radius=6 * S, fill=(0, 0, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4 * S)))
    gw, gh = int(w * S), int(h * S)
    grad = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    a, b = hexc(th["c0"]), hexc(th["c1"])
    for k in range(gh):
        t = k / gh
        gd.line([(0, k), (gw, k)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,))
    noise = Image.effect_noise((gw, gh), 64).point(lambda v: int(min(255, abs(v - 128) * th["grain"] / 64)))
    speck = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    speck.putalpha(noise)
    grad.alpha_composite(speck)
    mask = Image.new("L", grad.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, gw - 1, gh - 1], radius=6 * S, fill=255)
    img.paste(grad, (int(x * S), int(y * S)), mask)
    d = ImageDraw.Draw(img)
    rr(d, (x, y, x + w, y + h), 6, outline=hexc(th["edge"]), width=1)
    for hx, hy in ((x + 18, y + 18), (x + w - 18, y + 18), (x + 18, y + h - 16), (x + w - 18, y + h - 16)):
        d.ellipse([(hx - 5.5) * S, (hy - 5.5) * S, (hx + 5.5) * S, (hy + 5.5) * S], fill=hexc("#0C0D0F"))
    f = A.F("Light", 30)
    tw = d.textlength(title, font=f) / S
    tx = x + w / 2 - tw / 2 + 16
    g_square(d, tx - 22, y + 27, th["title"])
    A.text(d, (tx, y + 38), title, f, hexc(th["title"]), "ls", spacing=0.5)
    if tag:
        A.text(d, (tx + tw + 12, y + 26), tag[0], A.F("Light", 12), hexc(th["title"]), "ls", spacing=0.3)
        A.text(d, (tx + tw + 12, y + 39), tag[1], A.F("Light", 12), hexc(th["title"]), "ls", spacing=0.3)
    # a woven band under the name
    by = y + 52
    for k in range(int((w - 40) / 8)):
        px = x + 20 + k * 8
        _ln(d, [(px, by + 3), (px + 4, by), (px + 8, by + 3)], "#C9CCD0", 1.0)
        _ln(d, [(px, by + 3), (px + 4, by + 6), (px + 8, by + 3)], "#D8DADD", 1.0)
    A.text(d, (x + w / 2, y + h - 12), "MODCONCEPTS", A.F("Bold", 10), hexc("#2A2D31"), "ms", spacing=2.0)
    return d


def dotted(d, pts, col="#2A2D31", gap=5, r=1.1):
    """A dotted patch line through pts."""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / gap))
        for k in range(n + 1):
            px, py = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            d.ellipse([(px - r) * S, (py - r) * S, (px + r) * S, (py + r) * S], fill=hexc(col))


def mi_track(d, cx, cy, r, th=TH_MI):
    hw_arc(d, cx, cy, r + 8, -135, 135, th["track"], 3)


def mi_big_size(r):
    return int(2 * r + 24)


def mi_big_strip(r, acc, bipolar, frames):
    """A big knob: ribbed black skirt, white cap, a white line down the skirt; the value as a
    thin arc over the panel's printed track."""
    size = mi_big_size(r)

    def fr(i, img):
        c = size / 2
        v = i / (frames - 1)
        a = -135 + 270 * v
        d = ImageDraw.Draw(img)
        if acc:
            hw_arc(d, c, c, r + 8, 0 if bipolar else -135, a, acc, 3)
        d.ellipse([(c - r) * S, (c - r) * S, (c + r) * S, (c + r) * S], fill=hexc("#050506"))
        radial_disc(img, c, c, r - 1, "#2C2F33", "#0A0B0C", (-0.15, -0.25))
        d = ImageDraw.Draw(img)
        for k in range(36):                      # the skirt's ribs
            an = k * 10 + a
            p0, p1 = _pt(c, c, r * 0.66, an), _pt(c, c, r * 0.96, an)
            _ln(d, [p0, p1], "#1E2124", 1.1)
        rc = r * 0.6
        radial_disc(img, c, c, rc, "#FFFFFF", "#D9D9D6", (-0.2, -0.35))
        d = ImageDraw.Draw(img)
        d.ellipse([(c - rc) * S, (c - rc) * S, (c + rc) * S, (c + rc) * S], outline=hexc("#9C9FA3"), width=S)
        p0, p1 = _pt(c, c, rc + 1, a), _pt(c, c, r * 0.97, a)
        _ln(d, [p0, p1], "#F4F4F2", max(3.0, r * 0.12))
    return _strip(fr, frames, size)


def mi_small_strip(r, acc, bipolar, frames):
    """A small knob (attenuverter): black, a white line."""
    size = mi_big_size(r)

    def fr(i, img):
        c = size / 2
        v = i / (frames - 1)
        a = -135 + 270 * v
        d = ImageDraw.Draw(img)
        if acc:
            hw_arc(d, c, c, r + 8, 0 if bipolar else -135, a, acc, 3)
        d.ellipse([(c - r) * S, (c - r) * S, (c + r) * S, (c + r) * S], fill=hexc("#050506"))
        radial_disc(img, c, c, r - 1, "#3A3D42", "#0B0C0D", (-0.2, -0.3))
        d = ImageDraw.Draw(img)
        p0, p1 = _pt(c, c, r * 0.3, a), _pt(c, c, r * 0.95, a)
        _ln(d, [p0, p1], "#F4F4F2", 2.6)
    return _strip(fr, frames, size)


def lighten_chip(img):
    """A dark 'off' chip redrawn for a light panel: paper fill, grey edge, dark type
    (saturated pixels, such as a colour dot, keep their colour)."""
    px = img.convert("RGBA")
    data = px.load()
    paper, ink = (250, 250, 248), (30, 32, 36)
    lo, hi = 30.0, 160.0
    for yy in range(px.height):
        for xx in range(px.width):
            r_, g_, b_, a_ = data[xx, yy]
            if a_ == 0:
                continue
            if max(r_, g_, b_) - min(r_, g_, b_) > 60:
                continue
            L = 0.3 * r_ + 0.59 * g_ + 0.11 * b_
            t = max(0.0, min(1.0, (L - lo) / (hi - lo)))
            data[xx, yy] = tuple(int(paper[i] + (ink[i] - paper[i]) * t) for i in range(3)) + (a_,)
    return px


def darken_on_chip(img):
    """A cream 'on' chip redrawn for a light panel: slate fill, white type."""
    px = img.convert("RGBA")
    data = px.load()
    w, h = px.size
    r0, g0, b0, _ = data[w // 2, 2]
    if 0.3 * r0 + 0.59 * g0 + 0.11 * b0 < 200 or max(r0, g0, b0) - min(r0, g0, b0) > 40:
        return img
    slate, white = (42, 48, 58), (250, 250, 248)
    for yy in range(h):
        for xx in range(w):
            r_, g_, b_, a_ = data[xx, yy]
            if a_ == 0:
                continue
            L = 0.3 * r_ + 0.59 * g_ + 0.11 * b_
            t = max(0.0, min(1.0, (220.0 - L) / 190.0))
            data[xx, yy] = tuple(int(slate[i] + (white[i] - slate[i]) * t) for i in range(3)) + (a_,)
    return px


# ---------------------------------------------------------------- 1.2: Friends 1.4.0's FG module
def arrow_band(img, p0, p1, width, head_w, head_l, col, label=None, label_col="#F4F5F6", size=15):
    """A thick graphic arrow from p0 to p1 (head at p1), with a label written along it."""
    x0, y0 = p0
    x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    bx, by = x1 - ux * head_l, y1 - uy * head_l
    hw, hh = width / 2, head_w / 2
    pts = [(x0 + nx * hw, y0 + ny * hw), (bx + nx * hw, by + ny * hw), (bx + nx * hh, by + ny * hh), (x1, y1),
           (bx - nx * hh, by - ny * hh), (bx - nx * hw, by - ny * hw), (x0 - nx * hw, y0 - ny * hw)]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([((px + 1.5) * S, (py + 3) * S) for px, py in pts], fill=(0, 0, 0, 110))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2.5 * S)))
    ImageDraw.Draw(img).polygon([(px * S, py * S) for px, py in pts], fill=hexc(col))
    if label:
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        if ang > 90 or ang < -90:
            ang += 180
        f = A.F("Light", size)
        tw = int(ImageDraw.Draw(img).textlength(label, font=f) + len(label) * 4 * S) + 8 * S
        t = Image.new("RGBA", (tw, int(width * S)), (0, 0, 0, 0))
        A.text(ImageDraw.Draw(t), (tw / 2 / S, width / 2), label, f, hexc(label_col), "mm", spacing=3.0)
        t = t.rotate(-ang, resample=Image.BICUBIC, expand=True)
        cx, cy = (x0 + bx) / 2, (y0 + by) / 2
        img.alpha_composite(t, (int(cx * S - t.width / 2), int(cy * S - t.height / 2)))


def cycle_btn(on, led="#FF3B30"):
    """A push button with its LED above (CYCLE, RETRIG)."""
    w, h = 44, 58
    img = A.canvas(w, h)
    lx, ly = w / 2, 9
    if on:
        g = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([(lx - 9) * S, (ly - 9) * S, (lx + 9) * S, (ly + 9) * S], fill=hexc(led, 110))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(2 * S)))
    d = ImageDraw.Draw(img)
    d.ellipse([(lx - 5.5) * S, (ly - 5.5) * S, (lx + 5.5) * S, (ly + 5.5) * S], fill=hexc(led if on else "#5A1C1A"),
              outline=hexc("#2A2D31"), width=S)
    knob_shadow(img, w / 2, 38, 15, 2, 2, 170)
    radial_disc(img, w / 2, 38, 16, "#3A3D42" if not on else "#2A2D31", "#0B0C0D", (-0.2, -0.3))
    d = ImageDraw.Draw(img)
    d.ellipse([(w / 2 - 16) * S, 22 * S, (w / 2 + 16) * S, 54 * S], outline=hexc("#000000"), width=S)
    return A.finish(img)


def fg_clk_btn(w, h, lab, on, col):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    rr(d, (0, 0, w, h), 5, fill=hexc("#26292E" if on else "#0E1012"), outline=hexc(col if on else "#3A3D42"),
       width=1.6 if on else 1)
    A.text(d, (w / 2, h / 2), lab, A.F("Bold", 10), hexc(col if on else "#9A9EA5"), "mm", spacing=0.8)
    return A.finish(img)
