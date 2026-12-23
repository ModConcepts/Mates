"""Mates' pages as vertical Eurorack modules, in the style of ModConcepts Friends.

Every page is a row of module panels (a brushed face, a colour stripe, four screws, the name
and maker), and each Q-Link bank is one module or one block of a module. build_skin.py keeps
the shared machinery (components, pickers, Q-Link maps); this file draws the pages and places
their controls. install(B) hands the page builders, and the backgrounds the pop-ups blur, to
build_skin."""
import math

from PIL import Image, ImageDraw

import skin_art as A
import hw_art as HW
import mosc2_art as M
import pages_14 as X       # 1.4: EXPRESSION, live rings, the header's meter, drag-the-curve, animations

B = None          # build_skin, set by install()
S = A.S
W, H = 1280, 628
MOD_Y, MOD_H = 62, 556
FAINT, DIM, CREAM = A.INK_FAINT_HEX, A.INK_DIM_HEX, A.CREAM
DISPLAY_FILL, CARD_FILL, CARD_LINE = "#0B0D10", "#16191E", "#272B32"
MGREEN = "#57D98A"
BUILD_HUE = "#7FA8FF"


def install(b):
    global B
    B = b
    _button, _toggle = b.button, b.toggle

    def button(skin, on_file, on_img, off_file, off_img, bid, n, x, y, param):
        if LIGHT[0] and is_light(x + on_img.size[0] / 2, y + on_img.size[1] / 2):
            off_file, off_img = off_file.replace(".png", "_lt.png"), HW.lighten_chip(off_img)
            on_file, on_img = on_file.replace(".png", "_lt.png"), HW.darken_on_chip(on_img)
        return _button(skin, on_file, on_img, off_file, off_img, bid, n, x, y, param)

    def toggle(skin, on_file, on_img, off_file, off_img, x, y, param):
        if LIGHT[0] and is_light(x + on_img.size[0] / 2, y + on_img.size[1] / 2):
            off_file, off_img = off_file.replace(".png", "_lt.png"), HW.lighten_chip(off_img)
            on_file, on_img = on_file.replace(".png", "_lt.png"), HW.darken_on_chip(on_img)
        return _toggle(skin, on_file, on_img, off_file, off_img, x, y, param)
    b.button, b.toggle = button, toggle
    X.install(b, __import__(__name__))
    b.mosc_background = mosc_bg
    b.route_background = route_bg
    b.route_x_background = route_x_bg
    return dict(mosc=build_mosc, mosc_set=build_mosc_set, riple=build_riple, grain=build_grain,
                mrbles=build_mrbles, route_x=build_route_x, fg=build_fg, route=build_route, signs=build_signs,
                expr=X.build_expr)


# ====================================================================== drawing
# ---- 1.2: hardware panels (Friends 1.3.8). Each page registers its panels (with their theme,
# None for the dark modulation modules) and its dark display boxes; text, knobs and value labels
# take the colours of the panel they sit on.
PANELS, DARKS = [], []
LIGHT = [True]      # off while a page builds its full-screen pickers


def is_light(x, y):
    th = theme_at(x, y)
    return bool(th and th.get("mutable"))


def theme_at(x, y):
    for x0, y0, x1, y1 in DARKS:
        if x0 <= x <= x1 and y0 <= y <= y1:
            return None
    for x0, y0, x1, y1, th in PANELS:
        if x0 <= x <= x1 and y0 <= y <= y1:
            return th
    return None


def tcol(col, x, y):
    th = theme_at(x, y)
    if th and isinstance(col, str):
        return {CREAM: th["val"], DIM: th["label"], FAINT: th["faint"]}.get(col, col)
    return col


HERO = {"model": "chicken", "rpl_freq": "cream", "mrb_dejavu": "cream", "grn_time": "cream", "decay": "cream"}


def text(d, xy, s, size, col, anchor="ms", sp=1.5, style="SemiBold"):
    th = theme_at(*xy)
    if th and col in (DIM, CREAM, FAINT) and style == "SemiBold" and col != FAINT:
        style = "Bold"
    col = tcol(col, *xy)
    A.text(d, xy, s, A.F(style, size), A.hexc(col) if isinstance(col, str) else col, anchor, spacing=sp)


def screw(d, x, y):
    d.ellipse([(x - 5) * S, (y - 5) * S, (x + 5) * S, (y + 5) * S], fill=A.hexc("#3A3E45"), outline=A.hexc("#24272C"))
    d.line([((x - 3) * S, (y + 3) * S), ((x + 3) * S, (y - 3) * S)], fill=A.hexc("#1A1C20"), width=int(1.6 * S))


def module_bg(img, x, w, title, sub, col, th=None, glyph=None):
    """A vertical module. With a theme: a Friends hardware panel (enamel or brushed silver, rack
    slots, name and glyph). Without: the dark modulation module (colour stripe, screws, maker).
    1.2: no subtitles (sub is ignored)."""
    y, h = MOD_Y, MOD_H
    PANELS.append((x, y, x + w, y + h, th))
    if th and th.get("mutable"):
        return HW.mi_panel(img, x, w, title, th, tag=glyph)
    if th:
        return HW.hw_panel(img, x, w, title, th, glyph)
    sub = None
    grad = Image.new("RGBA", (int(w * S), int(h * S)))
    gd = ImageDraw.Draw(grad)
    c0, c1 = A.hexc("#1D2026"), A.hexc("#15171B")
    for k in range(int(h * S)):
        t = k / (h * S)
        gd.line([(0, k), (w * S, k)], fill=tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", grad.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=6 * S, fill=255)
    img.paste(grad, (int(x * S), int(y * S)), mask)
    d = ImageDraw.Draw(img)
    A.rrect(d, (x, y, x + w, y + h), 6, outline=A.hexc("#2F333A"), width=1)
    A.rrect(d, (x, y, x + w, y + 4), 2, fill=A.hexc(col))
    for sx, sy in ((x + 16, y + 20), (x + w - 16, y + 20), (x + 16, y + h - 18), (x + w - 16, y + h - 18)):
        screw(d, sx, sy)
    text(d, (x + w / 2, y + 30), title, 20, CREAM, "ms", 4.0, "Bold")
    if sub:
        text(d, (x + w / 2, y + 47), sub, 10, col, "ms", 2.5)
    text(d, (x + w / 2, y + h - 14), "MODCONCEPTS", 9, FAINT, "ms", 3.0)
    return d


def qbadge(d, x, y, bank, n, col):
    A.rrect(d, (x - 15, y - 8, x + 15, y + 8), 8, fill=A.hexc(DISPLAY_FILL), outline=A.hexc(col), width=1)
    A.text(d, (x, y), "Q%d·%d" % (bank, n), A.F("Bold", 10), A.hexc(col), "mm", spacing=0)   # always on the dark badge


def kticks(d, cx, cy, r, n=11):
    for i in range(n):
        t = math.radians(-135 + 270 * i / (n - 1))
        x0, y0 = cx + (r + 3) * math.sin(t), cy - (r + 3) * math.cos(t)
        x1, y1 = cx + (r + 7) * math.sin(t), cy - (r + 7) * math.cos(t)
        d.line([(x0 * S, y0 * S), (x1 * S, y1 * S)], fill=A.hexc(FAINT), width=int(1.2 * S))


def page_canvas(title, right=None, dots=None, hue=None):
    del PANELS[:], DARKS[:]
    img = A.canvas(W, H, A.BG)
    d = ImageDraw.Draw(img)
    B.header_mates(img, d)
    tx = 378
    if dots is not None:
        for i in range(3 if title.startswith("MOSC") else 2):   # 1.4: MOSC has a third page, EXPRESSION
            cx = 384 + i * 14
            if i == dots:
                d.ellipse([(cx - 4) * S, 26 * S, (cx + 4) * S, 34 * S], fill=A.INK)
            else:
                d.ellipse([(cx - 4) * S, 26 * S, (cx + 4) * S, 34 * S], outline=A.INK_DIM, width=S)
        tx = 410
    text(d, (TH_X - 12, 30), "TURING", 11, A.T_HUE, "rm", 2.5)
    return img, d


TH_X, TH_Y, TH_W, TH_H = 1046, 14, 212, 32   # TURING's Off / Note / Mod, in every page's header


def turing_header(skin):
    return chips(skin, "hdr_mrb_on", "mrb_on", ["OFF", "NOTE", "MOD"], TH_X, TH_Y, TH_W, TH_H, A.T_HUE, 11, gap=4)


def tab(skin, name, fn_key, comps, qbounds, sub=0):
    """Every page: TURING's switch in the header (hidden, like the page, under a picker)."""
    hdr = turing_header(skin)
    closed = {("MOSC", 0): B.MPICK_CLOSED, ("FG", 0): B.PICK_CLOSED, ("FG", 1): B.PICK_CLOSED, ("TURING", 1): B.XPICK_CLOSED,
              ("LFO-8", 0): LPICK_CLOSED}.get((name, sub))
    if closed:
        for c in hdr:
            c["bounds"]["additionalInvalidatingHandles"].append(closed)
    comps = X.add_rings(skin, comps)   # 1.4: a ring round every knob a modulator moves, under the knob
    comps += hdr   # last, so no page background (MOSC has one per bank) covers it
    comps += X.header_live(skin, [closed] if closed else None)   # 1.4: MPE lamp and output meter
    comps = X.fix_targets(skin, comps)   # 1.4: whole buttons take taps, small ones a larger target
    B.tab(skin, name, fn_key, comps, qbounds, sub=sub)


def display_box(d, x, y, w, h, outline=CARD_LINE):
    if is_light(x + 2, y + 2):
        DARKS.append((x, y, x + w, y + h))
        A.rrect(d, (x, y, x + w, y + h), 8, fill=A.hexc(HW.TH_MI["slate"]))
        return
    DARKS.append((x, y, x + w, y + h))
    A.rrect(d, (x, y, x + w, y + h), 10, fill=A.hexc(DISPLAY_FILL), outline=A.hexc(outline))


def knob_bg(img, cx, cy, r, label, col, q=None):
    """A knob in a module: name above, ticks and body, Q badge under its value."""
    d = ImageDraw.Draw(img)
    text(d, (cx, cy - r - 16), label, 11, DIM, "ms", 1.8)
    knob_base(img, cx, cy, r)
    d = ImageDraw.Draw(img)
    if q:
        qbadge(d, cx, cy + r + 42, q[0], q[1], col)
    return d


def knob_base(img, cx, cy, r):
    """What a knob's film strip sits on: ticks and the body (dark modules), or the hardware
    panel's tick ring and shadow (the strip draws the whole knob)."""
    th = theme_at(cx, cy)
    if th and th.get("mutable"):
        HW.knob_shadow(img, cx, cy, r, 3, 3, 120)
        HW.mi_track(ImageDraw.Draw(img), cx, cy, r)
    elif th:
        HW.knob_shadow(img, cx, cy, r, 3, 3, 170)
        HW.hw_ticks(ImageDraw.Draw(img), cx, cy, r, th)
    else:
        kticks(ImageDraw.Draw(img), cx, cy, r + 4)
        A.knob_body(img, cx, cy, r)


def row_bg(img, x, w, y, label, col, q=None, sub=None, line=True):
    """Friends' knob row: the knob at the left, its name and value beside it, the Q badge at the right."""
    d = ImageDraw.Draw(img)
    cx = x + 48
    knob_base(img, cx, y, 20)
    d = ImageDraw.Draw(img)
    text(d, (x + 90, y - 6), label, 11, DIM, "ls", 1.8)
    if q:
        qbadge(d, x + w - 34, y - 10, q[0], q[1], col)
    th = theme_at(cx, y)
    if line:
        lc = A.hexc(th["tick"], 60) if th else A.hexc("#2A2E35")
        d.line([((x + 16) * S, (y + 37) * S), ((x + w - 16) * S, (y + 37) * S)], fill=lc, width=S)
    return d


def strip(skin, r, col, bip, line=False, kind=None):
    if kind == "cream":
        file = "hwc_%d.png" % r
        return file, skin.images.get(file) or HW.cream_knob_strip(r, B.KF)
    if kind == "cream_dk":
        file = "hwcd_%d.png" % r
        return file, skin.images.get(file) or HW.cream_knob_strip(r, B.KF, "#25272B")
    if kind == "chicken":
        file = "hwh_%d.png" % r
        return file, skin.images.get(file) or HW.chicken_strip(r, B.KF)
    if kind in ("mi_big", "mi_small"):
        file = "mi%s_%d_%s_%d.png" % (kind[3], r, col.strip("#"), int(bip))
        fn = HW.mi_big_strip if kind == "mi_big" else HW.mi_small_strip
        return file, skin.images.get(file) or fn(r, col, bip, B.KF)
    if kind == "dot":
        file = "hwd_%d_%s_%d.png" % (r, col.strip("#"), int(bip))
        return file, skin.images.get(file) or HW.dot_knob_strip(r, col, bip, B.KF)
    file = "mk_%d_%s_%d%d.png" % (r, col.strip("#"), int(bip), int(line))
    return file, skin.images.get(file) or A.knob_strip(r, col, bip, B.KF, line=line)


def kind_at(key, x, y, r=20):
    th = theme_at(x, y)
    if th and th.get("mutable"):
        return "mi_big" if r >= 28 else "mi_small"
    return (HERO.get(key, "dot")) if th else None


def vlabel(skin, x, y, w, h, key, size=16, col=CREAM, just="horizontallyCentred verticallyCentred"):
    return B.value_label(skin, x, y, w, h, key, size, tcol(col, x + w / 2, y + h / 2), just)


def knob(skin, cx, cy, r, key, col, bip=False, vw=150, size=16, line=False, inval=None):
    file, img = strip(skin, r, col, bip, line, kind_at(key, cx, cy, r))
    c = [B.knob(skin, file, img, B.KF, cx, cy, key, inval=inval),
         vlabel(skin, cx - vw / 2, cy + r + 8, vw, 24, key, size, CREAM)]
    if inval:
        c[1]["bounds"]["additionalInvalidatingHandles"] += list(inval)
    return c


def row_knob(skin, x, w, y, key, col, bip=False):
    file, img = strip(skin, 20, col, bip, False, kind_at(key, x + 48, y))
    return [B.knob(skin, file, img, B.KF, x + 48, y, key),
            vlabel(skin, x + 88, y, w - 160, 26, key, 16, CREAM, "left verticallyCentred")]


def chips(skin, prefix, key, labels, x, y, w, h, col, size=12, order=None, gap=6, radius=8):
    """A row of radio buttons for `key`, spread over w. labels are in value order; order (optional)
    gives the value shown at each position, left to right."""
    n = len(labels)
    bw = (w - gap * (n - 1)) / n
    order = order or list(range(n))
    xs = [0] * n
    for pos, v in enumerate(order):
        xs[v] = x + pos * (bw + gap)
    return B.chip_buttons(skin, prefix, key, labels, xs, y, int(bw), h, col, size=size, radius=radius)


def toggle_chip(skin, file, label, x, y, w, h, col, key, size=12):
    on = A.chip(w, h, label, True, col, size=size, radius=8)
    off = A.chip(w, h, label, False, col, size=size, radius=8)
    return B.toggle(skin, file + "_on.png", on, file + "_off.png", off, x, y, key)


def mod_x(n, i, x0=22, x1=1258, gap=18):
    w = (x1 - x0 - gap * (n - 1)) / n
    return x0 + i * (w + gap), w


# ====================================================================== MOSC
OSC_X, OSC_W = 22, 918
BLD_X, BLD_W = 958, 300
DISP = (42, 124, 878, 126)                 # Macro Osc's display box
LEDS = (52, 127, 40, 122)
NAME = (100, 134, 180, 56)
SLOTL = (100, 194, 180, 18)
WAVE = (292, 132, 360, 108)
AUXI = (668, 132, 240, 108)                # what AUX carries on this engine (in the display)
BANK_Y, BANK_H = 262, 34
BANK_X0, BANK_W, ALL_W = 42, 780, 90
KNOB_Y, KNOB_X0, KNOB_DX = 386, 166, 210
SMALL_Y = 548
FN_W, FN_H = 200, 18                       # what a knob does on this engine, under its name
ROW_Y0, ROW_DY, ROW_H = 248, 32, 28        # the builds list
REL_Y = 512


def bank_layout(n):
    gap = 6
    cw = (BANK_W - gap * (n - 1)) / n
    return [(BANK_X0 + b * (cw + gap), int(cw)) for b in range(n)]


def fn_frame(e, k, w, h):
    """What knob k (HARMONICS, TIMBRE, MORPH, TWIST) does on engine e, one line."""
    img = A.canvas(w, h)
    v = M.ENGINES[e][2][k]
    text(ImageDraw.Draw(img), (w / 2, h / 2), v.upper(), 11, "#3A3F47" if v != "-" else "#9A9EA4", "mm", 0.8, "Bold")
    return img


def aux_frame(e, w, h):
    """What AUX carries on engine e, in the display."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    v = M.ENGINES[e][3].upper()
    words, lines = v.split(), [""]
    for wd in words:
        if len(lines[-1]) + len(wd) + 1 > 20 and lines[-1]:
            lines.append(wd)
        else:
            lines[-1] = (lines[-1] + " " + wd).strip()
    for i, t in enumerate(lines[:2]):
        text(d, (12, 52 + i * 22), t, 13, CREAM if v != "-" else FAINT, "ls", 0.8, "Bold")
    return img


def knob_head(img, cx, cy, r, label, fn=False, q=None, col=CREAM, qside=False):
    """A knob's name above it (with room for its function on this engine under the name)."""
    d = ImageDraw.Draw(img)
    text(d, (cx, cy - r - (34 if fn else 16)), label, 11, DIM, "ms", 1.8)
    knob_base(img, cx, cy, r)
    d = ImageDraw.Draw(img)
    if q:
        if qside:
            qbadge(d, cx + r + 34, cy, q[0], q[1], col)
        else:
            qbadge(d, cx, cy + r + 42, q[0], q[1], col)


def mosc_bg(b=0):
    hue = M.BANKS[b][1]
    img, d = page_canvas("MOSC · MACRO OSC · ON THIS ENGINE · BUILD", "PRESS MOSC AGAIN: POLY, TRIG, ENVELOPE, OPTIONS", 0)
    d = module_bg(img, OSC_X, OSC_W, "Macro Osc", None, hue, HW.TH_MI, ("macro", "oscillator"))
    text(d, (OSC_X + 40, MOD_Y + 32), "DSP BY ÉMILIE GILLET", 9, FAINT, "ls", 1.5)
    x, y, w, h = DISP
    display_box(d, x, y, w, h)
    wx, wy, ww, wh = WAVE
    for i in range(1, 8):
        gx = wx + ww * i / 8
        d.line([(gx * S, wy * S), (gx * S, (wy + wh) * S)], fill=A.hexc("#1A1E24"), width=S)
    d.line([(wx * S, (wy + wh / 2) * S), ((wx + ww) * S, (wy + wh / 2) * S)], fill=A.hexc("#262B32"), width=S)
    text(d, (wx + 4, wy - 2), "OUT", 9, DIM, "ls", 1.5)
    text(d, (wx + 34, wy - 2), "AUX", 9, M.AUX_HUE, "ls", 1.5)
    ax, ay, aw, ah = AUXI
    d.line([((ax - 8) * S, (ay + 4) * S), ((ax - 8) * S, (ay + ah - 4) * S)], fill=A.hexc("#1E2329"), width=S)
    text(d, (ax + 12, ay + 16), "AUX", 9, M.AUX_HUE, "ls", 1.5)
    for i, lab in enumerate(["MODEL", "HARMONICS", "TIMBRE", "MORPH"]):
        knob_head(img, KNOB_X0 + i * KNOB_DX, KNOB_Y, 32, lab, True, (1, i + 1), hue)
    for i, (lab, c) in enumerate([("TWIST", hue), ("COARSE", hue), ("GRAIN D/W", A.GRN_HUE), ("REVERB", "#F2A33A")]):
        knob_head(img, KNOB_X0 + i * KNOB_DX, SMALL_Y, 20, lab, True, (2, i + 1), c, qside=True)
    d = ImageDraw.Draw(img)
    # build
    d = module_bg(img, BLD_X, BLD_W, "Build", None, BUILD_HUE, HW.TH_MI)
    display_box(d, BLD_X + 18, 124, BLD_W - 36, 90, BUILD_HUE)
    text(d, (BLD_X + 32, 144), "PLAYING", 9, FAINT, "ls", 2)
    text(d, (BLD_X + 72, 202), "SLOTS", 9, DIM, "ls", 1.2)
    text(d, (BLD_X + 170, 202), "TABLES", 9, DIM, "ls", 1.2)
    text(d, (BLD_X + 20, 238), "BUILDS", 9, FAINT, "ls", 1.5)
    text(d, (BLD_X + 24, 590), "PLAITS PALETTE · RUBATO AUDIO", 8, FAINT, "ls", 1)
    return img


def build_row_bg(w, h, playing):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    if playing:
        A.rrect(d, (0, 0, w, h), 8, fill=A.hexc(BUILD_HUE))
    else:
        A.rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), 8, fill=A.hexc("#FAFAF8"), outline=A.hexc("#BFC2C6"))
    return A.finish(img)


def no_builds_card(w, h):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    lines = ["NO BUILDS FOUND YET", "", "SAVE A CONFIGURATION IN PLAITS", "PALETTE (A .PLAITS-PALETTE.JSON),",
             "PUT IT IN A FOLDER NAMED", "PLAITS PALETTE ON ANY DRIVE,", "THEN PRESS RELOAD"]
    for i, t in enumerate(lines):
        text(d, (w / 2, 20 + i * 20), t, 9 if i else 11, CREAM if i == 0 else DIM, "ms", 1.2)
    return A.finish(img)


def build_mosc(skin):
    comps = []
    for b in range(5):
        comps.append(B.image_entry(B.save_bg(skin, "mosc_bg_%d.png" % b, mosc_bg(b)), 0, 0, W, H, inval=B.bank_vis(b)))
    nbg = len(comps)
    # the display: the slot's lights, its code, the engine's name, its waves
    x, y, w, h = LEDS
    comps.append(B.view(skin, "mosc_leds.png", A.strip(lambda s: M.slot_frame(s, w, h), B.N_MODEL, w, h), B.N_MODEL,
                        x, y, "model"))
    x, y, w, h = SLOTL
    comps.append(B.view(skin, "mosc_slot.png", A.strip(lambda s: M.slot_label_frame(s, w, h), B.N_MODEL, w, h),
                        B.N_MODEL, x, y, "model"))
    x, y, w, h = NAME
    comps.append(B.view(skin, "mosc_name.png", A.strip(lambda e: M.name_frame(e, w, h), B.NE, w, h), B.NE, x, y,
                        "mosc_engine"))
    x, y, w, h = WAVE
    nw = B.MW_T * B.MW_M
    for e in range(B.NE):
        def wf(i, e=e):
            gt, gm = M.waves().shape[1:3]
            return M.wave_frame(e, B.grid_pick(i // B.MW_M, B.MW_T, gt), B.grid_pick(i % B.MW_M, B.MW_M, gm), w, h)
        comps.append(B.view(skin, "mosc_wave_%d.png" % e, A.strip(wf, nw, w, h), nw, x, y, "mosc_wave",
                            inval=B.engine_vis(e)))
    # the display opens the slot picker
    tap = A.canvas(DISP[2], DISP[3])
    A.rrect(ImageDraw.Draw(tap), (0, 0, DISP[2], DISP[3]), 10, fill=(15, 18, 21, 6))
    comps.append(B.mpick_button(skin, "mslot_tap.png", A.finish(tap), 1, DISP[0], DISP[1]))
    # the bank row: the build's banks and Rings (the playing one lit), then ALL 40
    for n in range(1, 5):
        for i, (bx, bw) in enumerate(bank_layout(n + 1)):
            b = i if i < n else 4
            name, hue = M.BANKS[b]
            name = name.replace("BANK 4", "BANK 4")
            off = "mbank_%d_%d_off.png" % (n, i)
            on = "mbank_%d_%d_on.png" % (n, i)
            skin.image(off, HW.lighten_chip(A.chip(bw, BANK_H, name, False, hue, size=12, radius=8, dot=hue)))
            skin.image(on, A.chip(bw, BANK_H, name, True, hue, size=12, radius=8))
            comps.append(B.image_entry(off, bx, BANK_Y, bw, BANK_H, inval=B.banks_vis(n, n)))
            comps.append(B.image_entry(on, bx, BANK_Y, bw, BANK_H, inval=B.banks_vis(n, n) + B.bank_vis(b)))
            comps.append(B.bank_jump(skin, "mbank_%d_%d_tap.png" % (n, i), bw, BANK_H, b * 8, bx, BANK_Y,
                                     B.banks_vis(n, n)))
    comps.append(B.mpick_button(skin, "mbank_all.png", A.chip(ALL_W, BANK_H, "ALL 40", False, CREAM, size=12, radius=8),
                                1, BANK_X0 + BANK_W + 8, BANK_Y))
    # bank 1 in the bank's colour; bank 2
    for i, key in enumerate(["model", "harmonics", "timbre", "morph"]):
        cx = KNOB_X0 + i * KNOB_DX
        for b in range(5):
            comps += knob(skin, cx, KNOB_Y, 32, key, M.BANKS[b][1], False, 136, 15, True, inval=B.bank_vis(b))[:1]
        comps.append(vlabel(skin, cx - 68, KNOB_Y + 40, 136, 24, key, 15, CREAM))
    for i, (key, c) in enumerate([("twist", CREAM), ("coarse", CREAM), ("grn_mix", A.GRN_HUE), ("spring", "#F2A33A")]):
        comps += knob(skin, KNOB_X0 + i * KNOB_DX, SMALL_Y, 20, key, c, key == "coarse", 136, 15)
    # on this engine: what HARMONICS, TIMBRE, MORPH and TWIST do, under their names, and AUX
    for k in range(4):
        cx, cy, r_ = (KNOB_X0 + (k + 1) * KNOB_DX, KNOB_Y, 32) if k < 3 else (KNOB_X0, SMALL_Y, 20)
        comps.append(B.view(skin, "mosc_fn_%d.png" % k, A.strip(lambda e, k=k: fn_frame(e, k, FN_W, FN_H), B.NE, FN_W, FN_H),
                            B.NE, cx - FN_W / 2, cy - r_ - 28, "mosc_engine"))
    ax, ay, aw, ah = AUXI
    comps.append(B.view(skin, "mosc_aux.png", A.strip(lambda e: aux_frame(e, aw, ah), B.NE, aw, ah), B.NE, ax, ay,
                        "mosc_engine"))
    # the build: what plays, the builds found, RELOAD
    comps.append(B.view(skin, "pal_state.png", A.strip(lambda k: B.state_frame(k, 96, 20), 3, 96, 20), 3,
                        BLD_X + BLD_W - 128, 132, "pal_state"))
    comps.append(vlabel(skin, BLD_X + 30, 150, BLD_W - 60, 30, "pal_name", 17, CREAM, "left verticallyCentred"))
    comps.append(vlabel(skin, BLD_X + 30, 191, 40, 20, "pal_nslots", 13, MGREEN, "left verticallyCentred"))
    comps.append(vlabel(skin, BLD_X + 128, 191, 40, 20, "pal_tables", 13, MGREEN, "left verticallyCentred"))
    comps.append(vlabel(skin, BLD_X + BLD_W - 120, 228, 100, 16, "pal_count", 9, DIM, "right verticallyCentred"))
    rw = BLD_W - 36
    skin.image("bld_row.png", build_row_bg(rw, ROW_H, False))
    skin.image("bld_row_on.png", build_row_bg(rw, ROW_H, True))
    glass = A.canvas(rw, ROW_H)
    A.rrect(ImageDraw.Draw(glass), (0, 0, rw, ROW_H), 8, fill=(15, 18, 21, 6))
    glass_on = A.canvas(rw, ROW_H)
    A.rrect(ImageDraw.Draw(glass_on), (0, 0, rw, ROW_H), 8, fill=(236, 232, 224, 40))
    for r in range(B.NROWS):
        y = ROW_Y0 + r * ROW_DY
        row = "pal_row%d" % (r + 1)
        shown = ["RangedEnabling/1/4/5/%s" % B.P(row)]
        playing = ["IndexedEnabling/%d/9/%s" % (r, B.P("pal_playing"))]
        comps.append(B.image_entry("bld_row.png", BLD_X + 18, y, rw, ROW_H, inval=shown))
        comps.append(B.image_entry("bld_row_on.png", BLD_X + 18, y, rw, ROW_H, inval=shown + playing))
        c = vlabel(skin, BLD_X + 30, y, rw - 24, ROW_H, row, 12, CREAM, "left verticallyCentred")
        c["bounds"]["additionalInvalidatingHandles"] += shown
        comps.append(c)
        c = B.command_button(skin, "bld_tap_on.png", A.finish(glass_on), "bld_tap_off.png", A.finish(glass), r + 1,
                             BLD_X + 18, y)
        c["bounds"]["additionalInvalidatingHandles"] += shown
        comps.append(c)
    card = no_builds_card(rw, 150)
    comps.append(B.image_entry(skin.image("bld_none.png", card), BLD_X + 18, ROW_Y0 + 20, rw, 150,
                               inval=["IndexedEnabling/0/9/%s" % B.P("pal_count")]))
    comps.append(B.command_button(skin, "bld_reload_on.png", B.reload_chip(rw, 32, True), "bld_reload_off.png",
                                  B.reload_chip(rw, 32, False), 9, BLD_X + 18, REL_Y))
    # the model picker over everything (the page's own controls hide while it is open)
    for c in comps[nbg:]:
        c["bounds"]["additionalInvalidatingHandles"].append(B.MPICK_CLOSED)
    LIGHT[0] = False
    comps += B.model_picker(skin)
    LIGHT[0] = True
    q = [(OSC_X + 6, KNOB_Y - 84, OSC_W - 12, 170), (OSC_X + 6, SMALL_Y - 70, OSC_W - 12, 128)]
    tab(skin, "MOSC", 0, comps, q)


# ---- MOSC page 2: the low-pass gate, the envelope, the voice, Palette's options
LPG_X, LPG_W = 22, 420
ENV_X, ENV_W = 460, 300
VOI_X, VOI_W = 778, 200
OPT_X, OPT_W = 996, 262
LPG_DISP = (42, 124, 380, 110)


def mosc_set_bg():
    img, d = page_canvas("MOSC · LPG · ENVELOPE · VOICE · OPTIONS", "PRESS MOSC AGAIN: THE OSCILLATOR", 1)
    d = module_bg(img, LPG_X, LPG_W, "Gate", None, MGREEN, HW.TH_MI, ("low-pass", "gate"))
    x, y, w, h = LPG_DISP
    display_box(d, x, y, w, h)
    text(d, (x + 12, y + 16), "LEVEL", 9, MGREEN, "ls", 1.5)
    text(d, (x + 62, y + 16), "BRIGHTNESS", 9, M.AUX_HUE, "ls", 1.5)
    for i, lab in enumerate(["DECAY", "COLOUR", "AUX MIX", "LEVEL"]):
        knob_bg(img, LPG_X + 110 + (i % 2) * 200, 324 + (i // 2) * 146, 28, lab, MGREEN, (1, i + 1))
    d = module_bg(img, ENV_X, ENV_W, "Envelope", None, BUILD_HUE, HW.TH_MI)
    for k, (lab, sub) in enumerate([("ENV → PITCH", "FM"), ("ENV → TIMBRE", None), ("ENV → MORPH", None), ("FINE", "TUNE")]):
        row_bg(img, ENV_X, ENV_W, MOD_Y + 150 + k * 96, lab, BUILD_HUE, (2, k + 1), sub, k < 3)
    d = module_bg(img, VOI_X, VOI_W, "Voice", None, CREAM, HW.TH_MI)
    text(d, (VOI_X + VOI_W / 2, MOD_Y + 82), "POLY", 10, FAINT, "ms", 1.5)
    text(d, (VOI_X + VOI_W / 2, MOD_Y + 170), "TRIG", 10, FAINT, "ms", 1.5)
    d = module_bg(img, OPT_X, OPT_W, "Options", None, "#F5B83D", HW.TH_MI)
    row_bg(img, OPT_X, OPT_W, MOD_Y + 110, "CHORD TABLE", "#F5B83D", (3, 1), None, False)
    for i, lab in enumerate(["AUX OUT", "SUB OSC", "HOLD", "ATTENUVERTERS"]):
        text(d, (OPT_X + 20, MOD_Y + [180, 250, 350, 420][i]), lab, 9, FAINT, "ls", 1.5)
    return img


def build_mosc_set(skin):
    comps = [B.image_entry(B.save_bg(skin, "mset_bg.png", mosc_set_bg()), 0, 0, W, H)]
    x, y, w, h = LPG_DISP
    ew, eh = w - 24, h - 30
    n = B.ML_N * B.ML_N
    comps.append(B.view(skin, "mset_lpg.png", A.strip(lambda i: M.lpg_frame(i // B.ML_N, i % B.ML_N, B.ML_N, ew, eh), n,
                                                       ew, eh), n, x + 12, y + 24, "mosc_lpg"))
    for i, key in enumerate(["decay", "colour", "aux_mix", "level"]):
        comps += knob(skin, LPG_X + 110 + (i % 2) * 200, 324 + (i // 2) * 146, 28, key, MGREEN)
    for k, key in enumerate(["env_pitch", "env_timbre", "env_morph", "fine"]):
        comps += row_knob(skin, ENV_X, ENV_W, MOD_Y + 150 + k * 96, key, BUILD_HUE, True)
    comps += chips(skin, "poly", "poly", B.OPTS["poly"], VOI_X + 16, MOD_Y + 90, VOI_W - 32, 34, CREAM, 14)
    tw = (VOI_W - 38) / 2
    for i, lab in enumerate(["TRIGGER", "GATE", "VEL TRIG", "VEL GATE"]):
        on = A.chip(int(tw), 34, lab, True, CREAM, size=11, radius=8)
        off = A.chip(int(tw), 34, lab, False, CREAM, size=11, radius=8)
        comps.append(B.button(skin, "trig2_%d_on.png" % i, on, "trig2_%d_off.png" % i, off, i, 4,
                              VOI_X + 16 + (i % 2) * (tw + 6), MOD_Y + 178 + (i // 2) * 42, "trig"))
    comps += row_knob(skin, OPT_X, OPT_W, MOD_Y + 110, "chord_table", "#F5B83D")
    comps[-1] = vlabel(skin, OPT_X + 88, MOD_Y + 110, OPT_W - 150, 26, "chord_table", 12, CREAM,
                              "left verticallyCentred")
    ow = OPT_W - 36
    comps += chips(skin, "auxm", "aux_mode", ["AUX", "STEREO", "SUB"], OPT_X + 18, MOD_Y + 188, ow, 28, CREAM, 10)
    sub = ["SQ", "SQ-1", "SQ-2", "SIN", "SN-1", "SN-2"]
    sw = (ow - 12) / 3
    for i, lab in enumerate(sub):
        on = A.chip(int(sw), 28, lab, True, CREAM, size=10, radius=7)
        off = A.chip(int(sw), 28, lab, False, CREAM, size=10, radius=7)
        comps.append(B.button(skin, "subo_%d_on.png" % i, on, "subo_%d_off.png" % i, off, i, 6,
                              OPT_X + 18 + (i % 3) * (sw + 6), MOD_Y + 258 + (i // 3) * 34, "sub_osc"))
    comps += chips(skin, "hold", "hold", ["OFF", "S&H"], OPT_X + 18, MOD_Y + 358, ow, 28, CREAM, 10)
    comps += chips(skin, "atten", "atten", ["STOCK", "DRIFT", "STEP"], OPT_X + 18, MOD_Y + 428, ow, 28, CREAM, 10)
    q = [(LPG_X + 6, 254, LPG_W - 12, 330), (ENV_X + 6, MOD_Y + 108, ENV_W - 12, 380), (OPT_X + 6, MOD_Y + 76, OPT_W - 12, 72)]
    tab(skin, "MOSC", 0, comps, q, sub=1)


# ====================================================================== FLTR
F_X, F_W = 22, 470
FA_X, FA_W = 510, 362
V_X, V_W = 890, 368
F_MODE_Y, F_KNOB_Y, F_KT = 146, 258, (112, 414)
SHAPE_BOX = 124, 96
FG_KY = (288, 422)
RPL_ON_ORDER = [0, 2, 1]          # BYPASS / ECO / HQ shown, values Bypass, HQ, Eco
RPL_MODE_ORDER = [0, 4, 1, 2, 3]  # BP2, BP4, LP2, LP4, HP2 shown; values are rmode's
FGA_DESTS = [("FREQ", 0), ("RES", 1), ("DRIVE", 2), ("MIX", 4)]   # rdest's 3 (FM) left the page


def fg_knob_xy(x, k):
    return x + 96 + (k % 2) * 170, FG_KY[k // 2]


def rpl_bg():
    img, d = page_canvas("FLTR · FILTER · FG A · VCA", "MOSC  →  FLTR  →  VCA  →  GRAIN  →  REVERB")
    FH = A.FILT_HUE
    d = module_bg(img, F_X, F_W, "Filter", None, FH, HW.TH_MI, ("multi-mode", "filter"))
    text(d, (F_X + F_W / 2, F_MODE_Y - 8), "MODE", 10, FAINT, "ms", 1.5)
    for i, lab in enumerate(["FREQ", "RES", "DRIVE", "MIX"]):
        knob_bg(img, F_X + 76 + i * 106, F_KNOB_Y, 34, lab, FH, (1, i + 1))
    d = ImageDraw.Draw(img)
    d.line([((F_X + 20) * S, 344 * S), ((F_X + F_W - 20) * S, 344 * S)], fill=A.hexc("#2A2E35"), width=S)
    knob_bg(img, F_KT[0], F_KT[1], 24, "KEY TRACK", CREAM)
    d = ImageDraw.Draw(img)
    text(d, (F_X + 320, 396), "QUALITY", 10, FAINT, "ms", 1.5)
    for x, w, title, sub, hue, labels, note in (
            (FA_X, FA_W, "FG A", None, A.FGA_HUE, ["RISE", "FALL", "SLOPE", "DEPTH"], None),
            (V_X, V_W, "VCA", None, A.FGB_HUE, ["RISE", "FALL", "SLOPE", "DEPTH"], None)):
        d = module_bg(img, x, w, "Function" if x == FA_X else "VCA", sub, hue, HW.TH_MI,
                      ("generator", "A · to filter") if x == FA_X else ("FG B", "amplifier"))
        display_box(d, x + 20, SHAPE_BOX[0], w - 40, SHAPE_BOX[1])
        for k, lab in enumerate(labels):
            kx, ky = fg_knob_xy(x, k)
            knob_bg(img, kx, ky, 28, lab, hue, (2 if x == FA_X else 3, k + 1))
        d = ImageDraw.Draw(img)
        text(d, (x + w / 2, 514), "TO" if x == FA_X else "SHAPE", 10, FAINT, "ms", 1.5)
    return img


def fg_shape_view(skin, file, key, hue, x, y, w, h, sl_n=None):
    sl_n = sl_n or B.SH_SL
    ns = B.SH_RF * B.SH_FILL * sl_n

    def shape(k):
        sl = k % sl_n
        fill_i = (k // sl_n) % B.SH_FILL
        rf = k // (sl_n * B.SH_FILL)
        return A.fg_shape_frame(w, h, rf / (B.SH_RF - 1), sl / (sl_n - 1) * 2 - 1, hue,
                                fill=0.06 + 0.94 * fill_i / (B.SH_FILL - 1))
    return B.view(skin, file, A.strip(shape, ns, w, h), ns, x, y, key)


def build_riple(skin):
    comps = [B.image_entry(B.save_bg(skin, "rpl_bg.png", rpl_bg()), 0, 0, W, H)]
    FH = A.FILT_HUE
    comps += chips(skin, "rplm", "rpl_mode", A.RIPLE_MODES, F_X + 20, F_MODE_Y, F_W - 40, 32, FH, 12,
                   order=RPL_MODE_ORDER)
    for i, key in enumerate(["rpl_freq", "rpl_res", "rpl_drive", "rpl_mix"]):
        comps += knob(skin, F_X + 76 + i * 106, F_KNOB_Y, 34, key, FH, False, 104, 15)
    comps += knob(skin, F_KT[0], F_KT[1], 24, "rpl_key", CREAM, False, 110, 15)
    comps += chips(skin, "rplh_rpl_on", "rpl_on", ["BYPASS", "HQ", "ECO"], F_X + 190, 406, 260, 32, CREAM, 12,
                   order=RPL_ON_ORDER)
    for x, w, tag, hue in ((FA_X, FA_W, "rpa", A.FGA_HUE), (V_X, V_W, "rpb", A.FGB_HUE)):
        comps.append(fg_shape_view(skin, "%s_shape.png" % tag, "%s_shape" % tag, hue, x + 28, SHAPE_BOX[0] + 6,
                                   int(w - 56), SHAPE_BOX[1] - 12, B.RPL_SL))
        for k, (key, bip) in enumerate([("attack", False), ("decay", False), ("slope", True), ("depth", True)]):
            kx, ky = fg_knob_xy(x, k)
            comps += knob(skin, kx, ky, 28, "%s_%s" % (tag, key), hue, bip, 140, 15)
        comps.append(toggle_chip(skin, "%s_loop" % tag, "LOOP", x + 20, 560, 120, 28, hue, "%s_loop" % tag, 11))
    # FG A's destinations (FM left the page: its value, 3, now moves the cutoff)
    n = len(B.OPTS["rpa_dest"])
    bw = (FA_W - 40 - 18) / 4
    for i, (lab, v) in enumerate(FGA_DESTS):
        on = A.chip(int(bw), 32, lab, True, A.FGA_HUE, size=11, radius=8)
        off = A.chip(int(bw), 32, lab, False, A.FGA_HUE, size=11, radius=8)
        comps.append(B.button(skin, "rpa_d%d_on.png" % i, on, "rpa_d%d_off.png" % i, off, v, n,
                              FA_X + 20 + i * (bw + 6), 522, "rpa_dest"))
    # the VCA's shape: AD, Hold or Drone (rpl_view's values)
    cw3 = (V_W - 40 - 12) / 3   # 1.4: DRONE breathes while the VCA drones (under its chip)
    comps.append(X.drone_anim(skin, int(V_X + 20 + 2 * (cw3 + 6) - 8), 514, int(cw3 + 16), 48, A.FGB_HUE))
    comps += chips(skin, "vcash3", "rpl_view", ["AD", "HOLD", "DRONE"], V_X + 20, 522, V_W - 40, 32, A.FGB_HUE, 11)
    q = [(F_X + 6, F_KNOB_Y - 58, F_W - 12, 136), (FA_X + 6, FG_KY[0] - 54, FA_W - 12, 282),
         (V_X + 6, FG_KY[0] - 54, V_W - 12, 282)]
    tab(skin, "FLTR", 1, comps, q)


# ====================================================================== GRAIN
G_X, G_W = 22, 1236
GC = [(42, 420), (490, 370), (878, 360)]   # the three columns inside the module: x, w
GRN_QUALITY = ["HI-FI", "LO-FI", "CLEAN TAPE", "DIRTY TAPE"]
GRN_SEED = ["NOTE", "MPC CLOCK", "LATCHED"]
G_ROW0, G_ROWD = MOD_Y + 168, 96


# 1.2: laid out like the classic texture-synth panel: the four main knobs (Q1) in a row, each
# with its scatter attenuverter (Q2) under it on a dotted line; density and the mix (Q3) at right.
GK = [("TIME", 140, 280, 44), ("SIZE", 340, 300, 34), ("SHAPE", 540, 300, 34), ("PITCH", 740, 280, 44)]
G_SY, G_SR = 478, 18                  # the scatter knobs
G_RX = 862                            # the right section
G_DEN = (1060, 300, 44)
G_MIX = [("FEEDBACK", 935), ("DRY / WET", 1060), ("REVERB", 1185)]
G_MY, G_MR = 478, 22


def grn_bg():
    img, d = page_canvas("GRAIN · BEADS · GRANULAR", "MOSC  →  FLTR  →  VCA  →  GRAIN  →  REVERB")
    GH, RH, MH = A.GRN_HUE, A.GRN_RND_HUE, A.GRN_MIX_HUE
    d = module_bg(img, G_X, G_W, "Grain", None, GH, HW.TH_MI, ("texture", "granulator"))
    text(d, (42 + 195, MOD_Y + 76), "QUALITY", 10, FAINT, "ms", 1.5)
    text(d, (452 + 195, MOD_Y + 76), "SEED", 10, FAINT, "ms", 1.5)
    for k, (lab, cx, cy, r) in enumerate(GK):
        knob_bg(img, cx, cy, r, lab, GH, (1, k + 1))
        knob_head(img, cx, G_SY, G_SR, "", False, (2, k + 1), RH, qside=True)
        d = ImageDraw.Draw(img)
        HW.dotted(d, [(cx, cy + r + 58), (cx, G_SY - G_SR - 12)])
    d = ImageDraw.Draw(img)
    text(d, (42, G_SY), "SCATTER", 10, FAINT, "lm", 1.5)
    d.line([(G_RX * S, (MOD_Y + 70) * S), (G_RX * S, (MOD_Y + MOD_H - 40) * S)], fill=A.hexc("#C9CCD0"), width=S)
    cx, cy, r = G_DEN
    knob_bg(img, cx, cy, r, "DENSITY", MH, (3, 1))
    for k, (lab, mx) in enumerate(G_MIX):
        knob_bg(img, mx, G_MY, G_MR, lab, MH, (3, k + 2))
    return img


def grn_buffer_label(q):
    img = A.canvas(200, 18)
    text(ImageDraw.Draw(img), (200, 9), "BUFFER %.1f S" % B.GRN_BUFFER_S[q], 10, "#3C7F8C", "rm", 1.5)
    return A.finish(img)


def build_grain(skin):
    comps = [B.image_entry(B.save_bg(skin, "grn_bg.png", grn_bg()), 0, 0, W, H)]
    GH, RH, MH = A.GRN_HUE, A.GRN_RND_HUE, A.GRN_MIX_HUE
    comps += chips(skin, "grnq", "grn_quality", GRN_QUALITY, 42, MOD_Y + 84, 390, 32, MH, 11)
    comps += chips(skin, "grns", "grn_seed", GRN_SEED, 452, MOD_Y + 84, 390, 32, GH, 11)
    for k, ((lab, cx, cy, r), key, bip) in enumerate(zip(GK, ["grn_time", "grn_size", "grn_shape", "grn_pitch"],
                                                        [False, False, False, True])):
        comps += knob(skin, cx, cy, r, key, GH, bip, 150, 15)
        comps += knob(skin, cx, G_SY, G_SR, key + "_rnd", RH, True, 120, 13)
    x, w = G_RX + 20, 1238 - G_RX - 20
    hw = (w - 8) / 2
    comps.append(toggle_chip(skin, "grnh_grn_freeze", "FREEZE", x, MOD_Y + 84, int(hw), 32, GH, "grn_freeze", 11))
    comps.append(X.freeze_anim(skin, x, MOD_Y + 122, int(w - 210), 22, GH))   # 1.4: the frozen buffer shimmers
    comps += chips(skin, "grnh_grn_on", "grn_on", ["BYPASS", "ON"], x + hw + 8, MOD_Y + 84, hw, 32, CREAM, 11)
    for q in range(4):
        comps.append(B.image_entry(skin.image("grn_buf_%d.png" % q, grn_buffer_label(q)), x + w - 200, MOD_Y + 124,
                                   200, 18, inval=["IndexedEnabling/%d/4/%s" % (q, B.P("grn_quality"))]))
    cx, cy, r = G_DEN
    comps += knob(skin, cx, cy, r, "grn_density", MH, True, 150, 15)
    for (lab, mx), key in zip(G_MIX, ["grn_feedback", "grn_mix", "spring"]):
        comps += knob(skin, mx, G_MY, G_MR, key, MH, False, 110, 13)
    q = [(40, 200, 804, 190), (40, G_SY - 40, 804, 84), (G_RX + 8, 222, 1250 - G_RX - 8, 340)]
    tab(skin, "GRAIN", 2, comps, q)


# ====================================================================== TURING
SQ_X, SQ_W = 22, 400
T_X, T_W = 440, 282
X_X, X_W = 740, 282
DV_X, DV_W = 1040, 218
SQ_BOX = (40, 124, 364, 268)
GX0, CW = 80, 20                    # first step column and column width (16 columns)
PY0, PY1 = 156, 262                 # pitch rows
T_ROWS = [(276, 286), (292, 302), (308, 318)]
COL_Y, COL_H = 148, 176
DIST = (52, 418, 212, 56)
KEYS = (282, 436, 112, 30)
MT_ROW0, MT_ROWD = MOD_Y + 200, 82


def mrb_bg():
    img, d = page_canvas("TURING · SEQUENCE · t · X · DÉJÀ VU", "PRESS TURING AGAIN: X SLOTS", 0)
    T, X, DV = A.T_HUE, A.X_HUE, A.DV_HUE
    # 1.2: SEQUENCE, t, X and DÉJÀ VU are one silver module, four sections under one face
    d = module_bg(img, SQ_X, DV_X + DV_W - SQ_X, "", None, X, HW.TH_SILVER, HW.g_dots)
    x, y, w, h = SQ_BOX
    display_box(d, x, y, w, h)
    gx1 = GX0 + 16 * CW
    for r in range(0, 25, 4):
        yy = PY1 - (PY1 - PY0) * r / 24
        d.line([(GX0 * S, yy * S), (gx1 * S, yy * S)], fill=A.hexc("#262B32" if r % 12 == 0 else "#181C21"), width=S)
    for k in range(17):
        xx = GX0 + k * CW
        d.line([(xx * S, (PY0 - 6) * S), (xx * S, T_ROWS[-1][1] * S)], fill=A.hexc("#14171B"), width=S)
    for l in range(3):
        text(d, (x + 10, (PY0 + PY1) / 2 - 10 + l * 14), "X%d" % (l + 1), 10, A.X_HUES[l], "lm", 0, "Bold")
        ty0, ty1 = T_ROWS[l]
        text(d, (x + 10, (ty0 + ty1) / 2), "t%d" % (l + 1), 10, A.T_HUES[l], "lm", 0, "Bold")
        for k in range(16):
            cx = GX0 + k * CW + CW / 2
            A.rrect(d, (cx - CW * 0.3, (ty0 + ty1) / 2 - 1, cx + CW * 0.3, (ty0 + ty1) / 2 + 1), 1, fill=A.hexc("#1E2329"))
    display_box(d, x, 404, w, 78)
    text(d, (DIST[0], 414), "DISTRIBUTION", 9, FAINT, "ls", 1.8)
    text(d, (SQ_X + 28, 527), "CLOCK", 10, FAINT, "lm", 1.5)
    # 1.2: t, X and DÉJÀ VU are one silver module, three sections under one face
    for sx, sw, name in ((SQ_X, SQ_W, "SEQUENCE"), (T_X, T_W, "t"), (X_X, X_W, "X"), (DV_X, DV_W, "DÉJÀ VU")):
        text(d, (sx + sw / 2, MOD_Y + 32), name, 21, CREAM, "ms", 1.5, "Bold")
    for dx in ((SQ_X + SQ_W + T_X) / 2, (T_X + T_W + X_X) / 2, (X_X + X_W + DV_X) / 2):
        d.line([(dx * S, (MOD_Y + 16) * S), (dx * S, (MOD_Y + MOD_H - 36) * S)],
               fill=A.hexc(HW.TH_SILVER["tick"], 90), width=S)
    text(d, (T_X + 24, MOD_Y + 141), "RANGE", 9, FAINT, "lm", 1.5)
    for k, (lab, sub) in enumerate([("RATE", None), ("BIAS", "HOW OFTEN"), ("JITTER", None), ("GATE", "NOTE LENGTH")]):
        row_bg(img, T_X, T_W, MT_ROW0 + k * MT_ROWD, lab, T, (1, k + 1), sub, k < 3)
    for k, (lab, sub) in enumerate([("SPREAD", None), ("BIAS", "LOW TO HIGH"), ("STEPS", "SMOOTH TO SCALE"),
                                    ("RANGE", None)]):
        row_bg(img, X_X, X_W, MT_ROW0 + k * MT_ROWD, lab, X, (2, k + 1), sub, k < 3)
    knob_bg(img, DV_X + DV_W / 2, MOD_Y + 140, 30, "DÉJÀ VU", DV, (3, 1))
    knob_bg(img, DV_X + DV_W / 2, MOD_Y + 290, 30, "LENGTH", DV, (3, 2))
    d = ImageDraw.Draw(img)
    return img


def mrb_legends():
    """What plays which voice, by TURING's mode and the polyphony (in the sequence display)."""
    out = []
    lw, lh = SQ_BOX[2] - 20, 20
    arrow = "→"

    def strip(chips_):
        img = A.canvas(lw, lh)
        d = ImageDraw.Draw(img)
        widths = [B.chip_w(d, c[0]) + 6 for c in chips_]
        x = lw - sum(widths) + 6
        for lab, hue, dim in chips_:
            w = B.chip_w(d, lab)
            A.rrect(d, (x, 1, x + w, lh - 1), 9, fill=A.hexc("#14181D"), outline=A.hexc(hue) if not dim else A.LINE)
            text(d, (x + w / 2, lh / 2), lab, 9, hue if not dim else FAINT, "mm", 1)
            x += w + 6
        return A.finish(img)

    for poly, lanes in enumerate([1, 2, 3]):
        ch = [("t%d+X%d %s V%d" % (l + 1, l + 1, arrow, l + 1), A.T_HUES[l], False) for l in range(lanes)]
        if lanes == 1:
            ch = [("t1 + X1  %s  NOTES" % arrow, A.T_HUES[0], False)]
        if lanes < 3:
            ch.append(("X%s %s SLOTS" % ("2·3" if lanes == 1 else "3", arrow), DIM, True))
        out.append(("mrb_leg_n%d.png" % poly, strip(ch),
                    ["IndexedEnabling/1/3/%s" % B.P("mrb_on"), "IndexedEnabling/%d/3/%s" % (poly, B.P("poly"))]))
    out.append(("mrb_leg_mod.png", strip([("X1·X2·X3 %s X SLOTS (PAGE 2)" % arrow, CREAM, False)]),
                ["IndexedEnabling/2/3/%s" % B.P("mrb_on")]))
    out.append(("mrb_leg_off.png", strip([("OFF: KEYS PLAY AS USUAL", DIM, True)]), ["IndexedEnabling/0/3/%s" % B.P("mrb_on")]))
    return out


def build_mrbles(skin):
    comps = [B.image_entry(B.save_bg(skin, "mrb_bg.png", mrb_bg()), 0, 0, W, H)]
    T, X, DV = A.T_HUE, A.X_HUE, A.DV_HUE
    sw = 16 * CW
    comps.append(B.view(skin, "mrb_loop.png", A.strip(lambda f: A.mrb_loop_frame(sw, 14, CW, f), 257, sw, 14), 257,
                        GX0, 130, "mrb_loop"))
    for l in range(3):
        ty0, ty1 = T_ROWS[l]
        n = 26 if l else 51
        col = A.strip(lambda f, l=l, ty0=ty0, ty1=ty1: A.mrb_column_frame(
            CW, COL_H, f, PY0 - COL_Y, PY1 - COL_Y, ty0 - COL_Y, ty1 - COL_Y, l), n, CW, COL_H)
        for k in range(16):
            key = "mrb_col%d" % (k + 1) if l == 0 else "mrb_l%d_%d" % (l + 1, k + 1)
            comps.append(B.view(skin, "mrb_col.png" if l == 0 else "mrb_lane%d.png" % (l + 1), col, n,
                                GX0 + k * CW, COL_Y, key))
    comps.append(B.view(skin, "mrb_head.png", A.strip(lambda f: A.mrb_head_frame(sw, 180, CW, f), 17, sw, 180), 17,
                        GX0, 144, "mrb_head"))
    for f, img, inv in mrb_legends():
        comps.append(B.image_entry(skin.image(f, img), SQ_BOX[0] + 10, SQ_BOX[1] + SQ_BOX[3] - 28, img.width, img.height,
                                   inval=inv))
    comps.append(B.view(skin, "mrb_dist.png", A.strip(lambda f: A.mrb_dist_frame(DIST[2], DIST[3], (f // 8) / 7, (f % 8) / 7),
                                                       64, DIST[2], DIST[3]), 64, DIST[0], DIST[1], "mrb_dist"))
    for i in range(6):
        file = skin.image("mrb_keys_%d.png" % i, A.finish(A.mrb_keyboard(KEYS[2], KEYS[3], i)))
        comps.append(B.image_entry(file, KEYS[0], KEYS[1], KEYS[2], KEYS[3],
                                   inval=["IndexedEnabling/%d/6/%s" % (i, B.P("mrb_scale"))]))
    comps += chips(skin, "mrbh_mrb_clock", "mrb_clock", ["MPC", "FREE"], SQ_X + 90, 512, SQ_W - 108, 30, CREAM, 11)
    cw = T_W - 32
    modes = ["COIN", "CLUSTERS", "DRUMS", "DIVIDE", "3 STATES", "MARKOV"]
    bw = (cw - 12) / 3
    for i, lab in enumerate(modes):
        on = A.chip(int(bw), 26, lab, True, T, size=10, radius=7)
        off = A.chip(int(bw), 26, lab, False, T, size=10, radius=7)
        comps.append(B.button(skin, "mrbm_%d_on.png" % i, on, "mrbm_%d_off.png" % i, off, i, 6,
                              T_X + 16 + (i % 3) * (bw + 6), MOD_Y + 62 + (i // 3) * 32, "mrb_tmode"))
    comps += chips(skin, "mrbh_mrb_trange", "mrb_trange", ["÷4", "×1", "×4"], T_X + 80, MOD_Y + 128,
                   T_W - 96, 26, T, 10)
    for i, (lab, _) in enumerate(A.MRB_SCALES):
        on = A.chip(int(bw), 26, lab, True, X, size=10, radius=7)
        off = A.chip(int(bw), 26, lab, False, X, size=10, radius=7)
        comps.append(B.button(skin, "mrbs_%d_on.png" % i, on, "mrbs_%d_off.png" % i, off, i, 6,
                              X_X + 16 + (i % 3) * (bw + 6), MOD_Y + 62 + (i // 3) * 32, "mrb_scale"))
    for k, (key, bip) in enumerate([("mrb_rate", False), ("mrb_tbias", True), ("mrb_jitter", False), ("mrb_gate", False)]):
        comps += row_knob(skin, T_X, T_W, MT_ROW0 + k * MT_ROWD, key, T, bip)
    for k, (key, bip) in enumerate([("mrb_spread", False), ("mrb_xbias", True), ("mrb_steps", False), ("mrb_range", False)]):
        comps += row_knob(skin, X_X, X_W, MT_ROW0 + k * MT_ROWD, key, X, bip)
    comps += knob(skin, DV_X + DV_W / 2, MOD_Y + 140, 30, "mrb_dejavu", DV, False, 150, 15)
    comps += knob(skin, DV_X + DV_W / 2, MOD_Y + 290, 30, "mrb_length", DV, False, 150, 15)
    for i, (key, lab, hue) in enumerate([("mrb_dv_t", "LOCK t", T), ("mrb_dv_x", "LOCK X", X)]):
        comps.append(toggle_chip(skin, key, lab, DV_X + 16, MOD_Y + 404 + i * 54, DV_W - 32, 42, hue, key, 13))
    q = [(T_X + 6, MT_ROW0 - 34, T_W - 12, 4 * MT_ROWD - 8), (X_X + 6, MT_ROW0 - 34, X_W - 12, 4 * MT_ROWD - 8),
         (DV_X + 6, MOD_Y + 92, DV_W - 12, 296)]
    tab(skin, "TURING", 3, comps, q)


# ---- TURING page 2: the X slots
XS_SRC_Y, XS_BOX_Y, XS_KY, XS_METER_Y, XS_SHAPE_Y = MOD_Y + 64, MOD_Y + 132, MOD_Y + 286, MOD_Y + 400, MOD_Y + 470


def route_x_bg():
    img, d = page_canvas("TURING · X SLOTS", "MARBLES' X1–X3 INTO ANY DESTINATION", 1)
    for k in range(4):
        x, w = mod_x(4, k)
        hue = A.X_HUE
        d = module_bg(img, x, w, "SLOT %s" % "ABCD"[k], None, hue, HW.TH_SILVER, HW.g_dots)
        text(d, (x + 20, XS_BOX_Y - 8), "DESTINATION", 9, FAINT, "ls", 1.5)
        knob_bg(img, x + w / 2, XS_KY, 34, "DEPTH", CREAM, (1, k + 1))
        d = ImageDraw.Draw(img)
        text(d, (x + 20, XS_METER_Y - 8), "NOW", 9, FAINT, "ls", 1.5)
        text(d, (x + w / 2, XS_SHAPE_Y - 8), "SHAPE", 9, FAINT, "ms", 1.5)
    return img


def build_route_x(skin):
    comps = [B.image_entry(B.save_bg(skin, "xroute_bg.png", route_x_bg()), 0, 0, W, H)]
    for k in range(4):
        x, w = mod_x(4, k)
        src, dest, depth = B.gen_params.XSLOT_KEYS[k]
        cw = (w - 36 - 12) / 3
        for v in range(6):
            vis = ["IndexedEnabling/%d/6/%s" % (v, B.P(src))]
            for c in range(3):
                bid = 2 * c + (v & 1)
                on = A.chip(int(cw), 32, "X%d" % (c + 1), True, A.X_HUES[c], size=13, radius=8)
                off = A.chip(int(cw), 32, "X%d" % (c + 1), False, CREAM, size=13, radius=8)
                comps.append(B.xbutton(skin, "xsrc_%d_on.png" % c, on, "xsrc_%d_off.png" % c, off, bid, 6,
                                       x + 18 + c * (cw + 6), XS_SRC_Y, src, inval=vis))
            sw = (w - 36 - 6) / 2
            for c, lab in enumerate(["STEPPED", "SMOOTH"]):
                bid = 2 * (v >> 1) + c
                on = A.chip(int(sw), 30, lab, True, CREAM, size=10, radius=7)
                off = A.chip(int(sw), 30, lab, False, CREAM, size=10, radius=7)
                comps.append(B.xbutton(skin, "xshape_%d_on.png" % c, on, "xshape_%d_off.png" % c, off, bid, 6,
                                       x + 18 + c * (sw + 6), XS_SHAPE_Y, src, inval=vis))
        comps += B.picker_opener(skin, k, x + 18, XS_BOX_Y, int(w - 36), dest_key=dest, handle=B.XPICK)
        nx = len(B.OPTS[dest])
        not_notes = "RangedEnabling/0/%d/%d/%s" % (nx - 2, nx, B.P(dest))
        is_notes = "IndexedEnabling/%d/%d/%s" % (nx - 1, nx, B.P(dest))
        first = len(comps)
        comps += knob(skin, x + w / 2, XS_KY, 34, depth, CREAM, True, 150, 16)
        mw = int(w - 40)
        for l in range(3):
            vis = ["RangedEnabling/%d/%d/6/%s" % (2 * l, 2 * l + 1, B.P(src))]
            st = A.strip(lambda f, l=l: A.mrb_meter_frame(mw, 12, f, 33, A.X_HUES[l]), 33, mw, 12)
            comps.append(B.view(skin, "xmeter_%d.png" % l, st, 33, x + 20, XS_METER_Y, "mrb_x%d" % (l + 1), inval=vis))
            note = A.canvas(mw, 16)
            nd = ImageDraw.Draw(note)   # 1.3: on the silver face, a hue dot and dark ink
            nd.ellipse([0, 4 * S, 8 * S, 12 * S], fill=A.hexc(A.X_HUES[l]))
            A.text(nd, (14, 8), "X%d · STEPS WITH t%d%s" % (l + 1, l + 1, " (EVERY CLOCK)" if l == 1 else ""),
                   A.F("Bold", 9), A.hexc(FG_INK), "lm", spacing=1.2)
            comps.append(B.image_entry(skin.image("xnote_%d.png" % l, A.finish(note)), x + 20, XS_METER_Y + 22, mw, 16,
                                       inval=vis))
        for c in comps[first:]:
            c["bounds"]["additionalInvalidatingHandles"].append(not_notes)
        for l in range(3):
            card = B.notes_card(int(w - 36), l)
            comps.append(B.image_entry(skin.image("xnotes_card_%d.png" % l, card), x + 18, XS_BOX_Y + 80, card.width,
                                       card.height, inval=[is_notes, "RangedEnabling/%d/%d/6/%s" % (2 * l, 2 * l + 1, B.P(src))]))
    for c in comps[1:]:
        c["bounds"]["additionalInvalidatingHandles"].append(B.XPICK_CLOSED)
    comps += B.route_pickers(skin, xslots=True)
    q = [(22, XS_KY - 60, 1236, 150)]
    tab(skin, "TURING", 3, comps, q, sub=1)


# ====================================================================== FG
FG_ROW0, FG_ROWD = MOD_Y + 248, 74


# FG page 1: each generator, its LOOP and RETRIG, where it goes (its routing slot: FG n is
# slot n's destination box and FG n's depth into it, the same controls as on the routing
# page), and Rise, Fall, Slope, Depth on its Q-Link bank, with Clock under them.
G1_DISP = (MOD_Y + 58, 70)
G1_CHIP_Y = MOD_Y + 136
G1_BOX_Y = MOD_Y + 188
G1_ROW0, G1_ROWD = MOD_Y + 290, 50
G1_CLK_Y = MOD_Y + 476
CLOCK_LABELS = ["FREE", "÷8", "÷4", "÷3", "×1", "×2", "×3", "×4", "×8"]   # mates_core.h clock_of's nine steps


def fg_depth_key(g):
    return "fg%d_%s" % (g + 1, B.DESTS[g + 1])


FG_INK = "#141518"


def fg_bg():
    """1.2 (after Friends 1.4.0): FG modules after a classic silver function generator: RISE and
    FALL as big graphic arrows, CYCLE (loop) and RETRIG push buttons with LEDs, a LOG - EXP slope
    knob, EOR / EOC lamps over a square-wave line."""
    img, d = page_canvas("FG · FUNCTION GENERATORS", None, 0)
    th, INK, Y = HW.TH_SILVER, FG_INK, MOD_Y
    for g in range(4):
        x, w = mod_x(4, g)
        d = module_bg(img, x, w, "FG %d" % (g + 1), None, A.FG_HUES[g], th, HW.g_env)
        display_box(d, x + 16, Y + 42, w - 32, 60)
        text(d, (x + 66, Y + 145), "CYCLE", 12, INK, "lm", 3.0, "Light")
        text(d, (x + 40, Y + 386), "RETRIG", 10, INK, "mm", 2.0, "Light")
        HW.arrow_band(img, (x + 14, Y + 238), (x + w - 6, Y + 184), 15, 30, 20, "#3A3E44", "RISE", "#D7DADF", 11)
        HW.arrow_band(img, (x + w - 20, Y + 222), (x + 10, Y + 290), 15, 30, 20, "#3A3E44", "FALL", "#D7DADF", 11)
        d = ImageDraw.Draw(img)
        col = A.FG_HUES[g]
        for kx, ky in ((x + w - 58, Y + 146), (x + w - 58, Y + 278)):
            HW.knob_shadow(img, kx, ky, 25, 5, 5, 190)
        d = ImageDraw.Draw(img)
        qbadge(d, x + w - 120, Y + 162, g + 1, 1, col)
        qbadge(d, x + w - 120, Y + 308, g + 1, 2, col)
        sx, sy = x + w - 58, Y + 356
        HW.hw_arc(d, sx, sy, 32, -125, 125, INK, 1.6)
        text(d, (sx - 38, sy + 26), "LOG", 11, INK, "mm", 2.0, "Light")
        text(d, (sx + 38, sy + 26), "EXP", 11, INK, "mm", 2.0, "Light")
        HW.knob_shadow(img, sx, sy, 22, 5, 5, 190)
        d = ImageDraw.Draw(img)
        qbadge(d, sx, sy + 49, g + 1, 3, col)
        dx_, dy_ = x + 124, Y + 356
        HW.knob_shadow(img, dx_, dy_, 18, 3, 3, 170)
        HW.hw_ticks(ImageDraw.Draw(img), dx_, dy_, 18, th)
        d = ImageDraw.Draw(img)
        text(d, (dx_, dy_ - 32), "DEPTH", 11, INK, "mm", 2.5, "Light")
        qbadge(d, dx_, dy_ + 49, g + 1, 4, col)
        text(d, (x + 18, Y + 428), "TO", 11, INK, "lm", 3.0, "Light")
        for lx, lab in ((x + 52, "EOR"), (x + w / 2 + 24, "EOC")):
            d.ellipse([(lx - 8) * S, (Y + 454) * S, (lx + 8) * S, (Y + 470) * S], fill=A.hexc("#1A1C1F"))
            text(d, (lx + 14, Y + 462), lab, 11, INK, "lm", 2.5, "Light")
        sq = [(x + 18, Y + 488), (x + 34, Y + 488), (x + 34, Y + 476), (x + 70, Y + 476), (x + 70, Y + 488),
              (x + w / 2 + 6, Y + 488), (x + w / 2 + 6, Y + 476), (x + w / 2 + 42, Y + 476), (x + w / 2 + 42, Y + 488),
              (x + w - 18, Y + 488)]
        d.line([(px * S, py * S) for px, py in sq], fill=A.hexc(INK), width=2 * S, joint="curve")
    return img


def build_fg(skin):
    comps = [B.image_entry(B.save_bg(skin, "fg_bg.png", fg_bg()), 0, 0, W, H)]
    INK, Y = FG_INK, MOD_Y
    for g in range(4):
        x, w = mod_x(4, g)
        n, col = g + 1, A.FG_HUES[g]
        sw, sh = int(w - 48), 50
        comps.append(fg_shape_view(skin, "fg2_shape_%d.png" % n, "fg%d_shape" % n, col, x + 24, Y + 47, sw, sh, B.FG_SL))
        comps.append(B.view(skin, "fg2_phase_%d.png" % n,
                            A.strip(lambda k, col=col: A.fg_phase_frame(sw, sh, None if k == 0 else (k - 1) / (B.PH_N - 2), col),
                                    B.PH_N, sw, sh), B.PH_N, x + 24, Y + 47, "fg%d_phase" % n))
        comps.append(B.toggle(skin, "fg2_cyc_on.png", HW.cycle_btn(True), "fg2_cyc_off.png", HW.cycle_btn(False),
                              x + 18, Y + 112, "s%d_loop" % n))
        comps.append(B.toggle(skin, "fg2_rtg_on.png", HW.cycle_btn(True, "#FF8A00"), "fg2_rtg_off.png",
                              HW.cycle_btn(False, "#FF8A00"), x + 18, Y + 318, "s%d_retrig" % n))
        rx, ry = x + w - 58, Y + 146
        fx, fy = x + w - 58, Y + 278
        sx, sy = x + w - 58, Y + 356
        dx_, dy_ = x + 124, Y + 356
        for kx, ky, key, r_, bip in ((rx, ry, "s%d_attack" % n, 21, False), (fx, fy, "s%d_decay" % n, 21, False),
                                     (sx, sy, "s%d_slope" % n, 18, True)):
            file, im = strip(skin, r_, col, bip, False, "cream_dk")
            comps.append(B.knob(skin, file, im, B.KF, kx, ky, key))
        comps.append(B.value_label(skin, rx - 92, ry - 9, 60, 18, "s%d_attack" % n, 13, INK, "left verticallyCentred"))
        comps.append(B.value_label(skin, fx - 92, fy + 6, 60, 18, "s%d_decay" % n, 13, INK, "left verticallyCentred"))
        file, im = strip(skin, 18, col, True, False, "dot")
        comps.append(B.knob(skin, file, im, B.KF, dx_, dy_, fg_depth_key(g)))
        comps.append(B.value_label(skin, dx_ - 40, dy_ + 25, 80, 16, fg_depth_key(g), 12, INK))
        comps += B.picker_opener(skin, g, x + 44, Y + 412, int(w - 62), h=32, size=15)
        eor = A.strip(lambda k, col=col: A.led_frame(16, k in (1, 3), col), 4, 16, 16)
        eoc = A.strip(lambda k, col=col: A.led_frame(16, k in (2, 3), col), 4, 16, 16)
        comps.append(B.view(skin, "led_eor_%d.png" % n, eor, 4, x + 44, Y + 454, "fg%d_leds" % n))
        comps.append(B.view(skin, "led_eoc_%d.png" % n, eoc, 4, x + w / 2 + 16, Y + 454, "fg%d_leds" % n))
        # CLOCK: nine small buttons while CYCLE is on (only a looping generator follows the clock)
        looping = ["IndexedEnabling/1/2/%s" % B.P("s%d_loop" % n)]
        cw = w - 36
        bw = (cw - 8) / 9
        for k in range(9):
            iw = int(round(bw)) + 1
            c = B.button(skin, "fgclk2_%d_%d_%s_on.png" % (iw, k, col.strip("#")), HW.fg_clk_btn(iw, 20, CLOCK_LABELS[k], True, col),
                         "fgclk2_%d_%d_off.png" % (iw, k), HW.fg_clk_btn(iw, 20, CLOCK_LABELS[k], False, col),
                         k, 9, x + 18 + k * (bw + 1), Y + 500, "s%d_rate" % n)
            c["bounds"]["additionalInvalidatingHandles"] += looping
            comps.append(c)
        note = A.canvas(int(cw), 20)
        text(ImageDraw.Draw(note), (cw / 2, 10), "CYCLE TO CLOCK", 10, INK, "mm", 2.5, "Light")
        comps.append(B.image_entry(skin.image("fgclk2_note_%d.png" % int(cw), A.finish(note)), x + 18, Y + 500, int(cw), 20,
                                   inval=["IndexedEnabling/0/2/%s" % B.P("s%d_loop" % n)]))
    for c in comps[1:]:
        c["bounds"]["additionalInvalidatingHandles"].append(B.PICK_CLOSED)
    comps += B.route_pickers(skin)
    q = [(mod_x(4, g)[0] + 6, Y + 104, mod_x(4, g)[1] - 12, 300) for g in range(4)]
    tab(skin, "FG", 4, comps, q)


# ---- FG page 2: the routing
def route_bg():
    img, d = page_canvas("FG · ROUTING", "TAP A DESTINATION TO CHOOSE WHERE FG1–FG4 GO", 1)
    for b in range(4):
        x, w = mod_x(4, b)
        d = module_bg(img, x, w, "BANK %d" % (b + 1), None, CREAM, HW.TH_SILVER, HW.g_env)
        text(d, (x + 20, MOD_Y + 58), "DESTINATION", 9, FAINT, "ls", 1.5)
        text(d, (x + w / 2, MOD_Y + 156), "MIX", 10, FAINT, "ms", 1.5)
        for k in range(4):
            row_bg(img, x, w, FG_ROW0 + k * FG_ROWD, "FG%d" % (k + 1), A.FG_HUES[k], (b + 1, k + 1), None, k < 3)
    return img


def build_route(skin):
    comps = [B.image_entry(B.save_bg(skin, "route_bg.png", route_bg()), 0, 0, W, H)]
    dests = B.DESTS[1:5]   # the slots keep the parameter keys from when they were fixed to these
    for b in range(4):
        x, w = mod_x(4, b)
        dest = dests[b]
        comps += B.picker_opener(skin, b, x + 18, MOD_Y + 66, int(w - 36))
        comps += chips(skin, "mix", "%s_mix" % dest, ["INV", "OR", "SUM"], x + 18, MOD_Y + 164, w - 36, 30, CREAM, 11)
        for k in range(4):
            comps += row_knob(skin, x, w, FG_ROW0 + k * FG_ROWD, "fg%d_%s" % (k + 1, dest), A.FG_HUES[k], True)
    for c in comps[1:]:
        c["bounds"]["additionalInvalidatingHandles"].append(B.PICK_CLOSED)
    comps += B.route_pickers(skin)
    q = [(mod_x(4, g)[0] + 4, FG_ROW0 - 34, mod_x(4, g)[1] - 8, 4 * FG_ROWD - 4) for g in range(4)]
    tab(skin, "FG", 4, comps, q, sub=1)


# ====================================================================== SIGNS
# Eight sines 45 degrees apart at one rate and one depth, each lane to any of ROUTE's
# destinations (from ModConcepts Friends). Two modules: SIGNS (the sines, sync, Rate, Depth
# and the Lane / Lane Amt pair) and DESTINATIONS (the eight lanes, each opening the
# destination picker, and RANDOM).
SIGNS_C = "#3DD6C6"
LANE_COLS = ["#4FD1C5", "#5AB0FF", "#8C9BFF", "#C9A0FF", "#FF6FB5", "#FF7A59", "#F5C542", "#A8E05F"]
SG_X, SG_W = 22, 396
DS_X = SG_X + SG_W + 18
DS_W = 1258 - DS_X
SG_DISP = (42, 124, 356, 96)
SG_SYNC_Y = 236
SG_KX = (SG_X + 99, SG_X + 297)
SG_KY = (322, 464)
SG_ROW_Y = 580   # LANE and LANE AMT: touch only (the destination cards pick the lane too)
LN_CW = (DS_W - 60) / 2
LN_Y0, LN_DY, LN_H = MOD_Y + 90, 64, 56
RND_W, RND_H = 420, 122
BOX_W, BOX_H, BOX_Y = 780, 150, MOD_Y + 352
LPICK = "Local/9/lanePick"
LPICK_CLOSED = "IndexedEnabling/0/9/" + LPICK


def lane_xy(i):
    c, r = divmod(i, 4)
    return DS_X + 20 + c * (LN_CW + 20), LN_Y0 + r * LN_DY


def signs_bg():
    img, d = page_canvas("LFO-8", None, None)
    d = module_bg(img, SG_X, SG_W, "LFO-8", None, SIGNS_C, HW.TH_SILVER, HW.g_wave)
    x, y, w, h = SG_DISP
    display_box(d, x, y, w, h)
    text(d, (SG_X + 24, SG_SYNC_Y + 20), "SYNC", 10, FAINT, "ls", 1.5)
    for i, (lab, col, q) in enumerate([("RATE", SIGNS_C, (1, 1)), ("DEPTH", SIGNS_C, (1, 2)),
                                       ("SHAPE", SIGNS_C, (1, 3)), ("SPREAD", SIGNS_C, (1, 4))]):
        knob_bg(img, SG_KX[i % 2], SG_KY[i // 2], 30, lab, col, q)
    d = ImageDraw.Draw(img)
    d.line([((SG_X + 20) * S, (SG_ROW_Y - 32) * S), ((SG_X + SG_W - 20) * S, (SG_ROW_Y - 32) * S)],
           fill=A.hexc("#20242A", 60), width=S)
    for i, lab in enumerate(["LANE", "LANE AMT"]):
        kx = SG_X + 10 + i * 190
        knob_base(img, kx + 48, SG_ROW_Y, 20)
        d = ImageDraw.Draw(img)
        text(d, (kx + 88, SG_ROW_Y - 12), lab, 10, DIM, "ls", 1.8)
    d = module_bg(img, DS_X, DS_W, "DESTINATIONS", None, SIGNS_C, HW.TH_SILVER, HW.g_loop)
    for c in range(2):
        x0, _ = lane_xy(c * 4)
        text(d, (x0, LN_Y0 - 10), "Q%d · LANES %d–%d" % (c + 2, c * 4 + 1, c * 4 + 4), 10, FAINT, "ls", 2.0, "Bold")
    for i in range(8):
        lx, ly = lane_xy(i)
        DARKS.append((lx, ly, lx + LN_CW, ly + LN_H))
        A.rrect(d, (lx, ly, lx + LN_CW, ly + LN_H), 10, fill=A.hexc(CARD_FILL), outline=A.hexc(CARD_LINE))
        d.ellipse([(lx + 12) * S, (ly + 16) * S, (lx + 36) * S, (ly + 40) * S], fill=A.hexc(LANE_COLS[i]))
        text(d, (lx + 24, ly + 28), str(i + 1), 12, "#0B0D10", "mm", 0, "Bold")
    # the dice box: RANDOM, and how many lanes it deals (the first N; the rest keep theirs)
    bx0 = DS_X + (DS_W - BOX_W) / 2
    DARKS.append((bx0, BOX_Y, bx0 + BOX_W, BOX_Y + BOX_H))
    A.rrect(d, (bx0, BOX_Y, bx0 + BOX_W, BOX_Y + BOX_H), 14, fill=A.hexc(CARD_FILL), outline=A.hexc(SIGNS_C, 120))
    text(d, (bx0 + 14 + RND_W + 20, BOX_Y + 32), "LANES", 10, FAINT, "ls", 1.8, "Bold")
    return img


LF_SH, LF_SP, LF_POS, SG_LANE_N = 9, 5, 32, 33   # mates_core.h display_signs_wave / _scope / display_sg_lane


def lfo_wave(ph, sh):
    """mates_core.h lfo_wave(): sine > triangle > saw > square, all rising through zero at phase 0."""
    ph -= math.floor(ph)
    si = math.sin(2 * math.pi * ph)
    tr = 4 * ph if ph < 0.25 else (2 - 4 * ph if ph < 0.75 else 4 * ph - 4)
    sw = 2 * ((ph + 0.5) % 1.0) - 1
    sq = 1.0 if ph < 0.5 else -1.0
    if sh < 1 / 3:
        a, b, t = si, tr, sh * 3
    elif sh < 2 / 3:
        a, b, t = tr, sw, sh * 3 - 1
    else:
        a, b, t = sw, sq, min(1.0, sh * 3 - 2)
    return a + (b - a) * t


def lfo_wave_frame(i):
    """The eight lanes as they are (SHAPE x SPREAD), one cycle wide, lane 1 bold on top."""
    x, y, w, h = SG_DISP
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    sh = (i // LF_SP) / (LF_SH - 1)
    sp = (i % LF_SP) / (LF_SP - 1) / 8
    for l in reversed(range(8)):
        pts = []
        for k in range(241):
            t = k / 240
            pts.append(((10 + (w - 20) * t) * S, (h / 2 - (h / 2 - 12) * lfo_wave(t + l * sp, sh)) * S))
        d.line(pts, fill=A.hexc(LANE_COLS[l])[:3] + ((255,) if l == 0 else (170,)),
               width=int((2.6 if l == 0 else 1.4) * S), joint="curve")
    return img


def lfo_now_frame(i):
    """Where lane 1 is in its cycle (frame 0: none, too fast to follow): it crosses each lane at its value now."""
    x, y, w, h = SG_DISP
    img = A.canvas(w, h)
    if i == 0:
        return img
    d = ImageDraw.Draw(img)
    xx = 10 + (w - 20) * (i - 0.5) / LF_POS
    d.line([(xx * S, 6 * S), (xx * S, (h - 6) * S)], fill=(255, 255, 255, 160), width=int(1.4 * S))
    d.polygon([((xx - 5) * S, 3 * S), ((xx + 5) * S, 3 * S), (xx * S, 9 * S)], fill=(255, 255, 255, 220))
    return img


def sg_lane_frame(k, col, w=8, h=36):
    """A lane's value now, -1 at the bottom to +1 at the top, filled from the centre."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0, 0, w, h), 3, fill=A.hexc("#0B0D10"))
    d.line([(1 * S, h / 2 * S), ((w - 1) * S, h / 2 * S)], fill=(255, 255, 255, 50), width=S)
    if k:
        v = (k - 1) / (SG_LANE_N - 2) * 2 - 1
        yv = h / 2 - v * (h / 2 - 2)
        A.rrect(d, (1.5, min(yv, h / 2), w - 1.5, max(yv, h / 2)), 1.5, fill=A.hexc(col))
    return img


def random_button(w, h, on):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    ink = A.hexc("#0B0D10") if on else A.hexc(SIGNS_C)
    A.rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), 12, fill=A.hexc(SIGNS_C if on else DISPLAY_FILL), outline=A.hexc(SIGNS_C), width=1.5)
    x0 = (w - 370) / 2
    cx, cy, r = x0 + 40, h / 2, 30
    A.rrect(d, (cx - r, cy - r, cx + r, cy + r), 10, outline=ink, width=3)
    for px, py in ((-13, -13), (13, -13), (0, 0), (-13, 13), (13, 13)):
        d.ellipse([(cx + px - 5) * S, (cy + py - 5) * S, (cx + px + 5) * S, (cy + py + 5) * S], fill=ink)
    text(d, (x0 + 100, h / 2 - 10), "RANDOM", 28, ink, "lm", 4.0, "Bold")
    A.text(d, (x0 + 102, h / 2 + 22), "DEAL NEW DESTINATIONS", A.F("SemiBold", 11), A.hexc("#0B0D10" if on else DIM), "lm", spacing=1.6)
    return A.finish(img)


def lane_ring(w, h, col):
    img = A.canvas(w, h)
    A.rrect(ImageDraw.Draw(img), (1, 1, w - 1, h - 1), 10, outline=A.hexc(col), width=2.5)
    return A.finish(img)


def lane_button(skin, file, img, bid, x, y, inval=None):
    """A button that sets the lane picker's UI-only value to bid (0 closed, 1-8 the lane)."""
    skin.image(file, img)
    w, h = img.size
    key = skin.define("llk_%d_%s" % (bid, file), [B.entry("Button", "Button", {
        "version": 2, "onImage": file, "offImage": file, "buttonId": bid, "numButtonsInGroup": 9,
        "handleName": "Data", "gestureBehaviour": "Instant"}, 0, 0, w, h)])
    return B.custom(key, file, x, y, w, h, LPICK, inval=inval)


def lane_picker_bg():
    from PIL import ImageFilter
    img = A.canvas(W, H, A.BG)
    img.alpha_composite(signs_bg().filter(ImageFilter.GaussianBlur(4 * S)))
    img.alpha_composite(Image.new("RGBA", img.size, (6, 7, 9, 205)))
    d = ImageDraw.Draw(img)
    A.rrect(d, (20, 14, 1260, 614), 18, fill=A.hexc("#14171B"), outline=A.hexc("#3A404A"))
    d.line([(40 * S, 72 * S), (1240 * S, 72 * S)], fill=A.hexc("#262B33"), width=S)
    cells, heads = B.picker_layout()
    for gname, hue, x in heads:
        text(d, (x + 2, 92), gname, 12, hue, "lm", 2.5)
    for o, x, y, w, lab, hue, rowlab in cells:
        if rowlab:
            text(d, (x + 2, y - 12), rowlab, 10, hue, "lm", 1, "Bold")
    text(d, (40, 598), "TAP A DESTINATION TO SEND THE LANE THERE  ·  DONE CLOSES", 10, FAINT, "lm", 1, "Regular")
    return img


def lane_pickers(skin):
    comps = []
    cells, _ = B.picker_layout()
    n = len(B.OPTS["lane1_dest"])
    bgf = "lane_pick_bg.png"
    B.save_bg(skin, bgf, lane_picker_bg())
    for k in range(8):
        key = "lane%d_dest" % (k + 1)
        inv = ["IndexedEnabling/%d/9/%s" % (k + 1, LPICK)]
        comps.append(B.overlay_backdrop(skin, bgf, inv))
        t = A.canvas(400, 30)
        tw = ImageDraw.Draw(t)
        text(tw, (4, 15), "LFO-8 · LANE %d DESTINATION" % (k + 1), 15, LANE_COLS[k], "lm", 2.5)
        comps.append(B.image_entry(skin.image("lane_pick_title_%d.png" % (k + 1), A.finish(t)), 40, 29, 400, 30, inval=inv))
        c = B.value_label(skin, 450, 30, 560, 28, key, 14, DIM, "left verticallyCentred")
        c["bounds"]["additionalInvalidatingHandles"] += inv
        comps.append(c)
        on = A.chip(96, 36, "OFF", True, CREAM, size=12, radius=8)
        off = A.chip(96, 36, "OFF", False, CREAM, size=12, radius=8)
        c = B.button(skin, "lpk_off_on.png", on, "lpk_off_off.png", off, 0, n, 1028, 26, key)
        c["bounds"]["additionalInvalidatingHandles"] += inv
        comps.append(c)
        comps.append(lane_button(skin, "lpk_done.png", A.chip(104, 36, "DONE", True, CREAM, size=13, radius=8), 0,
                                 1136, 26, inval=inv))
        for o, x, y, w, lab, hue, _ in cells:
            on = A.chip(w, B.PICK_BH, lab.upper(), True, hue, size=11 if w < 100 else 12, radius=7)
            off = A.chip(w, B.PICK_BH, lab.upper(), False, hue, size=11 if w < 100 else 12, radius=7)
            c = B.button(skin, "lpk_%d_on.png" % o, on, "lpk_%d_off.png" % o, off, o, n, x, y, key)
            c["bounds"]["additionalInvalidatingHandles"] += inv
            comps.append(c)
    return comps


def build_signs(skin):
    comps = [B.image_entry(B.save_bg(skin, "signs_bg.png", signs_bg()), 0, 0, W, H)]
    first = len(comps)
    x, y, w, h = SG_DISP
    comps.append(B.view(skin, "lfo_wave.png", A.strip(lfo_wave_frame, LF_SH * LF_SP, w, h), LF_SH * LF_SP, x, y,
                        "signs_wave"))
    comps.append(B.view(skin, "lfo_now.png", A.strip(lfo_now_frame, LF_POS + 1, w, h), LF_POS + 1, x, y,
                        "signs_scope"))
    comps += chips(skin, "ssync", "signs_sync", ["FREE", "MPC"], SG_X + 90, SG_SYNC_Y, SG_W - 112, 30,
                   CREAM, 11)
    for i, (key, col, bip) in enumerate([("signs_rate", SIGNS_C, False), ("signs_depth", SIGNS_C, False),
                                         ("rpl_fm", SIGNS_C, False), ("pal_slots", SIGNS_C, False)]):
        comps += knob(skin, SG_KX[i % 2], SG_KY[i // 2], 30, key, col, bip, 170, 15)
    for i, (key, bip) in enumerate([("lane_sel", False), ("lane_amt", True)]):
        kx = SG_X + 10 + i * 190
        file, img = strip(skin, 20, CREAM, bip, False, kind_at(key, kx + 48, SG_ROW_Y))
        comps.append(B.knob(skin, file, img, B.KF, kx + 48, SG_ROW_Y, key))
        comps.append(vlabel(skin, kx + 88, SG_ROW_Y - 2, 100, 20, key, 14, CREAM, "left verticallyCentred"))
    lw = int(LN_CW)
    for i in range(8):
        lx, ly = lane_xy(i)
        sel = ["IndexedEnabling/%d/8/%s" % (i, B.P("lane_sel"))]
        comps.append(B.image_entry(skin.image("lane_ring_%d.png" % i, lane_ring(lw, LN_H, LANE_COLS[i])), lx, ly, lw, LN_H,
                                   inval=sel))
        comps.append(vlabel(skin, lx + 48, ly + 6, lw - 122, 16, "lane%d_amt" % (i + 1), 11, DIM, "left verticallyCentred"))
        comps.append(vlabel(skin, lx + 48, ly + 22, lw - 122, 28, "lane%d_dest" % (i + 1), 17, CREAM,
                                   "left verticallyCentred"))
        comps.append(B.view(skin, "sg_lane_%d.png" % i,
                            A.strip(lambda k, c=LANE_COLS[i]: sg_lane_frame(k, c), SG_LANE_N, 8, 36), SG_LANE_N,
                            lx + lw - 62, ly + 10, "sg_lane%d" % (i + 1)))
        comps.append(lane_button(skin, "lane_box_%d.png" % lw, B.picker_box(lw, LN_H), i + 1, lx, ly))
    bx0 = DS_X + (DS_W - BOX_W) / 2
    comps.append(B.toggle(skin, "srand_on.png", random_button(RND_W, RND_H, True), "srand_off.png",
                          random_button(RND_W, RND_H, False), bx0 + 14, BOX_Y + 14, "signs_random"))
    lx0 = bx0 + 14 + RND_W + 20
    cwid = (bx0 + BOX_W - 14 - lx0 - 18) / 4
    for k in range(8):
        iw = int(round(cwid))
        on = A.chip(iw, 42, str(k + 1), True, SIGNS_C, size=12, radius=8)
        off = A.chip(iw, 42, str(k + 1), False, SIGNS_C, size=12, radius=8)
        comps.append(B.button(skin, "rlanes_%d_on.png" % k, on, "rlanes_%d_off.png" % k, off, k, 8,
                              lx0 + (k % 4) * (cwid + 6), BOX_Y + 44 + (k // 4) * 50, "signs_rand_n"))
    for c in comps[first:]:
        c["bounds"]["additionalInvalidatingHandles"].append(LPICK_CLOSED)
    comps += lane_pickers(skin)
    q = [(SG_X + 6, SG_KY[0] - 58, SG_W - 12, 278), (DS_X + 12, LN_Y0 - 22, lw + 16, 4 * LN_DY + 8),
         (DS_X + 32 + lw, LN_Y0 - 22, lw + 16, 4 * LN_DY + 8)]
    tab(skin, "LFO-8", 5, comps, q)
