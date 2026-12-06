#!/usr/bin/env python3
"""Build Mates' MPC skin: Plugin Skins/TUI.json, Q-Links.json and every image, into ../skins/.

Mates is Tings with Plaits (playing a Plaits Palette build) as its sound source, so every
page but the first is Tings'. Six function keys (MOSC, FLTR, GRAIN, ROUTE, TURING, FG),
MOSC with a second page:
  MOSC  Plaits: the slot's lights in its bank's colour, the engine's name, its OUT and AUX
         waveforms at the current timbre and morph, what each knob does on this engine, the
         bank row (any bank opens the model picker of the build's slots), and two Q-Link
         banks (Model, Harmonics, Timbre, Morph; Twist, Coarse, Grain D/W, Reverb).
         Press MOSC again for its settings: the low-pass gate, the envelope amounts, and
         Palette's options menu (aux output, suboscillator, hold, attenuverters, chord table).
  FG     the four function generators side by side, one Q-Link bank each
         (Rise, Fall, Slope, Clock), with shape, playhead and EOR / EOC lights.
  ROUTE  one block per destination, one Q-Link bank each: FG1-FG4 depth into it,
         and its mix (Inverse / Or / Sum). Each block's destination is a big box that opens
         a picker of every Q-Link knob on every page (by default Harmonics, Timbre, Morph, Twist).
  TURING Marbles' random engine playing Mates: the last 16 steps (pitch marbles over
         triggers, the deja vu loop), the pitch distribution and scale, and three Q-Link
         banks as rows (t: triggers; X: pitch; deja vu).
  FLTR   the Ripples-style filter after the oscillator: its response curve, the span its
         generators sweep, the signal chain, mode buttons, and three Q-Link banks as rows
         (the filter; FG A; FG B), each FG with its shape, LOOP and destination.
  GRAIN  Beads' granular processor after the filter: the grain cloud over the buffer (where
         the grains read, how far they scatter in time and pitch, how long they are), seed
         and quality buttons, and three Q-Link banks as rows (grains; their randomness; mix).

The pictures are film strips bound to parameters. Some are bound to the knobs themselves;
others to display-only parameters the plugin computes (gen_params.py DISPLAY and PAL_DISPLAY,
Mates.cpp writeDisplays). Their frame layouts must match mates_core.h (MW_*, ML_N, SH_*, PH_N,
RG_N, OUT_N) and the engine order of src/palette/palette_config.h (mosc2_art.ENGINES). The MPC
draws images at their own size, so every component's bounds equal its image.

Run from anywhere:  python3 design/build_skin.py   (needs Pillow and numpy)
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import gen_params  # noqa: E402
import skin_art as A  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

OUT = os.path.join(ROOT, "skins")
W, H = 1280, 628
PIDX = {p[0]: i for i, p in enumerate(gen_params.PARAMS)}
OPTS = {p[0]: gen_params.OPTS[p[3]] for p in gen_params.PARAMS if p[2] == "opt"}

# Film-strip layouts: must match tings_core.h
RV_POS, RV_BRI, RV_DAMP = 6, 4, 3
RS_ST, RS_POS, RS_BRI = 3, 5, 4
SH_RF, SH_FILL, SH_SL = 5, 3, 3
PH_N, RG_N, OUT_N = 33, 9, 34
MAX_STRIP_H = 12288  # tallest film strip the MPC draws reliably

DESTS = ["frequency", "structure", "brightness", "damping", "position"]


def P(key):
    return "Parameter %d" % PIDX[key]


# ============================================================ JSON building blocks
class Skin:
    def __init__(self):
        self.defs = {}
        self.images = {}   # file name -> PIL image
        self.tabs = []

    # ---- assets
    def image(self, name, img):
        if name in self.images:
            return name
        if img.height > MAX_STRIP_H:
            raise SystemExit("build_skin: %s is %d px tall; the MPC limit is %d" % (name, img.height, MAX_STRIP_H))
        self.images[name] = img
        return name

    # ---- definitions
    def define(self, key, children, actions=(), ignore=False, bg="0"):
        if key not in self.defs:
            self.defs[key] = {
                "version": 4, "actions": list(actions),
                "backgroundData": {"version": 1, "focussed": {"version": 1, "colour": bg, "image": ""},
                                   "unfocussed": {"version": 1, "colour": bg, "image": ""}},
                "ignoreMousePresses": ignore, "disableCoarseDataWheel": False, "repeats": 1,
                "hideQLinkBounds": False, "componentsData": list(children)}
        return key


def action(on, handler, handle="Data", data=""):
    return {"version": 2, "onAction": on, "handler": handler, "handleName": handle, "additionalData": data,
            "handle remapping": {"version": 1, "map": []}}


def bounds(x, y, w, h, focus="No", when="Always", show="Show", inval=None):
    return {"version": 2, "acceptsHWFocus": focus, "showWhenDataModelInvalid": show, "whenVisible": when,
            "boundsType": "Absolute", "bounds": "%g %g %g %g" % (x, y, w, h),
            "additionalInvalidatingHandles": list(inval or [])}


def entry(type_, name, data, x, y, w, h, remap=None, **bkw):
    return {"version": 2,
            "componentData": {"version": 1, "name": name, "type": type_, "data": data},
            "handle remapping": {"version": 1, "map": [{"key": k, "value": v} for k, v in (remap or {}).items()]},
            "bounds": bounds(x, y, w, h, **bkw)}


def custom(def_key, name, x, y, w, h, handle=None, **bkw):
    return entry(def_key, name, {"version": 1, "handleName": "Data"}, x, y, w, h,
                 remap={"Data": handle} if handle else None, **bkw)


def overlay_backdrop(skin, file, inval):
    """A pop-up's full-screen backdrop. While it shows, the MPC hides its Q-Link frame (the white
    box around the active bank), which would otherwise sit on top of the pop-up."""
    key = "ov_" + file
    skin.define(key, [image_entry(file, 0, 0, W, H)], ignore=True)
    skin.defs[key]["hideQLinkBounds"] = True
    return custom(key, file + " backdrop", 0, 0, W, H, inval=inval)


def focus_child(w, h):
    return entry("Focus", "Focus", {"version": 1, "backgroundColour": "00000000", "outlineColour": "00000000",
                                     "backgroundInset": 2.0, "outlineThickness": 0.0}, 0, 0, w, h, when="WhenFocussed")


def filmstrip_child(file, frames, w, h):
    return entry("Knob", "Strip", {"version": 5, "knobType": "FilmStrip", "filmStrip": file, "numFrames": frames,
                                    "invert": False, "dragOrientation": "Vertical", "handleName": "Data"}, 0, 0, w, h)


def image_entry(file, x, y, w, h, inval=None):
    return entry("Image", file, {"version": 2, "imageType": "Regular", "colour": "0", "image": file},
                 x, y, w, h, inval=inval)


# ---- reusable components
def grid_pick(k, bins, grid):
    """Bin k of `bins` (the plugin's) to the nearest of `grid` rendered settings; one bin is the middle."""
    return (grid - 1) // 2 if bins <= 1 else int(round(k * (grid - 1) / (bins - 1)))


def knob(skin, file, img, frames, cx, cy, param, inval=None):
    """A touch knob: drag it, touch it to bank the Q-Links to it, double-tap for the big editor."""
    skin.image(file, img)
    size = img.width
    frames = img.height // size   # the strip's own frame count (square frames)
    key = skin.define("kn_" + file, [focus_child(size, size), filmstrip_child(file, frames, size, size)],
                      actions=[action("Mouse Down", "Q-Link"),
                               action("Double Click", "Show Overlay", "", "knob overlay"),
                               action("Enter Pressed", "Show Overlay", "", "knob overlay")])
    return custom(key, param, cx - size / 2, cy - size / 2, size, size, P(param), focus="Yes", inval=inval)


def view(skin, file, img, frames, x, y, param, inval=None):
    """A picture that follows a parameter and ignores touches."""
    skin.image(file, img)
    w, h = img.width, img.height // frames
    key = skin.define("vw_" + file, [filmstrip_child(file, frames, w, h)], ignore=True)
    return custom(key, param, x, y, w, h, P(param), inval=inval)


def button(skin, on_file, on_img, off_file, off_img, bid, n, x, y, param):
    skin.image(on_file, on_img)
    skin.image(off_file, off_img)
    w, h = on_img.size
    key = skin.define("bt_" + on_file, [entry("Button", "Button", {
        "version": 2, "onImage": on_file, "offImage": off_file, "buttonId": bid, "numButtonsInGroup": n,
        "handleName": "Data", "gestureBehaviour": "Instant"}, 0, 0, w, h)],
        actions=[action("Mouse Down", "Q-Link")])
    return custom(key, param, x, y, w, h, P(param))


def toggle(skin, on_file, on_img, off_file, off_img, x, y, param):
    skin.image(on_file, on_img)
    skin.image(off_file, off_img)
    w, h = on_img.size
    key = skin.define("tg_" + on_file, [focus_child(w, h), entry("Button", "Button", {
        "version": 2, "onImage": on_file, "offImage": off_file, "buttonId": 1, "numButtonsInGroup": 1,
        "handleName": "Data", "gestureBehaviour": "Instant"}, 0, 0, w, h)],
        actions=[action("Mouse Down", "Q-Link"), action("Enter Pressed", "Toggle Switch")])
    return custom(key, param, x, y, w, h, P(param), focus="Yes")


def value_label(skin, x, y, w, h, param, size=16, colour=A.CREAM, just="horizontallyCentred verticallyCentred"):
    key = "lb_%dx%d_%g_%s_%s" % (w, h, size, colour.strip("#"), just.split()[0])
    skin.define(key, [entry("Label", "Value", {
        "version": 1, "textStyle": {"version": 1, "font": {"version": 1, "name": "Titillium Web", "style": "SemiBold",
                                                            "height": float(size)},
                                    "colour": A.argb(colour), "justification": just, "case": "Original"},
        "type": "Value", "handleName": "Data"}, 0, 0, w, h)], ignore=True)
    return custom(key, param + " value", x, y, w, h, P(param))


def chip_buttons(skin, prefix, param, labels, xs, y, w, h, on_fill, size=13, dots=None, radius=10):
    out = []
    for i, lab in enumerate(labels):
        on = A.chip(w, h, lab, True, on_fill if isinstance(on_fill, str) else on_fill[i], size=size, radius=radius)
        off = A.chip(w, h, lab, False, A.CREAM, size=size, dot=dots[i] if dots else None, radius=radius)
        out.append(button(skin, "%s_%d_on.png" % (prefix, i), on, "%s_%d_off.png" % (prefix, i), off,
                          i, len(labels), xs[i], y, param))
    return out


def save_bg(skin, name, img):
    return skin.image(name, A.finish(img).convert("RGB"))


_MARK = None


def brand_mark(img, x, cy, size):
    """ModConcepts' mark (brand/modconcepts-mark-96.png, made by brand/make_brand.py) at x, centred on cy."""
    global _MARK
    if _MARK is None:
        _MARK = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "brand",
                                        "modconcepts-mark-96.png")).convert("RGBA")
    m = _MARK.resize((size * A.S, size * A.S), Image.LANCZOS)
    img.alpha_composite(m, (int(x * A.S), int((cy - size / 2) * A.S)))


def header(img, d):
    A.text(d, (28, 30), "MATES", A.F("Bold", 26), A.INK, "lm", spacing=6)
    brand_mark(img, 150, 30, 24)
    A.text(d, (176, 32), "MODCONCEPTS", A.F("Light", 14), A.INK_DIM, "lm", spacing=1.5)


def panel(d, box, accent=None, r=14):
    A.rrect(d, box, r, fill=A.PANEL, outline=A.LINE)
    if accent:
        A.rrect(d, (box[0] + 16, box[1], box[0] + 70, box[1] + 3), 1, fill=A.hexc(accent))


def tab(skin, name, fn_key, comps, qbounds, sub=0):
    key = skin.define("TINGS|" + name + ("|%d" % sub if sub else ""), comps, bg=A.argb(A.BG_HEX))
    skin.tabs.append({"version": 3, "tabName": name, "fnKeyIndex": fn_key, "fnKeySubIndex": sub,
                      "qlinkBoundsData": ["%g %g %g %g" % b for b in qbounds], "componentName": key,
                      "initialSize": "0 0 %d %d" % (W, H), "scale": 1.0})


def columns(n=4, x0=24, total=1232, gap=10):
    pw = (total - gap * (n - 1)) / n
    return [(x0 + i * (pw + gap), pw) for i in range(n)]


# ============================================================ MOSC
# Plaits playing a Plaits Palette build. The engine in each slot is only known when the plugin
# runs, so the pictures that depend on it are strips the plugin chooses (mosc_engine and the
# slotN_engine values); the ones that depend on the slot follow the Model knob itself.
import mosc2_art as M  # noqa: E402

MOSC_HERO = (24, 64, 744, 280)
MOSC_LEDS = (40, 80, 40, 140)       # the slot's lights: x, y, w, h
MOSC_NAME = (90, 78, 176, 80)       # the engine's name
MOSC_SLOT = (90, 200, 176, 20)      # 'SLOT G1 · GREEN'
MOSC_WAVE = (262, 84, 470, 174)     # waveform strips
MOSC_INFO = (754, 64, 1256, 280)    # 'on this engine'
MOSC_INFO_IN = (770, 72, 470, 200)  # its strip
MW_T, MW_M, ML_N = 2, 1, 6          # must match mates_core.h
N_SLOTS = gen_params.MAX_SLOTS       # a build's slots
N_MODEL = gen_params.ALL_SLOTS       # the Model knob's values: the build's, then the Rings bank
RINGS_SLOT, RINGS_COUNT = gen_params.RINGS_SLOT, gen_params.RINGS_COUNT
RINGS_E = M.N_ENGINES - RINGS_COUNT  # the first Rings engine
NE = M.N_ENGINES
MPICK = "Local/2/modelPick"         # the model picker: 0 closed, 1 open
MPICK_CLOSED = "IndexedEnabling/0/2/" + MPICK
MPICK_OPEN = "IndexedEnabling/1/2/" + MPICK


def bank_vis(b):
    """While the Model knob is in bank b."""
    return ["RangedEnabling/%d/%d/%d/%s" % (8 * b, 8 * b + 7, N_MODEL, P("model"))]


def banks_vis(lo, hi):
    """While the build has lo..hi banks (pal_slots: banks / 4)."""
    return ["RangedEnabling/%d/%d/5/%s" % (lo, hi, P("pal_slots"))]


def engine_vis(e):
    return ["IndexedEnabling/%d/%d/%s" % (e, NE, P("mosc_engine"))]


def header_mates(img, d):
    A.text(d, (28, 30), "MATES", A.F("Bold", 26), A.INK, "lm", spacing=6)
    brand_mark(img, 150, 30, 24)
    A.text(d, (176, 32), "MODCONCEPTS", A.F("Light", 14), A.INK_DIM, "lm", spacing=1.5)


def mosc_background(b):
    """MOSC's page while the Model knob is in bank b (its colour); the moving parts are strips."""
    hue = M.BANKS[b][1]
    img = A.canvas(W, H, A.BG)
    A.vignette(img, hue, W, H)
    d = ImageDraw.Draw(img)
    header_mates(img, d)
    A.text(d, (556, 28), "POLY", A.F("SemiBold", 11), A.INK_DIM, "rm", spacing=2)
    A.text(d, (854, 28), "TRIG", A.F("SemiBold", 11), A.INK_DIM, "rm", spacing=2)
    A.rrect(d, MOSC_HERO, 16, fill=A.DISPLAY, outline=A.LINE)
    tint = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(tint).ellipse([260 * A.S, 110 * A.S, 730 * A.S, 250 * A.S], fill=A.hexc(hue, 26))
    img.alpha_composite(tint.filter(ImageFilter.GaussianBlur(40 * A.S)))
    d = ImageDraw.Draw(img)
    x0, y0, w, h = MOSC_WAVE
    for i in range(1, 12):
        gx = x0 + w * i / 12
        d.line([(gx * A.S, y0 * A.S), (gx * A.S, (y0 + h) * A.S)], fill=A.hexc("#1A1E24"), width=A.S)
    d.line([(x0 * A.S, (y0 + h / 2) * A.S), ((x0 + w) * A.S, (y0 + h / 2) * A.S)], fill=A.hexc("#262B32"), width=A.S)
    A.text(d, (x0 + 4, 76), "OUT", A.F("SemiBold", 9), A.INK_DIM, "lm", spacing=1.5)
    A.text(d, (x0 + 38, 76), "AUX", A.F("SemiBold", 9), A.hexc(M.AUX_HUE), "lm", spacing=1.5)
    # with thanks to the authors of the code at the heart of Mates
    A.text(d, (736, 274), "PLAITS, BRAIDS, BEADS & MARBLES BY ÉMILIE GILLET · BUILDS FROM PLAITS PALETTE BY RUBATO "
           "AUDIO (RUBATO.AUDIO) · THANK YOU", A.F("Regular", 8), A.INK_FAINT, "rs", spacing=0.8)
    # on this engine
    A.rrect(d, MOSC_INFO, 16, fill=A.hexc("#111418"), outline=A.LINE)
    A.text(d, (770, 84), "ON THIS ENGINE", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    # bank 1: the four big knobs
    labels = ["MODEL", "HARMONICS", "TIMBRE", "MORPH"]
    for i, (bx, pw) in enumerate(columns()):
        panel(d, (bx, 338, bx + pw, 528), hue)
        A.text(d, (bx + 18, 356), "Q%d" % (i + 1), A.F("Bold", 11), A.hexc(hue), "lm")
        A.text(d, (bx + 44, 356), labels[i], A.F("SemiBold", 13), A.INK, "lm", spacing=2)
        A.mi_knob_body(img, bx + pw / 2, 434, 40)
        d = ImageDraw.Draw(img)
    for i, lab in enumerate(["TWIST", "COARSE", "GRAIN D/W", "REVERB"]):
        bx, pw = columns()[i]
        panel(d, (bx, 536, bx + pw, 620), None)
        A.mi_knob_body(img, bx + 46, 578, 20)
        d = ImageDraw.Draw(img)
        A.text(d, (bx + 92, 562), lab, A.F("SemiBold", 12), A.INK_DIM, "lm", spacing=2)
        A.text(d, (bx + pw - 16, 562), "Q%d" % (i + 1), A.F("Bold", 10), A.INK_FAINT, "rm")
    return img


MPK_X0, MPK_COL, MPK_Y0, MPK_ROW = 40, 242, 112, 54
MPK_CW, MPK_CH = 228, 46


def mpick_background():
    """The model picker: the build's slots, a column per bank."""
    img = A.canvas(W, H, A.BG)
    back = mosc_background(0).filter(ImageFilter.GaussianBlur(4 * A.S))
    img.alpha_composite(back)
    img.alpha_composite(Image.new("RGBA", img.size, (6, 7, 9, 205)))
    d = ImageDraw.Draw(img)
    A.rrect(d, (20, 14, 1260, 614), 18, fill=A.hexc("#14171B"), outline=A.hexc("#3A404A"))
    A.text(d, (44, 44), "MODEL", A.F("SemiBold", 15), A.INK, "lm", spacing=2.5)
    A.text(d, (130, 44), "→", A.F("SemiBold", 13), A.INK_DIM, "lm")
    d.line([(40 * A.S, 72 * A.S), (1240 * A.S, 72 * A.S)], fill=A.hexc("#262B33"), width=A.S)
    A.text(d, (40, 598), "TAP A SLOT TO PLAY IT  ·  THE SLOTS ARE YOUR PLAITS PALETTE BUILD'S  ·  DONE CLOSES",
           A.F("Regular", 10), A.INK_FAINT, "lm", spacing=1)
    return img


def mpick_heading(b):
    name, hue = M.BANKS[b]
    img = A.canvas(MPK_CW, 24)
    d = ImageDraw.Draw(img)
    A.text(d, (2, 12), name, A.F("SemiBold", 12), A.hexc(hue), "lm", spacing=2.5)
    return A.finish(img)


def mpick_cell(slot, w, h):
    """A slot's cell: its code, behind the engine's name."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    hue = M.bank_hue(slot)
    A.rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), 9, fill=A.hexc("#1A1E24"), outline=A.LINE)
    A.rrect(d, (8, 9, 44, h - 9), 6, fill=A.hexc(hue, 40), outline=A.hexc(hue, 140))
    A.text(d, (26, h / 2), M.slot_code(slot), A.F("Bold", 12), A.hexc(hue), "mm")
    return A.finish(img)


def mpick_glass(slot, w, h, on):
    """The see-through button over a cell: an outline when it is the slot playing."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    if on:
        A.rrect(d, (1, 1, w - 1, h - 1), 9, fill=A.hexc(M.bank_hue(slot), 46), outline=A.hexc(M.bank_hue(slot)),
                width=2)
    else:
        A.rrect(d, (0, 0, w, h), 9, fill=(15, 18, 21, 6))
    return A.finish(img)


def mpick_button(skin, file, img, bid, x, y, inval=None):
    """A button that sets the model picker's UI-only value (0 closed, 1 open)."""
    skin.image(file, img)
    w, h = img.size
    key = skin.define("mk_%d_%s" % (bid, file), [entry("Button", "Button", {
        "version": 2, "onImage": file, "offImage": file, "buttonId": bid, "numButtonsInGroup": 2,
        "handleName": "Data", "gestureBehaviour": "Instant"}, 0, 0, w, h)])
    return custom(key, file, x, y, w, h, MPICK, inval=inval)


def bank_chip_layout(n):
    """(x, width) of each bank chip when the build has n banks."""
    gap = 8
    cw = int((1232 - gap * (n - 1)) / n)
    return [(24 + b * (cw + gap), cw) for b in range(n)]


def build_mosc(skin):
    comps = []
    for b in range(5):
        comps.append(image_entry(save_bg(skin, "mosc_bg_%d.png" % b, mosc_background(b)), 0, 0, W, H,
                                 inval=bank_vis(b)))
    nbg = len(comps)
    # header
    comps += chip_buttons(skin, "poly", "poly", OPTS["poly"], [568, 614, 660], 10, 42, 36, A.CREAM, size=16, radius=8)
    comps += chip_buttons(skin, "trig", "trig", ["TRIGGER", "GATE", "VEL TRIG", "VEL GATE"],
                          [866, 964, 1062, 1160], 10, 94, 36, A.CREAM, size=12, radius=8)
    # the slot's lights and code (the Model knob) and the engine's name (the plugin)
    x, y, w, h = MOSC_LEDS
    comps.append(view(skin, "mosc_leds.png", A.strip(lambda s: M.slot_frame(s, w, h), N_MODEL, w, h), N_MODEL,
                      x, y, "model"))
    x, y, w, h = MOSC_SLOT
    comps.append(view(skin, "mosc_slot.png", A.strip(lambda s: M.slot_label_frame(s, w, h), N_MODEL, w, h), N_MODEL,
                      x, y, "model"))
    x, y, w, h = MOSC_NAME
    comps.append(view(skin, "mosc_name.png", A.strip(lambda e: M.name_frame(e, w, h), NE, w, h), NE, x, y,
                      "mosc_engine"))
    # the waveform: a strip per engine, timbre x morph
    x, y, w, h = MOSC_WAVE
    nw = MW_T * MW_M
    for e in range(NE):
        def wf(i, e=e):
            gt, gm = M.waves().shape[1:3]   # the rendered grid (design/data/mosc2_waves.npy)
            return M.wave_frame(e, grid_pick(i // MW_M, MW_T, gt), grid_pick(i % MW_M, MW_M, gm), w, h)
        comps.append(view(skin, "mosc_wave_%d.png" % e, A.strip(wf, nw, w, h), nw, x, y, "mosc_wave",
                          inval=engine_vis(e)))
    # on this engine: the words (the plugin's engine) and the four knobs' bars
    x, y, w, h = MOSC_INFO_IN
    comps.append(view(skin, "mosc_info.png", A.strip(lambda e: M.info_frame(e, w, h), NE, w, h), NE, x, y,
                      "mosc_engine"))
    for b in range(5):
        bar = A.strip(lambda i, b=b: M.bar_frame(i / 31, 330, 5, M.BANKS[b][1]), 32, 330, 5)
        for i, key in enumerate(["harmonics", "timbre", "morph", "twist"]):
            comps.append(view(skin, "mosc_bar_%d.png" % b, bar, 32, 870, MOSC_INFO_IN[1] + M.INFO_Y0 + i * M.INFO_DY + 11, key,
                              inval=bank_vis(b)))
    # the bank row: the build's banks and the Rings bank, the Model knob's lit; any of them
    # opens the model picker
    for n in range(1, 5):
        for i, (bx, bw) in enumerate(bank_chip_layout(n + 1)):
            b = i if i < n else 4
            name, hue = M.BANKS[b]
            off = "mbank_%d_%d_off.png" % (n, i)
            on = "mbank_%d_%d_on.png" % (n, i)
            skin.image(off, A.chip(bw, 40, name, False, hue, size=12, radius=9, dot=hue))
            skin.image(on, A.chip(bw, 40, name, True, hue, size=12, radius=9))
            comps.append(image_entry(off, bx, 290, bw, 40, inval=banks_vis(n, n)))
            comps.append(image_entry(on, bx, 290, bw, 40, inval=banks_vis(n, n) + bank_vis(b)))
    tap = A.canvas(1232, 40)
    A.rrect(ImageDraw.Draw(tap), (0, 0, 1232, 40), 9, fill=(15, 18, 21, 6))
    comps.append(mpick_button(skin, "mbank_tap.png", A.finish(tap), 1, 24, 290))
    # bank 1: Model, Harmonics, Timbre, Morph, in the bank's colour
    cols = columns()
    for i, key in enumerate(["model", "harmonics", "timbre", "morph"]):
        bx, pw = cols[i]
        for b in range(5):
            file = "knob_big_%d.png" % b
            img = skin.images.get(file) or A.knob_strip(40, M.BANKS[b][1], False, KF, line=True)
            comps.append(knob(skin, file, img, 96, bx + pw / 2, 434, key, inval=bank_vis(b)))
        comps.append(value_label(skin, bx + 10, 494, pw - 20, 26, key, 17, A.INK_DIM_HEX))
    # bank 2: Twist, Coarse, Grain D/W, Reverb
    for i, key in enumerate(["twist", "coarse", "grn_mix", "spring"]):
        bx, pw = cols[i]
        bip = key == "coarse"
        file = "knob_small_%s.png" % ("bip" if bip else "uni")
        img = skin.images.get(file) or A.knob_strip(20, A.CREAM, bip, KF, line=True)
        comps.append(knob(skin, file, img, 127, bx + 46, 578, key))
        comps.append(value_label(skin, bx + 92, 576, pw - 108, 28, key, 18, A.CREAM, "left verticallyCentred"))
    # the model picker, over everything (the page's own controls hide while it is open)
    for c in comps[nbg:]:
        c["bounds"]["additionalInvalidatingHandles"].append(MPICK_CLOSED)
    comps.append(overlay_backdrop(skin, save_bg(skin, "mpick_bg.png", mpick_background()), [MPICK_OPEN]))
    c = value_label(skin, 150, 30, 400, 28, "model", 14, A.INK_DIM_HEX, "left verticallyCentred")
    c["bounds"]["additionalInvalidatingHandles"].append(MPICK_OPEN)
    comps.append(c)
    comps.append(mpick_button(skin, "rpk_done.png", A.chip(104, 36, "DONE", True, A.CREAM, size=13, radius=8), 0,
                              1136, 26, inval=[MPICK_OPEN]))
    nm = A.strip(lambda e: M.picker_name_frame(e, MPK_CW - 64, MPK_CH), NE, MPK_CW - 64, MPK_CH)
    for b in range(5):
        x = MPK_X0 + b * MPK_COL
        rings = b == 4
        need = ([] if rings else banks_vis(b + 1, 4)) + [MPICK_OPEN]
        comps.append(image_entry(skin.image("mpk_head_%d.png" % b, mpick_heading(b)), x, 84, MPK_CW, 24, inval=need))
        for r in range(RINGS_COUNT if rings else 8):
            s = b * 8 + r
            y = MPK_Y0 + r * MPK_ROW
            comps.append(image_entry(skin.image("mpk_cell_%d.png" % s, mpick_cell(s, MPK_CW, MPK_CH)), x, y, MPK_CW,
                                     MPK_CH, inval=need))
            if rings:   # the Rings bank's engines are fixed
                label = M.ENGINES[RINGS_E + r][0].replace("RINGS ", "")
                name = A.finish(M.picker_name_frame(RINGS_E + r, MPK_CW - 64, MPK_CH, label))
                comps.append(image_entry(skin.image("mpk_rings_%d.png" % r, name), x + 56, y, MPK_CW - 64, MPK_CH,
                                         inval=need))
            else:
                comps.append(view(skin, "mpk_names.png", nm, NE, x + 56, y, "slot%d_engine" % (s + 1), inval=need))
            c = button(skin, "mpk_%d_on.png" % s, mpick_glass(s, MPK_CW, MPK_CH, True), "mpk_%d_off.png" % s,
                       mpick_glass(s, MPK_CW, MPK_CH, False), s, N_MODEL, x, y, "model")
            c["bounds"]["additionalInvalidatingHandles"] += need
            comps.append(c)
    q = [(18, 332, 1244, 202), (18, 530, 1244, 96)]
    tab(skin, "MOSC", 0, comps, q)


# ---- MOSC's second page (press MOSC again): the low-pass gate, the envelope amounts and
# Palette's options menu.
SET_ROWS = [282, 396, 510]
SET_PANELS = [
    ("LOW-PASS GATE", "#57D98A", [("DECAY", "decay", "LPG DECAY"), ("COLOUR", "colour", "VCA TO VCFA"),
                                  ("AUX MIX", "aux_mix", "OUT / AUX"), ("LEVEL", "level", "OUTPUT")]),
    ("ENVELOPE AMOUNTS", "#7FA8FF", [("ENV → PITCH", "env_pitch", "FM"), ("ENV → TIMBRE", "env_timbre", "TIMBRE"),
                                     ("ENV → MORPH", "env_morph", "MORPH"), ("FINE", "fine", "TUNE")]),
    ("OPTIONS", "#F5B83D", [("CHORD TABLE", "chord_table", "CHORDS"), None, None, None]),
]


def set_background():
    img = A.canvas(W, H, A.BG)
    A.vignette(img, "#57D98A", W, H)
    d = ImageDraw.Draw(img)
    header_mates(img, d)
    A.text(d, (470, 30), "MOSC · SETTINGS", A.F("SemiBold", 13), A.INK, "lm", spacing=2)
    for i in range(2):
        cx = 440 + i * 14
        if i == 1:
            d.ellipse([(cx - 4) * A.S, 26 * A.S, (cx + 4) * A.S, 34 * A.S], fill=A.INK)
        else:
            d.ellipse([(cx - 4) * A.S, 26 * A.S, (cx + 4) * A.S, 34 * A.S], outline=A.INK_DIM, width=A.S)
    A.text(d, (1256, 30), "PRESS MOSC AGAIN FOR THE OSCILLATOR", A.F("Regular", 10), A.INK_FAINT, "rm", spacing=1)
    A.rrect(d, (24, 64, 744, 272), 16, fill=A.DISPLAY, outline=A.LINE)
    A.text(d, (40, 84), "LOW-PASS GATE", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    A.text(d, (600, 84), "LEVEL", A.F("SemiBold", 9), A.hexc("#57D98A"), "lm", spacing=1.5)
    A.text(d, (650, 84), "BRIGHTNESS", A.F("SemiBold", 9), A.hexc(M.AUX_HUE), "lm", spacing=1.5)
    # the Palette build playing (the words are the plugin's: value labels)
    A.rrect(d, (754, 64, 1256, 272), 16, fill=A.hexc("#111418"), outline=A.LINE)
    A.text(d, (770, 84), "PALETTE BUILD", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    A.text(d, (808, 183), "SLOTS", A.F("SemiBold", 9), A.INK_DIM, "lm", spacing=1.2)
    A.text(d, (912, 183), "CHORD TABLES", A.F("SemiBold", 9), A.INK_DIM, "lm", spacing=1.2)
    cols = columns()
    for r, y in enumerate(SET_ROWS):
        name, hue, panels = SET_PANELS[r]
        A.text(d, (26, y + 4), name, A.F("SemiBold", 10), A.hexc(hue), "lm", spacing=2)
        for i, p in enumerate(panels):
            bx, pw = cols[i]
            A.rrect(d, (bx, y + 14, bx + pw, y + 106), 12, fill=A.PANEL, outline=A.LINE)
            if p is None:
                continue
            lab, key, sub = p
            cy = y + 60
            A.knob_body(img, bx + 46, cy, 22)
            d = ImageDraw.Draw(img)
            A.text(d, (bx + 88, cy - 14), lab, A.F("SemiBold", 12), A.INK_DIM, "lm", spacing=2)
            A.text(d, (bx + pw - 14, cy - 14), "Q%d" % (i + 1), A.F("Bold", 10), A.hexc(hue), "rm")
            A.text(d, (bx + pw - 14, cy + 13), sub, A.F("Regular", 10), A.INK_FAINT, "rm", spacing=1)
    # the options menu's switches (row 3, columns 2-4)
    y = SET_ROWS[2]
    for col, rows in ((1, [("AUX OUT", 0), ("SUB OSC", 1)]), (2, [("HOLD", 0), ("ATTENUVERTERS", 1)]),
                      (3, [("TRIG", 0)])):
        bx, pw = cols[col]
        for lab, k in rows:
            A.text(d, (bx + 14, y + 30 + k * 44), lab, A.F("SemiBold", 9), A.INK_FAINT, "lm", spacing=1.5)
    bx, pw = cols[3]
    A.text(d, (bx + 14, y + 74), "TRIG IS ALSO ON THE FIRST PAGE", A.F("Regular", 9), A.INK_FAINT, "lm", spacing=0.8)
    return img


def build_mosc_set(skin):
    comps = [image_entry(save_bg(skin, "mset_bg.png", set_background()), 0, 0, W, H)]
    ex, ey, ew, eh = 48, 100, 680, 156
    n = ML_N * ML_N
    comps.append(view(skin, "mset_lpg.png", A.strip(lambda i: M.lpg_frame(i // ML_N, i % ML_N, ML_N, ew, eh), n, ew, eh),
                      n, ex, ey, "mosc_lpg"))
    nbg = 1
    comps += palette_build_box(skin)
    cols = columns()
    for r, y in enumerate(SET_ROWS):
        name, hue, panels = SET_PANELS[r]
        for i, p in enumerate(panels):
            if p is None:
                continue
            lab, key, sub = p
            bx, pw = cols[i]
            bip = key in ("env_pitch", "env_timbre", "env_morph", "fine")
            file = "knob_set_%d_%s.png" % (r, "bip" if bip else "uni")
            img = skin.images.get(file) or A.knob_strip(22, hue, bip, KF)
            comps.append(knob(skin, file, img, 127, bx + 46, y + 60, key))
            if key == "chord_table":
                comps.append(value_label(skin, bx + 88, y + 58, pw - 100, 28, key, 13, A.CREAM, "left verticallyCentred"))
            else:
                comps.append(value_label(skin, bx + 88, y + 58, pw - 100, 28, key, 17, A.CREAM, "left verticallyCentred"))
    y = SET_ROWS[2]
    bx, pw = cols[1]
    comps += chip_buttons(skin, "auxm", "aux_mode", ["AUX", "STEREO", "SUB"],
                          [bx + 96 + i * 64 for i in range(3)], y + 20, 60, 24, A.CREAM, size=10, radius=6)
    comps += chip_buttons(skin, "subo", "sub_osc", ["SQ", "SQ-1", "SQ-2", "SIN", "SN-1", "SN-2"],
                          [bx + 92 + i * 34 for i in range(6)], y + 64, 32, 24, A.CREAM, size=9, radius=6)
    bx, pw = cols[2]
    comps += chip_buttons(skin, "hold", "hold", ["OFF", "S&H"], [bx + 150 + i * 70 for i in range(2)], y + 20, 66, 24,
                          A.CREAM, size=10, radius=6)
    comps += chip_buttons(skin, "atten", "atten", ["STOCK", "DRIFT", "STEP"], [bx + 104 + i * 64 for i in range(3)],
                          y + 64, 60, 24, A.CREAM, size=10, radius=6)
    bx, pw = cols[3]
    comps += chip_buttons(skin, "trig2", "trig", ["TRIG", "GATE", "V.TRIG", "V.GATE"],
                          [bx + 56 + i * 58 for i in range(4)], y + 20, 54, 24, A.CREAM, size=9, radius=6)
    # the Builds panel, over everything (the page's own controls hide while it is open)
    for c in comps[nbg:]:
        c["bounds"]["additionalInvalidatingHandles"].append(BPICK_CLOSED)
    comps += builds_panel(skin)
    q = [(18, y + 8, 1244, 104) for y in SET_ROWS]
    tab(skin, "MOSC", 0, comps, q, sub=1)


# ---- switching Plaits Palette builds: the Palette Build box and the Builds panel. The list
# and its words come from the plugin (pal_* values and their text, Mates.cpp formatPalette).
BPICK = "Local/2/buildPick"         # the Builds panel: 0 closed, 1 open
BPICK_CLOSED = "IndexedEnabling/0/2/" + BPICK
BPICK_OPEN = "IndexedEnabling/1/2/" + BPICK
NROWS = 8
BROW_Y0, BROW_DY, BROW_H = 112, 54, 46


def command_button(skin, on_file, on_img, off_file, off_img, bid, x, y):
    """A Builds panel button on s5_dest (1-8: play that row; 9: Reload). No Q-Link action: the
    parameter is a command, not a knob."""
    skin.image(on_file, on_img)
    skin.image(off_file, off_img)
    w, h = on_img.size
    key = skin.define("cb_%d_%s" % (bid, on_file), [entry("Button", "Button", {
        "version": 2, "onImage": on_file, "offImage": off_file, "buttonId": bid, "numButtonsInGroup": 10,
        "handleName": "Data", "gestureBehaviour": "Instant"}, 0, 0, w, h)])
    return custom(key, "s5_dest", x, y, w, h, P("s5_dest"))


def bpick_button(skin, file, img, bid, x, y, inval=None):
    """A button that opens (1) or closes (0) the Builds panel."""
    skin.image(file, img)
    w, h = img.size
    key = skin.define("bk_%d_%s" % (bid, file), [entry("Button", "Button", {
        "version": 2, "onImage": file, "offImage": file, "buttonId": bid, "numButtonsInGroup": 2,
        "handleName": "Data", "gestureBehaviour": "Instant"}, 0, 0, w, h)])
    return custom(key, file, x, y, w, h, BPICK, inval=inval)


def state_frame(k, w, h):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    label, hue, fill = [("PLAYING", "#57D98A", "#1B3426"), ("SWITCHING", "#F5B83D", "#3A2F17"),
                        ("NOT FOUND", "#F5B83D", "#3A2F17")][k]
    A.rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), h / 2, fill=A.hexc(fill), outline=A.hexc(hue))
    A.text(d, (w / 2, h / 2), label, A.F("SemiBold", 9), A.hexc(hue), "mm", spacing=1.5)
    return img


def builds_chip(w, h):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0, 0, w, h), 8, fill=A.hexc(A.CREAM))
    A.text(d, (22, h / 2), "BUILDS", A.F("SemiBold", 11), A.BG, "lm", spacing=1.5)
    A.text(d, (96, h / 2), "·", A.F("SemiBold", 11), A.BG, "lm")
    return A.finish(img)


def reload_chip(w, h, on):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    if on:
        A.rrect(d, (0, 0, w, h), 8, fill=A.hexc("#3A2F17"), outline=A.hexc("#F5B83D"))
        A.text(d, (w / 2, h / 2), "LOOKING ...", A.F("SemiBold", 11), A.hexc("#F5B83D"), "mm", spacing=1.5)
    else:
        A.rrect(d, (0, 0, w, h), 8, fill=A.hexc("#1E2228"), outline=A.LINE)
        A.text(d, (w / 2, h / 2), "RELOAD", A.F("SemiBold", 11), A.INK, "mm", spacing=1.5)
    return A.finish(img)


def palette_build_box(skin):
    comps = []
    comps.append(view(skin, "pal_state.png", A.strip(lambda k: state_frame(k, 96, 20), 3, 96, 20), 3, 1144, 74,
                      "pal_state"))
    comps.append(value_label(skin, 768, 102, 470, 34, "pal_name", 22, A.CREAM, "left verticallyCentred"))
    comps.append(value_label(skin, 770, 138, 470, 18, "pal_where", 10, A.INK_FAINT_HEX, "left verticallyCentred"))
    comps.append(value_label(skin, 770, 170, 34, 26, "pal_slots", 18, "#57D98A", "left verticallyCentred"))
    comps.append(value_label(skin, 874, 170, 34, 26, "pal_tables", 18, "#57D98A", "left verticallyCentred"))
    comps.append(value_label(skin, 1010, 170, 230, 26, "pal_source", 11, A.INK_DIM_HEX, "left verticallyCentred"))
    comps.append(image_entry(skin.image("pal_builds.png", builds_chip(230, 34)), 770, 226, 230, 34))
    comps.append(value_label(skin, 880, 226, 116, 34, "pal_count", 11, A.BG_HEX, "left verticallyCentred"))
    glass = A.canvas(230, 34)
    A.rrect(ImageDraw.Draw(glass), (0, 0, 230, 34), 8, fill=(15, 18, 21, 6))
    comps.append(bpick_button(skin, "pal_builds_tap.png", A.finish(glass), 1, 770, 226))
    comps.append(command_button(skin, "pal_reload_on.png", reload_chip(230, 34, True), "pal_reload_off.png",
                                reload_chip(230, 34, False), 9, 1010, 226))
    return comps


def builds_background():
    img = A.canvas(W, H, A.BG)
    back = set_background().filter(ImageFilter.GaussianBlur(4 * A.S))
    img.alpha_composite(back)
    img.alpha_composite(Image.new("RGBA", img.size, (6, 7, 9, 205)))
    d = ImageDraw.Draw(img)
    A.rrect(d, (20, 14, 1260, 614), 18, fill=A.hexc("#14171B"), outline=A.hexc("#3A404A"))
    A.text(d, (44, 44), "PALETTE BUILDS", A.F("SemiBold", 15), A.INK, "lm", spacing=2.5)
    A.text(d, (360, 44), "MAKE BUILDS AT RUBATO.AUDIO/PLAITS-PALETTE  \u00b7  THANK YOU TO RUBATO AUDIO FOR SUPPORTING MATES",
           A.F("Regular", 9), A.hexc("#F5B83D"), "lm", spacing=1)
    d.line([(40 * A.S, 72 * A.S), (1240 * A.S, 72 * A.S)], fill=A.hexc("#262B33"), width=A.S)
    A.text(d, (64, 92), "BUILD", A.F("SemiBold", 9), A.INK_FAINT, "lm", spacing=2)
    A.text(d, (1040, 92), "ENGINES", A.F("SemiBold", 9), A.INK_FAINT, "lm", spacing=2)
    A.text(d, (40, 600), "TAP A BUILD TO PLAY IT  ·  RELOAD LOOKS ON THE DRIVES AGAIN  ·  NO FIRMWARE IS FLASHED: MATES "
           "READS THE BUILD'S RECIPE AND PLAYS IT WITH ITS OWN ENGINES", A.F("Regular", 9), A.INK_FAINT, "lm", spacing=0.8)
    return img


def builds_steps():
    """How a build gets onto the MPC (shown while the list is short)."""
    w, h = 1200, 220
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0, 0, w, h), 14, fill=A.hexc("#101317"), outline=A.hexc("#22262D"))
    A.text(d, (24, 26), "SENDING A BUILD TO MATES", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    steps = [("1", "BUILD IT", "Make your firmware in Plaits Palette", "on your phone or computer."),
             ("2", "SAVE IT", "Press Save configuration. It saves a", ".plaits-palette.json file."),
             ("3", "PUT IT ON A DRIVE", "Into a folder named Plaits Palette at the top",
              "of an SD card, USB stick or the MPC's drive."),
             ("4", "RELOAD", "Plug the drive into the MPC and press", "RELOAD. Tap the build to play it.")]
    for i, (n, head, l1, l2) in enumerate(steps):
        x = 24 + i * 296
        d.ellipse([x * A.S, 56 * A.S, (x + 30) * A.S, 86 * A.S], outline=A.hexc("#57D98A"), width=2 * A.S)
        A.text(d, (x + 15, 71), n, A.F("Bold", 13), A.hexc("#57D98A"), "mm")
        A.text(d, (x + 42, 71), head, A.F("SemiBold", 11), A.INK, "lm", spacing=1.5)
        A.text(d, (x, 112), l1, A.F("Regular", 11), A.INK_DIM, "lm", spacing=0.3)
        A.text(d, (x, 132), l2, A.F("Regular", 11), A.INK_DIM, "lm", spacing=0.3)
        if i < 3:
            A.text(d, (x + 270, 71), "→", A.F("SemiBold", 14), A.INK_FAINT, "mm")
    A.text(d, (24, 178), "A SLOT WHOSE ENGINE MATES DOES NOT HAVE STAYS SILENT  ·  A PROJECT REMEMBERS ITS BUILD AND "
           "PLAYS IT AGAIN WHEN IT LOADS, IF IT IS ON A DRIVE", A.F("Regular", 9), A.INK_FAINT, "lm", spacing=0.8)
    return A.finish(img)


def brow_bg(w, h, playing):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    if playing:
        A.rrect(d, (1, 1, w - 1, h - 1), 12, fill=A.hexc("#1B3426"), outline=A.hexc("#57D98A"), width=2)
        d.ellipse([(16 - 5) * A.S, (h / 2 - 5) * A.S, (16 + 5) * A.S, (h / 2 + 5) * A.S], fill=A.hexc("#57D98A"))
        A.text(d, (w - 236, h / 2), "PLAYING", A.F("SemiBold", 9), A.hexc("#57D98A"), "rm", spacing=1.5)
    else:
        A.rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), 12, fill=A.hexc("#1A1E24"), outline=A.LINE)
    return A.finish(img)


def engines_pill(k, w, h):
    """pal_rowN: 0 no build; 1-2 all engines in Mates; 3-4 some silent (two of each, see Mates.cpp)."""
    img = A.canvas(w, h)
    if k == 0:
        return img
    d = ImageDraw.Draw(img)
    ok = k <= 2
    hue, fill = ("#57D98A", "#1B3426") if ok else ("#F5B83D", "#3A2F17")
    A.rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), h / 2, fill=A.hexc(fill), outline=A.hexc(hue))
    A.text(d, (w / 2, h / 2), "ALL ENGINES" if ok else "SOME SILENT", A.F("SemiBold", 9), A.hexc(hue), "mm", spacing=1.2)
    return img


def builds_panel(skin):
    comps = [overlay_backdrop(skin, save_bg(skin, "bpick_bg.png", builds_background()), [BPICK_OPEN])]
    c = value_label(skin, 230, 31, 200, 26, "pal_count", 11, A.INK_DIM_HEX, "left verticallyCentred")
    c["bounds"]["additionalInvalidatingHandles"].append(BPICK_OPEN)
    comps.append(c)
    c = command_button(skin, "bpk_reload_on.png", reload_chip(114, 36, True), "bpk_reload_off.png",
                       reload_chip(114, 36, False), 9, 1010, 26)
    c["bounds"]["additionalInvalidatingHandles"].append(BPICK_OPEN)
    comps.append(c)
    comps.append(bpick_button(skin, "bpk_done.png", A.chip(104, 36, "DONE", True, A.CREAM, size=13, radius=8), 0,
                              1136, 26, inval=[BPICK_OPEN]))
    # while the list is short, how to send a build
    comps.append(image_entry(skin.image("bpk_steps.png", builds_steps()), 40, 340, 1200, 220,
                             inval=[BPICK_OPEN, "RangedEnabling/0/4/9/%s" % P("pal_count")]))
    rw = 1200
    pill = A.strip(lambda k: engines_pill(k, 150, 24), 5, 150, 24)
    glass_off = A.canvas(rw, BROW_H)
    A.rrect(ImageDraw.Draw(glass_off), (0, 0, rw, BROW_H), 12, fill=(15, 18, 21, 6))
    glass_on = A.canvas(rw, BROW_H)
    A.rrect(ImageDraw.Draw(glass_on), (0, 0, rw, BROW_H), 12, fill=(236, 232, 224, 40))
    skin.image("bpk_row.png", brow_bg(rw, BROW_H, False))
    skin.image("bpk_row_playing.png", brow_bg(rw, BROW_H, True))
    for r in range(NROWS):
        y = BROW_Y0 + r * BROW_DY
        row = "pal_row%d" % (r + 1)
        need = [BPICK_OPEN, "RangedEnabling/1/4/5/%s" % P(row)]
        comps.append(image_entry("bpk_row.png", 40, y, rw, BROW_H, inval=need))
        comps.append(image_entry("bpk_row_playing.png", 40, y, rw, BROW_H,
                                 inval=need + ["IndexedEnabling/%d/9/%s" % (r, P("pal_playing"))]))
        for c in (value_label(skin, 36 + 36, y + 2, 700, 24, row, 15, A.CREAM, "left verticallyCentred"),
                  value_label(skin, 36 + 36, y + 24, 940, 18, "pal_det%d" % (r + 1), 9, A.INK_DIM_HEX,
                              "left verticallyCentred"),
                  view(skin, "bpk_pill.png", pill, 5, 1040, y + 11, row)):
            c["bounds"]["additionalInvalidatingHandles"] += need
            comps.append(c)
        c = command_button(skin, "bpk_tap_on.png", A.finish(glass_on), "bpk_tap_off.png", A.finish(glass_off), r + 1,
                           40, y)
        c["bounds"]["additionalInvalidatingHandles"] += need
        comps.append(c)
    return comps


# ============================================================ FG
FG_SHAPE = (116, 120)   # display box y, height
SHAPE_IN = (132, 84)    # strip y, height (inside the box)


def fg_background():
    img = A.canvas(W, H, A.BG)
    A.vignette(img, A.CREAM, W, H)
    d = ImageDraw.Draw(img)
    header(img, d)
    A.text(d, (1128, 28), "LIVE VIEW", A.F("SemiBold", 11), A.INK_DIM, "rm", spacing=2)
    for i, (bx, pw) in enumerate(columns()):
        hue = A.FG_HUES[i]
        panel(d, (bx, 64, bx + pw, 620), hue)
        A.rrect(d, (bx + 14, 78, bx + 60, 102), 6, fill=A.hexc(hue))
        A.text(d, (bx + 37, 90), "FG%d" % (i + 1), A.F("Bold", 12), A.BG, "mm", spacing=1)
        A.rrect(d, (bx + 12, FG_SHAPE[0], bx + pw - 12, FG_SHAPE[0] + FG_SHAPE[1]), 10, fill=A.DISPLAY, outline=A.LINE)
        gx0, gx1 = bx + 20, bx + pw - 20
        for k in range(1, 8):
            gx = gx0 + (gx1 - gx0) * k / 8
            d.line([(gx * A.S, SHAPE_IN[0] * A.S), (gx * A.S, (SHAPE_IN[0] + SHAPE_IN[1]) * A.S)],
                   fill=A.hexc("#1C2026"), width=A.S)
        for k in range(5):
            gy = SHAPE_IN[0] + 8 + (SHAPE_IN[1] - 14) * k / 4
            d.line([(gx0 * A.S, gy * A.S), (gx1 * A.S, gy * A.S)], fill=A.hexc("#1C2026"), width=A.S)
        A.text(d, (bx + 40, 256), "EOR", A.F("SemiBold", 10), A.INK_DIM, "lm", spacing=1.5)
        A.text(d, (bx + 100, 256), "EOC", A.F("SemiBold", 10), A.INK_DIM, "lm", spacing=1.5)
        for k, lab in enumerate(["RISE", "FALL", "SLOPE", "CLOCK"]):
            kx = bx + pw * (0.27 if k % 2 == 0 else 0.73)
            ky = 340 if k < 2 else 500
            A.text(d, (kx, ky - 60), "Q%d  %s" % (k + 1, lab), A.F("SemiBold", 11), A.INK_DIM, "mm", spacing=1.5)
            A.knob_body(img, kx, ky, 30)
            d = ImageDraw.Draw(img)
    return img


def live_toggle(skin):
    on = A.chip(116, 36, "ON", True, A.CREAM, size=13, radius=8)
    off = A.chip(116, 36, "OFF", False, A.CREAM, size=13, radius=8)
    return toggle(skin, "live_on.png", on, "live_off.png", off, 1140, 10, "live_view")


def build_fg(skin):
    comps = [image_entry(save_bg(skin, "fg_bg.png", fg_background()), 0, 0, W, H), live_toggle(skin)]
    for i, (bx, pw) in enumerate(columns()):
        n = i + 1
        hue = A.FG_HUES[i]
        on = A.chip(82, 30, "LOOP", True, hue, size=12, radius=7)
        off = A.chip(82, 30, "LOOP", False, hue, size=12, radius=7)
        comps.append(toggle(skin, "loop_%d_on.png" % n, on, "loop_%d_off.png" % n, off, bx + pw - 96, 75, "s%d_loop" % n))
        sw = int(pw - 40)
        ns = SH_RF * SH_FILL * SH_SL

        def shape(k, hue=hue, sw=sw):
            sl = k % SH_SL
            fill_i = (k // SH_SL) % SH_FILL
            rf = k // (SH_SL * SH_FILL)
            return A.fg_shape_frame(sw, SHAPE_IN[1], rf / (SH_RF - 1), sl / (SH_SL - 1) * 2 - 1, hue,
                                    fill=0.06 + 0.94 * fill_i / (SH_FILL - 1))
        comps.append(view(skin, "fg_shape_%d.png" % n, A.strip(shape, ns, sw, SHAPE_IN[1]), ns, bx + 20, SHAPE_IN[0],
                          "fg%d_shape" % n))
        comps.append(view(skin, "fg_phase_%d.png" % n,
                          A.strip(lambda k, hue=hue, sw=sw: A.fg_phase_frame(sw, SHAPE_IN[1], None if k == 0 else
                                                                               (k - 1) / (PH_N - 2), hue), PH_N, sw,
                                  SHAPE_IN[1]), PH_N, bx + 20, SHAPE_IN[0], "fg%d_phase" % n))
        eor = A.strip(lambda k, hue=hue: A.led_frame(16, k in (1, 3), hue), 4, 16, 16)
        eoc = A.strip(lambda k, hue=hue: A.led_frame(16, k in (2, 3), hue), 4, 16, 16)
        comps.append(view(skin, "led_eor_%d.png" % n, eor, 4, bx + 20, 248, "fg%d_leds" % n))
        comps.append(view(skin, "led_eoc_%d.png" % n, eoc, 4, bx + 80, 248, "fg%d_leds" % n))
        uni = skin.images.get("knob_fg_uni_%d.png" % n) or A.knob_strip(30, hue, False, KF)
        bip = skin.images.get("knob_fg_bip_%d.png" % n) or A.knob_strip(30, hue, True, KF)
        for k, (key, img, file) in enumerate([("s%d_attack" % n, uni, "knob_fg_uni_%d.png" % n),
                                              ("s%d_decay" % n, uni, "knob_fg_uni_%d.png" % n),
                                              ("s%d_slope" % n, bip, "knob_fg_bip_%d.png" % n),
                                              ("s%d_rate" % n, uni, "knob_fg_uni_%d.png" % n)]):
            kx = bx + pw * (0.27 if k % 2 == 0 else 0.73)
            ky = 340 if k < 2 else 500
            comps.append(knob(skin, file, img, 120, kx, ky, key))
            comps.append(value_label(skin, kx - 66, ky + 44, 132, 24, key, 16, A.CREAM))
    q = [(bx - 5, 59, pw + 10, 566) for bx, pw in columns()]
    tab(skin, "FG", 5, comps, q)


# ============================================================ ROUTE
BAR_W = 236


def route_background():
    """ROUTE: four banks, one per routing slot. Each: its destination (a big box that opens
    the picker), the mix logic, and the four generators' depth knobs."""
    img = A.canvas(W, H, A.BG)
    A.vignette(img, A.CREAM, W, H)
    d = ImageDraw.Draw(img)
    header(img, d)
    page_dots(d, 0)
    A.text(d, (1256, 30), "TAP A BANK'S DESTINATION TO CHOOSE WHERE FG1-FG4 GO  \u00b7  ROUTE AGAIN: TURING X",
           A.F("Regular", 10), A.INK_FAINT, "rm", spacing=1)
    for bi, (bx, pw) in enumerate(columns()):
        panel(d, (bx, 64, bx + pw, 620), A.CREAM)
        A.text(d, (bx + 16, 86), "BANK %d" % (bi + 1), A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
        A.text(d, (bx + pw - 16, 86), "DESTINATION", A.F("SemiBold", 9), A.INK_FAINT, "rm", spacing=1.5)
        A.text(d, (bx + 16, 196), "MIX", A.F("SemiBold", 10), A.INK_DIM, "lm", spacing=1.5)
        for k in range(4):
            kx = bx + pw * (0.27 if k % 2 == 0 else 0.73)
            ky = ROUTE_KY[k // 2]
            A.text(d, (kx, ky - 54), "Q%d  FG%d" % (k + 1, k + 1), A.F("SemiBold", 11), A.hexc(A.FG_HUES[k]), "mm",
                   spacing=1.5)
            A.knob_body(img, kx, ky, 30)
            d = ImageDraw.Draw(img)
    return img


def page_dots(d, page):
    """ROUTE's two pages: FG1-FG4 and Turing X."""
    for i in range(2):
        cx = 440 + i * 14
        if i == page:
            d.ellipse([(cx - 4) * A.S, 26 * A.S, (cx + 4) * A.S, 34 * A.S], fill=A.INK)
        else:
            d.ellipse([(cx - 4) * A.S, 26 * A.S, (cx + 4) * A.S, 34 * A.S], outline=A.INK_DIM, width=A.S)
    A.text(d, (486, 30), "ROUTE \u00b7 FG1-FG4" if page == 0 else "ROUTE \u00b7 TURING X", A.F("SemiBold", 12),
           A.INK, "lm", spacing=2)


ROUTE_KY = (318, 488)       # the two rows of depth knobs
ROUTE_BOX = (100, 64)       # the destination box: top, height


def picker_box(w, h):
    """A drop-down's box: a panel with a chevron at the right."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    # see-through (alpha 6, not 0, so no pixel is empty): the name shows under it
    A.rrect(d, (0, 0, w, h), 10, fill=(15, 18, 21, 6), outline=A.hexc("#4A515C"))
    cx, cy = w - 24, h / 2
    d.polygon([((cx - 8) * A.S, (cy - 4) * A.S), ((cx + 8) * A.S, (cy - 4) * A.S), (cx * A.S, (cy + 5) * A.S)],
              fill=A.INK_DIM)
    return A.finish(img)

# ---- ROUTE's destination picker: Tings' own panel, one per bank, opened from the bank's box.
# A UI-only value says which is open: 0 closed, 1..4 the bank. The destinations are buttons
# of routeN_dest (one per option, Off is option 0); numbers beside them mark which banks
# send there.
PICK = "Local/5/routePick"
PICK_CLOSED = "IndexedEnabling/0/5/" + PICK
PICK_ANY = "RangedEnabling/1/4/5/" + PICK


# ROUTE's second page has its own (Turing X slots A-D)
XPICK = "Local/5/xroutePick"
XPICK_CLOSED = "IndexedEnabling/0/5/" + XPICK
XPICK_ANY = "RangedEnabling/1/4/5/" + XPICK


def pick_open(k, handle=PICK):
    return "IndexedEnabling/%d/5/%s" % (k + 1, handle)


def local_button(skin, file, img, bid, x, y, inval=None, handle=PICK):
    """A button that sets the picker's UI-only value to bid."""
    skin.image(file, img)
    w, h = img.size
    # the key carries the button's value: the same picture may set different values
    key = skin.define("lk_%d_%s" % (bid, file), [entry("Button", "Button", {
        "version": 2, "onImage": file, "offImage": file, "buttonId": bid, "numButtonsInGroup": 5,
        "handleName": "Data", "gestureBehaviour": "Instant"}, 0, 0, w, h)])
    return custom(key, file, x, y, w, h, handle, inval=inval)


def picker_opener(skin, k, x, y, w, dest_key=None, handle=PICK):
    """The bank's destination box: shows where it sends; a tap anywhere on it opens its picker."""
    h = ROUTE_BOX[1]
    dest_key = dest_key or "route%d_dest" % (k + 1)
    pfx = "route_pick" if handle == PICK else "xroute_pick"
    # bottom to top: the box's fill, the destination's name, then the button over the whole
    # box (its picture just the outline and chevron), so a tap anywhere lands on the button
    fill = A.canvas(w, h)
    A.rrect(ImageDraw.Draw(fill), (0, 0, w, h), 10, fill=A.hexc("#0F1215"))
    skin.image("route_pick_fill_%d.png" % w, A.finish(fill))
    comps = [image_entry("route_pick_fill_%d.png" % w, x, y, w, h)]
    comps.append(value_label(skin, x + 16, y, w - 56, h, dest_key, 19, A.CREAM, "left verticallyCentred"))
    comps.append(local_button(skin, "%s_%d.png" % (pfx, w), picker_box(w, h), k + 1, x, y, handle=handle))
    return comps


PICK_GROUPS = [("MOSC", "#57D98A"), ("SET", "#7FA8FF"), ("FLTR", A.FILT_HUE), ("GRAIN", A.GRN_HUE), ("FG", A.CREAM),
               ("TURING", A.T_HUE)]
PICK_TOP, PICK_BH, PICK_GAP, PICK_GUT = 108, 36, 4, 26


def picker_layout():
    """(option index, x, y, chip width, label, hue) for every destination, and the group
    headings, from the option list itself (Off, then the pages in order)."""
    opts = OPTS["route1_dest"]
    cells, heads = [], []
    x = 40
    col_w = 124   # six groups across: MOSC, SET, FLTR, GRAIN, the FG grid and TURING
    for gname, hue in PICK_GROUPS:
        if gname == "FG":   # "FG1 Rise" .. "FG4 Clock" (not "FLTR FGA Rise", which is FLTR's)
            items = [(o, lab[2:]) for o, lab in enumerate(opts) if o and lab[:2] == "FG" and lab[2].isdigit()]
        else:
            items = [(o, lab[len(gname) + 1:]) for o, lab in enumerate(opts) if o and lab.split(" ")[0] == gname]
        if gname == "FG":
            heads.append((gname, hue, x))
            cw = 56
            for i, (o, lab) in enumerate(items):
                r, c = divmod(i, 4)
                cells.append((o, x + c * (cw + PICK_GUT + 6), PICK_TOP + r * 80 + 14, cw, lab.split(" ", 1)[1],
                              A.FG_HUES[r], "FG%d" % (r + 1) if c == 0 else None))
            x += 4 * (cw + PICK_GUT) + 3 * 6 + 12
        else:
            heads.append((gname, hue, x))
            for i, (o, lab) in enumerate(items):
                cells.append((o, x, PICK_TOP + i * (PICK_BH + PICK_GAP), col_w, lab, hue, None))
            x += col_w + PICK_GUT + 12
    return cells, heads


KF = 64     # knob film strips: frames (each is a whole knob picture, so it costs memory on the MPC)


def picker_title(k, xslots=False):
    """The picker's title, over the shared picker background."""
    img = A.canvas(400, 30)
    d = ImageDraw.Draw(img)
    if xslots:
        A.text(d, (4, 15), "TURING X \u00b7 SLOT %s DESTINATION" % "ABCD"[k], A.F("SemiBold", 15), A.INK, "lm", spacing=2.5)
    else:
        A.text(d, (4, 15), "BANK %d DESTINATION" % (k + 1), A.F("SemiBold", 15), A.INK, "lm", spacing=2.5)
        for j, hue in enumerate(A.FG_HUES):
            A.text(d, (216 + j * 40, 15), "FG%d" % (j + 1), A.F("Bold", 11), A.hexc(hue), "lm", spacing=1)
    return A.finish(img)


def picker_background(xslots=False):
    img = A.canvas(W, H, A.BG)
    back = (route_x_background() if xslots else route_background()).filter(ImageFilter.GaussianBlur(4 * A.S))
    img.alpha_composite(back)
    img.alpha_composite(Image.new("RGBA", img.size, (6, 7, 9, 205)))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([20 * A.S, 22 * A.S, 1260 * A.S, 622 * A.S], radius=18 * A.S, fill=(0, 0, 0, 200))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10 * A.S)))
    d = ImageDraw.Draw(img)
    A.rrect(d, (20, 14, 1260, 614), 18, fill=A.hexc("#14171B"), outline=A.hexc("#3A404A"))
    A.text(d, (418, 44), "→", A.F("SemiBold", 13), A.INK_DIM, "lm")
    d.line([(40 * A.S, 72 * A.S), (1240 * A.S, 72 * A.S)], fill=A.hexc("#262B33"), width=A.S)
    cells, heads = picker_layout()
    for gname, hue, x in heads:
        A.text(d, (x + 2, 92), gname, A.F("SemiBold", 12), A.hexc(hue), "lm", spacing=2.5)
    for o, x, y, w, lab, hue, rowlab in cells:
        if rowlab:
            A.text(d, (x + 2, y - 12), rowlab, A.F("Bold", 10), A.hexc(hue), "lm", spacing=1)
    if xslots:
        A.text(d, (40, 598), "TAP A DESTINATION TO SEND THE SLOT THERE  ·  THE LETTERS BESIDE A DESTINATION ARE THE "
               "TURING X SLOTS SENDING TO IT  ·  DONE CLOSES", A.F("Regular", 10), A.INK_FAINT, "lm", spacing=1)
    else:
        A.text(d, (40, 598), "TAP A DESTINATION TO SEND THE BANK THERE  ·  THE NUMBERS BESIDE A DESTINATION ARE THE BANKS "
               "SENDING TO IT  ·  DONE CLOSES", A.F("Regular", 10), A.INK_FAINT, "lm", spacing=1)
    return img


def pick_tag(j, xslots=False):
    img = A.canvas(12, 15)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0, 0, 12, 15), 3, fill=A.hexc("#2A3038"))
    A.text(d, (6, 7.5), "ABCD"[j] if xslots else str(j + 1), A.F("Bold", 9), A.CREAM, "mm")
    return A.finish(img)


def route_pickers(skin, xslots=False):
    comps = []
    cells, _ = picker_layout()
    # the Turing X slots' list is ROUTE's plus Notes (last): their buttons are their own
    n = len(OPTS["route1_dest"]) + (1 if xslots else 0)
    pf = "xrpk" if xslots else "rpk"
    handle = XPICK if xslots else PICK
    dkeys = [d for _, d, _ in gen_params.XSLOT_KEYS] if xslots else ["route%d_dest" % (k + 1) for k in range(4)]
    for k in range(4):
        key = dkeys[k]
        inv = [pick_open(k, handle)]
        # one background for the four pickers, and each one's title over it
        bgf = "%s_pick_bg.png" % ("xroute" if xslots else "route")
        if bgf not in skin.images:
            save_bg(skin, bgf, picker_background(xslots))
        comps.append(overlay_backdrop(skin, bgf, inv))
        tf = "%s_pick_title_%d.png" % ("xroute" if xslots else "route", k + 1)
        comps.append(image_entry(skin.image(tf, picker_title(k, xslots)), 40, 29, 400, 30, inval=inv))
        comps.append(value_label(skin, 440, 30, 440 if xslots else 560, 28, key, 14, A.INK_DIM_HEX,
                                 "left verticallyCentred"))
        comps[-1]["bounds"]["additionalInvalidatingHandles"] += inv
        on = A.chip(96, 36, "OFF", True, A.CREAM, size=12, radius=8)
        off = A.chip(96, 36, "OFF", False, A.CREAM, size=12, radius=8)
        c = button(skin, pf + "_off_on.png", on, pf + "_off_off.png", off, 0, n, 1028, 26, key)
        c["bounds"]["additionalInvalidatingHandles"] += inv
        comps.append(c)
        if xslots:   # Notes: the slot's output plays MOSC
            on = A.chip(124, 36, "NOTES", True, A.T_HUE, size=12, radius=8)
            off = A.chip(124, 36, "NOTES", False, A.T_HUE, size=12, radius=8)
            c = button(skin, "xrpk_notes_on.png", on, "xrpk_notes_off.png", off, n - 1, n, 892, 26, key)
            c["bounds"]["additionalInvalidatingHandles"] += inv
            comps.append(c)
        comps.append(local_button(skin, "xrpk_done.png" if xslots else "rpk_done.png",
                                  A.chip(104, 36, "DONE", True, A.CREAM, size=13, radius=8), 0,
                                  1136, 26, inval=inv, handle=handle))
        for o, x, y, w, lab, hue, _ in cells:
            on = A.chip(w, PICK_BH, lab.upper(), True, hue, size=11 if w < 100 else 12, radius=7)
            off = A.chip(w, PICK_BH, lab.upper(), False, hue, size=11 if w < 100 else 12, radius=7)
            c = button(skin, "%s_%d_on.png" % (pf, o), on, "%s_%d_off.png" % (pf, o), off, o, n, x, y, key)
            c["bounds"]["additionalInvalidatingHandles"] += inv
            comps.append(c)
    # which banks send where: one small number per bank beside each destination, shown
    # while any picker is open
    for j in range(4):
        tf = "%s_tag_%d.png" % ("xrpk" if xslots else "rpk", j + 1)
        skin.image(tf, pick_tag(j, xslots))
        for o, x, y, w, lab, hue, _ in cells:
            tx = x + w + 2 + (j % 2) * 12
            ty = y + 1 + (j // 2) * 17
            comps.append(image_entry(tf, tx, ty, 12, 15,
                                     inval=["IndexedEnabling/%d/%d/%s" % (o, n, P(dkeys[j])),
                                            XPICK_ANY if xslots else PICK_ANY]))
    return comps


def build_route(skin):
    comps = [image_entry(save_bg(skin, "route_bg.png", route_background()), 0, 0, W, H)]
    logic = ["INV", "OR", "SUM"]
    dests = DESTS[1:5]   # the slots keep the parameter keys from when they were fixed to these
    for bi, (bx, pw) in enumerate(columns()):
        dest = dests[bi]
        comps += picker_opener(skin, bi, bx + 12, ROUTE_BOX[0], int(pw - 24))
        bw = (pw - 66 - 12) / 3
        xs = [bx + 54 + i * (bw + 4) for i in range(3)]
        comps += chip_buttons(skin, "mix", "%s_mix" % dest, logic, xs, 179, int(bw), 34, A.CREAM, size=12, radius=7)
        for k in range(4):
            kx = bx + pw * (0.27 if k % 2 == 0 else 0.73)
            ky = ROUTE_KY[k // 2]
            file = "knob_fg_bip_%d.png" % (k + 1)
            img = skin.images.get(file) or A.knob_strip(30, A.FG_HUES[k], True, KF)
            key = "fg%d_%s" % (k + 1, dest)
            comps.append(knob(skin, file, img, 120, kx, ky, key))
            comps.append(value_label(skin, kx - 66, ky + 44, 132, 24, key, 16, A.CREAM))
    # While a picker is open ROUTE's own controls are hidden (so a tap on the panel can't
    # reach them); the picker for the bank being edited shows instead.
    for c in comps[1:]:
        c["bounds"]["additionalInvalidatingHandles"].append(PICK_CLOSED)
    comps += route_pickers(skin)
    q = [(bx - 5, 59, pw + 10, 566) for bx, pw in columns()]
    tab(skin, "ROUTE", 3, comps, q)


# ---- ROUTE's second page: four Turing X slots. Each sends X1, X2 or X3, stepped or smoothed,
# to any of ROUTE's destinations with its own depth. Source and shape are one parameter
# (xsrc: X1, X1 Smooth, X2, ...), so each chip comes in six copies, one per value, each
# setting the value that keeps the other half.
XR_SRC_Y, XR_BOX_Y, XR_KY, XR_METER_Y, XR_SHAPE_Y = 102, 172, 350, 482, 538


def xbutton(skin, on_file, on_img, off_file, off_img, bid, n, x, y, param, inval=None):
    """A radio button of `param` (value bid of n), with no Q-Link action; the key carries bid."""
    skin.image(on_file, on_img)
    skin.image(off_file, off_img)
    w, h = on_img.size
    key = skin.define("xb_%d_%d_%s" % (bid, n, on_file), [entry("Button", "Button", {
        "version": 2, "onImage": on_file, "offImage": off_file, "buttonId": bid, "numButtonsInGroup": n,
        "handleName": "Data", "gestureBehaviour": "Instant"}, 0, 0, w, h)])
    return custom(key, param, x, y, w, h, P(param), inval=inval)


def notes_card(w, l):
    """A Turing X slot sent to Notes: what plays, in place of the depth, meter and shape."""
    h = 340
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0, 0, w, h), 14, fill=A.hexc("#14181D"), outline=A.hexc(A.T_HUES[l]))
    hue = A.hexc(A.T_HUES[l])
    cx = w / 2   # a drawn note
    d.ellipse([(cx - 16) * A.S, 74 * A.S, (cx + 6) * A.S, 92 * A.S], fill=hue)
    d.rectangle([(cx + 2) * A.S, 40 * A.S, (cx + 6) * A.S, 84 * A.S], fill=hue)
    d.polygon([((cx + 2) * A.S, 40 * A.S), ((cx + 20) * A.S, 52 * A.S), ((cx + 20) * A.S, 60 * A.S),
               ((cx + 6) * A.S, 50 * A.S)], fill=hue)
    A.text(d, (w / 2, 130), "t%d + X%d PLAY NOTES" % (l + 1, l + 1), A.F("Bold", 15), A.hexc(A.T_HUES[l]), "mm", spacing=1.5)
    lines = ["EACH t%d TRIGGER STRIKES MOSC" % (l + 1), "AT X%d'S PITCH ABOVE THE ROOT" % (l + 1),
             "", "WORKS IN NOTE AND MOD", "PADS SET THE ROOT", "", "DEPTH AND SHAPE ARE NOT USED"]
    for i, t in enumerate(lines):
        A.text(d, (w / 2, 172 + i * 22), t, A.F("SemiBold", 9), A.INK_DIM if i < 5 else A.INK_FAINT, "mm", spacing=1.2)
    return A.finish(img)


def route_x_background():
    img = A.canvas(W, H, A.BG)
    A.vignette(img, A.X_HUES[1], W, H)
    d = ImageDraw.Draw(img)
    header(img, d)
    page_dots(d, 1)
    A.text(d, (1256, 30), "MARBLES' X1-X3 INTO ANY DESTINATION  \u00b7  ROUTE AGAIN: FG1-FG4", A.F("Regular", 10),
           A.INK_FAINT, "rm", spacing=1)
    for k, (bx, pw) in enumerate(columns()):
        panel(d, (bx, 64, bx + pw, 620), A.X_HUES[[0, 1, 2, 1][k]])
        A.text(d, (bx + 16, 86), "SLOT %s" % "ABCD"[k], A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
        A.text(d, (bx + pw - 16, 86), "SOURCE", A.F("SemiBold", 9), A.INK_FAINT, "rm", spacing=1.5)
        A.text(d, (bx + 16, XR_BOX_Y - 12), "DESTINATION", A.F("SemiBold", 9), A.INK_FAINT, "lm", spacing=1.5)
        A.text(d, (bx + pw / 2, 268), "Q%d  DEPTH" % (k + 1), A.F("SemiBold", 11), A.CREAM, "mm", spacing=2)
        A.knob_body(img, bx + pw / 2, XR_KY, 34)
        d = ImageDraw.Draw(img)
        A.text(d, (bx + 16, XR_METER_Y - 12), "NOW", A.F("SemiBold", 9), A.INK_FAINT, "lm", spacing=1.5)
        A.text(d, (bx + 16, XR_SHAPE_Y + 14), "SHAPE", A.F("SemiBold", 9), A.INK_FAINT, "lm", spacing=1.5)
        A.text(d, (bx + 16, 600), "ADDS TO FG1-FG4 ON THE SAME DESTINATION", A.F("Regular", 8), A.INK_FAINT, "lm",
               spacing=0.6)
    return img


def build_route_x(skin):
    comps = [image_entry(save_bg(skin, "xroute_bg.png", route_x_background()), 0, 0, W, H)]
    knob_img = A.knob_strip(34, A.CREAM, True, KF)
    for k, (bx, pw) in enumerate(columns()):
        src, dest, depth = gen_params.XSLOT_KEYS[k]
        # source chips: X1-X3, six copies each (one per value of the slot's source)
        for v in range(6):
            vis = ["IndexedEnabling/%d/6/%s" % (v, P(src))]
            for c in range(3):
                bid = 2 * c + (v & 1)
                on = A.chip(84, 34, "X%d" % (c + 1), True, A.X_HUES[c], size=13, radius=8)
                off = A.chip(84, 34, "X%d" % (c + 1), False, A.CREAM, size=13, radius=8)
                comps.append(xbutton(skin, "xsrc_%d_on.png" % c, on, "xsrc_%d_off.png" % c, off, bid, 6,
                                     bx + 16 + c * 92, XR_SRC_Y, src, inval=vis))
            for c, lab in enumerate(["STEPPED", "SMOOTH"]):
                bid = 2 * (v >> 1) + c
                on = A.chip(100, 28, lab, True, A.CREAM, size=10, radius=7)
                off = A.chip(100, 28, lab, False, A.CREAM, size=10, radius=7)
                comps.append(xbutton(skin, "xshape_%d_on.png" % c, on, "xshape_%d_off.png" % c, off, bid, 6,
                                     bx + 70 + c * 108, XR_SHAPE_Y, src, inval=vis))
        comps += picker_opener(skin, k, bx + 12, XR_BOX_Y, int(pw - 24), dest_key=dest, handle=XPICK)
        nx = len(OPTS[dest])
        not_notes = "RangedEnabling/0/%d/%d/%s" % (nx - 2, nx, P(dest))
        is_notes = "IndexedEnabling/%d/%d/%s" % (nx - 1, nx, P(dest))
        first_mod = len(comps)
        comps.append(knob(skin, "knob_xroute.png", knob_img, KF, bx + pw / 2, XR_KY, depth))
        comps.append(value_label(skin, bx + pw / 2 - 66, XR_KY + 62, 132, 28, depth, 18, A.CREAM))
        # the source now (with Live View), and when it steps
        mw = int(pw - 32)
        for l in range(3):
            vis = ["RangedEnabling/%d/%d/6/%s" % (2 * l, 2 * l + 1, P(src))]
            strip_img = A.strip(lambda f, l=l: A.mrb_meter_frame(mw, 12, f, 33, A.X_HUES[l]), 33, mw, 12)
            comps.append(view(skin, "xmeter_%d.png" % l, strip_img, 33, bx + 16, XR_METER_Y, "mrb_x%d" % (l + 1),
                              inval=vis))
            note = A.canvas(mw, 16)
            A.text(ImageDraw.Draw(note), (0, 8), "X%d \u00b7 STEPS WITH t%d%s" % (l + 1, l + 1, " (EVERY CLOCK)" if l == 1 else ""),
                   A.F("SemiBold", 9), A.hexc(A.X_HUES[l]), "lm", spacing=1.2)
            comps.append(image_entry(skin.image("xnote_%d.png" % l, A.finish(note)), bx + 16, XR_METER_Y + 22, mw, 16,
                                     inval=vis))
        for c in comps[first_mod:]:
            c["bounds"]["additionalInvalidatingHandles"].append(not_notes)
        # Notes: the output plays MOSC instead (one card per source output)
        for l in range(3):
            card = notes_card(int(pw - 24), l)
            comps.append(image_entry(skin.image("xnotes_card_%d.png" % l, card), bx + 12, 252, card.width, card.height,
                                     inval=[is_notes, "RangedEnabling/%d/%d/6/%s" % (2 * l, 2 * l + 1, P(src))]))
    for c in comps[1:]:
        c["bounds"]["additionalInvalidatingHandles"].append(XPICK_CLOSED)
    comps += route_pickers(skin, xslots=True)
    q = [(18, 254, 1244, 196)]   # one bank: the four depth knobs
    tab(skin, "ROUTE", 3, comps, q, sub=1)


# ============================================================ MRBLES
SEQ = (24, 58, 1000, 236)          # sequence panel
GX0, CW = 82, 56                   # first step column, column width (16 columns)
COL_Y, COL_H = 90, 136             # step column strips
PY0, PY1 = 98, 168                 # pitch rows (page)
T_ROWS = [(178, 188), (194, 204), (210, 220)]   # t1-t3's trigger lanes (page)
TY0, TY1 = T_ROWS[0][0], T_ROWS[-1][1]
DIST = (1024, 94, 218, 82)
KEYS = (1024, 188, 218, 38)
MRB_ROWS = [296, 406, 516]         # row label y; panels from +12 to +102


def mrb_header_layout():
    """x positions of the header button groups, right-aligned (label, keys, widths)."""
    groups = [("TURING", "mrb_on", ["OFF", "NOTE", "MOD"], 60), ("CLOCK", "mrb_clock", ["MPC", "FREE"], 62),
              ("RANGE", "mrb_trange", ["\u00f74", "\u00d71", "\u00d74"], 46)]
    probe = ImageDraw.Draw(A.canvas(10, 10))
    x = 1256
    out = []
    for label, key, opts, w in reversed(groups):
        total = len(opts) * w + (len(opts) - 1) * 4
        x0 = x - total
        out.append((label, key, opts, w, x0))
        x = x0 - 10 - probe.textlength(label, font=A.F("SemiBold", 11)) / A.S - 30
    return list(reversed(out))


MRB_PANELS = [
    [("RATE", "mrb_rate", "CLOCK SPEED", False), ("BIAS", "mrb_tbias", "HOW OFTEN", True),
     ("JITTER", "mrb_jitter", "TIMING DRIFT", False), ("GATE", "mrb_gate", "NOTE LENGTH", False)],
    [("SPREAD", "mrb_spread", "HOW WIDE", False), ("BIAS", "mrb_xbias", "LOW TO HIGH", True),
     ("STEPS", "mrb_steps", "SMOOTH TO SCALE", False), ("RANGE", "mrb_range", "OCTAVES", False)],
    [("D\u00c9J\u00c0 VU", "mrb_dejavu", "RANDOM TO LOOP", False), ("LENGTH", "mrb_length", "LOOP STEPS", False),
     None, None],
]
MRB_ROW_NAMES = [("t \u00b7 TRIGGERS", A.T_HUE), ("X \u00b7 PITCH", A.X_HUE), ("D\u00c9J\u00c0 VU", A.DV_HUE)]


def mrb_background():
    img = A.canvas(W, H, A.BG)
    A.vignette(img, A.DV_HUE, W, H)
    d = ImageDraw.Draw(img)
    header(img, d)
    for label, key, opts, w, x0 in mrb_header_layout():
        A.text(d, (x0 - 10, 28), label, A.F("SemiBold", 11), A.INK_DIM, "rm", spacing=2)
    # sequence panel
    A.rrect(d, SEQ, 16, fill=A.DISPLAY, outline=A.LINE)
    A.text(d, (SEQ[0] + 16, SEQ[1] + 14), "SEQUENCE", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    gx1 = GX0 + 16 * CW
    for r in range(0, 25, 4):
        y = PY1 - (PY1 - PY0) * r / 24
        d.line([(GX0 * A.S, y * A.S), (gx1 * A.S, y * A.S)], fill=A.hexc("#262B32" if r % 12 == 0 else "#181C21"), width=A.S)
    for k in range(17):
        x = GX0 + k * CW
        d.line([(x * A.S, (PY0 - 6) * A.S), (x * A.S, TY1 * A.S)], fill=A.hexc("#14171B"), width=A.S)
    A.text(d, (GX0 - 12, PY0 + 2), "HIGH", A.F("SemiBold", 9), A.INK_FAINT, "rm", spacing=1)
    A.text(d, (GX0 - 12, PY1), "ROOT", A.F("SemiBold", 9), A.INK_FAINT, "rm", spacing=1)
    for l in range(3):
        A.text(d, (SEQ[0] + 16, (PY0 + PY1) / 2 - 8 + l * 14), "X%d" % (l + 1), A.F("Bold", 11), A.hexc(A.X_HUES[l]), "lm")
        ty0, ty1 = T_ROWS[l]
        A.text(d, (SEQ[0] + 16, (ty0 + ty1) / 2), "t%d" % (l + 1), A.F("Bold", 11), A.hexc(A.T_HUES[l]), "lm")
        for k in range(16):   # the lane's empty slots
            cx = GX0 + k * CW + CW / 2
            A.rrect(d, (cx - CW * 0.3, (ty0 + ty1) / 2 - 1, cx + CW * 0.3, (ty0 + ty1) / 2 + 1), 1,
                    fill=A.hexc("#1E2329"))
    # distribution panel
    A.rrect(d, (1010, 58, 1256, 236), 12, fill=A.hexc("#111418"), outline=A.LINE)
    A.text(d, (1024, 76), "DISTRIBUTION", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    d.line([(DIST[0] * A.S, (DIST[1] + DIST[3]) * A.S), ((DIST[0] + DIST[2]) * A.S, (DIST[1] + DIST[3]) * A.S)],
           fill=A.LINE, width=A.S)
    # rows of compact panels
    for r, y in enumerate(MRB_ROWS):
        name, hue = MRB_ROW_NAMES[r]
        A.text(d, (26, y), name, A.F("SemiBold", 10), A.hexc(hue), "lm", spacing=2)
        for i, p in enumerate(MRB_PANELS[r]):
            bx, pw = columns()[i]
            A.rrect(d, (bx, y + 12, bx + pw, y + 102), 12, fill=A.PANEL, outline=A.LINE)
            if p is None:
                continue
            lab, key, sub, bip = p
            cy = y + 57
            A.knob_body(img, bx + 44, cy, 22)
            d = ImageDraw.Draw(img)
            A.text(d, (bx + 86, cy - 14), lab, A.F("SemiBold", 12), A.INK_DIM, "lm", spacing=2)
            A.text(d, (bx + pw - 14, cy - 14), "Q%d" % (i + 1), A.F("Bold", 10), A.hexc(hue), "rm")
            A.text(d, (bx + pw - 14, cy + 13), sub, A.F("Regular", 10), A.INK_FAINT, "rm", spacing=1)
    A.text(d, (columns()[2][0] + 2, MRB_ROWS[2]), "TOUCH", A.F("SemiBold", 10), A.INK_FAINT, "lm", spacing=2)
    return img


LEG_X = 150


def chip_w(d, lab):
    return d.textlength(lab, font=A.F("SemiBold", 9)) / A.S + len(lab) * 1.0 + 20


def legend_chip(d, x, lab, hue, dim=False):
    w = chip_w(d, lab)
    A.rrect(d, (x, 4, x + w, 22), 9, fill=A.hexc("#14181D"), outline=A.hexc(hue) if not dim else A.LINE)
    A.text(d, (x + w / 2, 13), lab, A.F("SemiBold", 9), A.hexc(hue) if not dim else A.INK_FAINT, "mm", spacing=1)
    return x + w + 8


def mrb_legends():
    """The sequence panel's legend, one picture per TURING mode and polyphony."""
    out = []
    lw = SEQ[2] - 14 - LEG_X
    arrow = "\u2192"

    def strip(chips, note):
        img = A.canvas(lw, 26)
        d = ImageDraw.Draw(img)
        x = lw
        # right-aligned: measure first
        widths = [chip_w(d, c[0]) + 8 for c in chips]
        x = lw - sum(widths) + 8
        A.text(d, (x - 6, 13), note, A.F("SemiBold", 9), A.INK_FAINT, "rm", spacing=1.2)
        for lab, hue, dim in chips:
            x = legend_chip(d, x, lab, hue, dim)
        return A.finish(img)

    voice = lambda l: ("t%d + X%d  %s  VOICE %d" % (l + 1, l + 1, arrow, l + 1), A.T_HUES[l], False)
    route = lambda ls: (" \u00b7 ".join("X%d" % (l + 1) for l in ls) + "  %s  ROUTE X" % arrow, A.INK_DIM_HEX, True)
    for poly, lanes in enumerate([1, 2, 3]):
        chips = [voice(l) for l in range(lanes)]
        if lanes < 3:
            chips.append(route(range(lanes, 3)))
        note = "NOTE \u00b7 POLY %s:" % ["1", "2", "4"][poly]
        if lanes == 1:
            chips[0] = ("t1 + X1  %s  NOTES" % arrow, A.T_HUES[0], False)
        out.append(("mrb_leg_n%d.png" % poly, strip(chips, note),
                    ["IndexedEnabling/1/3/%s" % P("mrb_on"), "IndexedEnabling/%d/3/%s" % (poly, P("poly"))]))
    out.append(("mrb_leg_mod.png", strip([("X1 \u00b7 X2 \u00b7 X3  %s  ROUTE \u00b7 TURING X" % arrow, A.CREAM, False),
                                          ("SLOTS SET TO NOTES PLAY", A.T_HUE, False)],
                                         "MOD:"), ["IndexedEnabling/2/3/%s" % P("mrb_on")]))
    out.append(("mrb_leg_off.png", strip([], "16-STEP RING"), ["IndexedEnabling/0/3/%s" % P("mrb_on")]))
    return out


def build_mrbles(skin):
    comps = [image_entry(save_bg(skin, "mrb_bg.png", mrb_background()), 0, 0, W, H)]
    # header buttons
    for label, key, opts, w, x0 in mrb_header_layout():
        xs = [x0 + i * (w + 4) for i in range(len(opts))]
        comps += chip_buttons(skin, "mrbh_" + key, key, opts, xs, 10, w, 36, A.CREAM, size=13, radius=8)
    # sequence: deja vu band, step columns, current step
    sw = 16 * CW
    comps.append(view(skin, "mrb_loop.png", A.strip(lambda f: A.mrb_loop_frame(sw, 18, CW, f), 257, sw, 18), 257,
                      GX0, 66, "mrb_loop"))
    for l in range(3):
        ty0, ty1 = T_ROWS[l]
        n = 26 if l else 51
        col = A.strip(lambda f, l=l, ty0=ty0, ty1=ty1: A.mrb_column_frame(
            CW, COL_H, f, PY0 - COL_Y, PY1 - COL_Y, ty0 - COL_Y, ty1 - COL_Y, l), n, CW, COL_H)
        for k in range(16):
            key = "mrb_col%d" % (k + 1) if l == 0 else "mrb_l%d_%d" % (l + 1, k + 1)
            comps.append(view(skin, "mrb_col.png" if l == 0 else "mrb_lane%d.png" % (l + 1), col, n,
                              GX0 + k * CW, COL_Y, key))
    # which output plays which voice: by TURING's mode and the polyphony
    for f, img, inv in mrb_legends():
        comps.append(image_entry(skin.image(f, img), LEG_X, SEQ[1] + 4, img.width, img.height, inval=inv))
    comps.append(view(skin, "mrb_head.png", A.strip(lambda f: A.mrb_head_frame(sw, 144, CW, f), 17, sw, 144), 17,
                      GX0, 84, "mrb_head"))
    # distribution and scale
    comps.append(view(skin, "mrb_dist.png", A.strip(lambda f: A.mrb_dist_frame(DIST[2], DIST[3], (f // 8) / 7, (f % 8) / 7),
                                                     64, DIST[2], DIST[3]), 64, DIST[0], DIST[1], "mrb_dist"))
    for i in range(6):
        file = skin.image("mrb_keys_%d.png" % i, A.finish(A.mrb_keyboard(KEYS[2], KEYS[3], i)))
        comps.append(image_entry(file, KEYS[0], KEYS[1], KEYS[2], KEYS[3],
                                 inval=["IndexedEnabling/%d/6/%s" % (i, P("mrb_scale"))]))
    # mode and scale buttons
    xs = [24 + i * 100 for i in range(6)]
    comps += chip_buttons(skin, "mrbm", "mrb_tmode", ["COIN", "CLUSTERS", "DRUMS", "DIVIDE", "3 STATES", "MARKOV"],
                          xs, 244, 96, 34, A.T_HUE, size=11, radius=8)
    xs = [1256 - (6 - i) * 100 + 4 for i in range(6)]
    comps += chip_buttons(skin, "mrbs", "mrb_scale", [n for n, _ in A.MRB_SCALES], xs, 244, 96, 34, A.X_HUE,
                          size=11, radius=8)
    # knobs and values
    hues = [A.T_HUE, A.X_HUE, A.DV_HUE]
    for r, y in enumerate(MRB_ROWS):
        for i, p in enumerate(MRB_PANELS[r]):
            if p is None:
                continue
            lab, key, sub, bip = p
            bx, pw = columns()[i]
            cy = y + 57
            file = "knob_mrb_%d_%s.png" % (r, "bip" if bip else "uni")
            img = skin.images.get(file) or A.knob_strip(22, hues[r], bip, KF)
            comps.append(knob(skin, file, img, 127, bx + 44, cy, key))
            comps.append(value_label(skin, bx + 86, cy - 2, pw - 190, 28, key, 17, A.CREAM, "left verticallyCentred"))
    # deja vu on/off for each section (Marbles' two deja vu buttons)
    for i, (key, lab, hue) in enumerate([("mrb_dv_t", "LOCK t", A.T_HUE), ("mrb_dv_x", "LOCK X", A.X_HUE)]):
        bx, pw = columns()[2 + i]
        w = int(pw - 32)
        on = A.chip(w, 46, lab + "  \u00b7  ON", True, hue, size=14, radius=10)
        off = A.chip(w, 46, lab + "  \u00b7  OFF", False, hue, size=14, radius=10)
        comps.append(toggle(skin, "%s_on.png" % key, on, "%s_off.png" % key, off, bx + 16, MRB_ROWS[2] + 34, key))
    q = [(18, y + 8, 1244, 95) for y in MRB_ROWS[:2]] + [(18, MRB_ROWS[2] + 8, columns()[1][0] + columns()[1][1] - 12, 95)]
    tab(skin, "TURING", 4, comps, q)


# ============================================================ RIPLE
RESP = (24, 58, 1080, 236)
GRAPH = (68, 96, 992, 100)          # x, y, w, h of the response graph (curve strips)
RV_FREQ, RV_RES, SW_N = 12, 3, 12   # must match mates_core.h
RPL_ROWS = [290, 400, 510]
LEFT_W = 236
KX0 = 24 + LEFT_W + 10
KW = (1256 - KX0 - 3 * 10) / 4
RPL_PANELS = [
    ("FLTR \u00b7 FILTER", A.FILT_HUE, [("FREQ", "rpl_freq", "CUTOFF", False), ("RES", "rpl_res", "TO SELF-OSC.", False),
                                         ("DRIVE", "rpl_drive", "SATURATION", False), ("MIX", "rpl_mix", "DRY TO WET", False)]),
    ("FG A", A.FGA_HUE, [("RISE", "rpa_attack", "ON EACH NOTE", False), ("FALL", "rpa_decay", "", False),
                         ("SLOPE", "rpa_slope", "CURVE", True), ("DEPTH", "rpa_depth", "INTO DEST", True)]),
    ("FG B", A.FGB_HUE, [("RISE", "rpb_attack", "ON EACH NOTE", False), ("FALL", "rpb_decay", "", False),
                         ("SLOPE", "rpb_slope", "CURVE", True), ("DEPTH", "rpb_depth", "INTO DEST", True)]),
]


def right_groups(groups):
    """x positions of right-aligned header button groups: (label, key, opts, width, x0)."""
    probe = ImageDraw.Draw(A.canvas(10, 10))
    x = 1256
    out = []
    for label, key, opts, w in reversed(groups):
        total = len(opts) * w + (len(opts) - 1) * 4
        x0 = x - total
        out.append((label, key, opts, w, x0))
        x = x0 - 10 - probe.textlength(label, font=A.F("SemiBold", 11)) / A.S - 30
    return list(reversed(out))


RPL_HEADER = [("FLTR", "rpl_on", ["BYPASS", "ON"], 80), ("KEY TRACK", "rpl_key", ["OFF", "50%", "100%"], 58)]


def rpl_background():
    img = A.canvas(W, H, A.BG)
    A.vignette(img, A.FILT_HUE, W, H)
    d = ImageDraw.Draw(img)
    header(img, d)
    for label, key, opts, w, x0 in right_groups(RPL_HEADER):
        A.text(d, (x0 - 10, 28), label, A.F("SemiBold", 11), A.INK_DIM, "rm", spacing=2)
    # response graph
    A.rrect(d, RESP, 16, fill=A.DISPLAY, outline=A.LINE)
    A.text(d, (RESP[0] + 16, RESP[1] + 14), "RESPONSE", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    gx, gy, gw, gh = GRAPH
    import math
    fx = lambda f: gx + gw * math.log(f / A.F_MIN) / math.log(A.F_MAX / A.F_MIN)
    fy = lambda db: gy + gh * (A.DB_TOP - db) / (A.DB_TOP - A.DB_BOT)
    for f in [50, 100, 200, 500, 1000, 2000, 5000, 10000]:
        X = fx(f)
        d.line([(X * A.S, gy * A.S), (X * A.S, (gy + gh) * A.S)], fill=A.hexc("#1C2026"), width=A.S)
        A.text(d, (X, gy + gh + 12), ("%dk" % (f // 1000)) if f >= 1000 else str(f), A.F("SemiBold", 9), A.INK_FAINT, "mm")
    for db in [12, 0, -12, -24]:
        Y = fy(db)
        d.line([(gx * A.S, Y * A.S), ((gx + gw) * A.S, Y * A.S)], fill=A.hexc("#262B32" if db == 0 else "#181C21"), width=A.S)
        A.text(d, (gx - 8, Y), ("%+d" % db) if db else "0", A.F("SemiBold", 9), A.INK_FAINT, "rm")
    # signal chain
    box = (1090, 58, 1256, 236)
    A.rrect(d, box, 12, fill=A.hexc("#111418"), outline=A.LINE)
    A.text(d, (box[0] + 14, box[1] + 18), "SIGNAL CHAIN", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    stages = [("MOSC", "#57D98A", False), ("FLTR", A.FILT_HUE, True),
              ("GRAIN", A.GRN_HUE, False), ("REVERB", A.INK_DIM_HEX, False), ("OUT", A.CREAM, False)]
    top, bot = box[1] + 36, box[3] - 12
    hgt = (bot - top - 4 * 6) / 5
    cx = (box[0] + box[2]) / 2
    for i, (nm, hue, lit) in enumerate(stages):
        yy = top + i * (hgt + 6)
        A.rrect(d, (box[0] + 14, yy, box[2] - 14, yy + hgt), 7, fill=A.hexc(hue) if lit else A.hexc("#0F1215"),
                outline=None if lit else A.LINE)
        A.text(d, (cx, yy + hgt / 2), nm, A.F("SemiBold", 11), A.BG if lit else A.hexc(hue), "mm", spacing=2)
        if i < len(stages) - 1:
            ay = yy + hgt + 3
            d.polygon([((cx - 4) * A.S, (ay - 2) * A.S), ((cx + 4) * A.S, (ay - 2) * A.S), (cx * A.S, (ay + 3) * A.S)],
                      fill=A.INK_FAINT)
    A.text(d, (28, 261), "MODE", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    A.text(d, (1252, 261), "TAPPED AS ON THE MODULE: BAND 2-POLE \u00b7 LOW 2-POLE \u00b7 LOW 4-POLE \u00b7 HIGH 2-POLE",
           A.F("Regular", 9), A.INK_FAINT, "rm", spacing=1)
    # rows
    for r, y in enumerate(RPL_ROWS):
        name, hue, panels = RPL_PANELS[r]
        A.text(d, (26, y + 4), name, A.F("SemiBold", 10), A.hexc(hue), "lm", spacing=2)
        A.rrect(d, (24, y + 14, 24 + LEFT_W, y + 104), 12, fill=A.PANEL, outline=A.LINE)
        if r == 0:
            A.knob_body(img, 24 + 50, y + 59, 20)
            d = ImageDraw.Draw(img)
            A.text(d, (24 + 86, y + 45), "FM", A.F("SemiBold", 12), A.INK_DIM, "lm", spacing=2)
            A.text(d, (24 + LEFT_W - 14, y + 45), "FROM FG B", A.F("Regular", 9), A.INK_FAINT, "rm", spacing=1)
        else:
            A.rrect(d, (36, y + 22, 76, y + 40), 5, fill=A.hexc(hue))
            A.text(d, (56, y + 31), name, A.F("Bold", 10), A.BG, "mm", spacing=1)
            A.rrect(d, (36, y + 46, 24 + LEFT_W - 12, y + 78), 7, fill=A.DISPLAY, outline=A.LINE)
        for i, (lab, key, sub, bip) in enumerate(panels):
            bx = KX0 + i * (KW + 10)
            A.rrect(d, (bx, y + 14, bx + KW, y + 104), 12, fill=A.PANEL, outline=A.LINE)
            cy = y + 59
            A.knob_body(img, bx + 44, cy, 22)
            d = ImageDraw.Draw(img)
            A.text(d, (bx + 86, cy - 14), lab, A.F("SemiBold", 12), A.INK_DIM, "lm", spacing=2)
            A.text(d, (bx + KW - 14, cy - 14), "Q%d" % (i + 1), A.F("Bold", 10), A.hexc(hue), "rm")
            if sub:
                A.text(d, (bx + KW - 14, cy + 13), sub, A.F("Regular", 10), A.INK_FAINT, "rm", spacing=1)
    return img


def build_riple(skin):
    comps = [image_entry(save_bg(skin, "rpl_bg.png", rpl_background()), 0, 0, W, H)]
    for label, key, opts, w, x0 in right_groups(RPL_HEADER):
        xs = [x0 + i * (w + 4) for i in range(len(opts))]
        comps += chip_buttons(skin, "rplh_" + key, key, opts, xs, 10, w, 36, A.CREAM, size=13, radius=8)
    gx, gy, gw, gh = GRAPH
    n = RV_FREQ * RV_RES
    for m, mode in enumerate(A.RIPLE_MODES):
        def curve(f, mode=mode):
            fbin, rbin = f // RV_RES, f % RV_RES
            fc = A.F_MIN * (A.F_MAX / A.F_MIN) ** (fbin / (RV_FREQ - 1))
            return A.riple_curve_frame(gw, gh, fc, rbin / (RV_RES - 1), mode, A.FILT_HUE)
        comps.append(view(skin, "rpl_curve_%d.png" % m, A.strip(curve, n, gw, gh), n, gx, gy, "rpl_view",
                          inval=["IndexedEnabling/%d/4/%s" % (m, P("rpl_mode"))]))
    comps.append(view(skin, "rpl_cutoff.png", A.strip(lambda f: A.riple_cutoff_frame(gw, gh, f / 23, A.FILT_HUE), 24, gw, gh),
                      24, gx, gy, "rpl_freq"))
    ns = 1 + SW_N * SW_N
    comps.append(view(skin, "rpl_sweep.png", A.strip(lambda f: A.riple_sweep_frame(gw, 12, f, SW_N, A.FGA_HUE), ns, gw, 12),
                      ns, gx, 80, "rpl_sweep"))
    xs = [84 + i * 104 for i in range(4)]
    comps += chip_buttons(skin, "rplm", "rpl_mode", A.RIPLE_MODES, xs, 244, 100, 34, A.FILT_HUE, size=13, radius=8)
    # FM (touch) in the filter row
    y = RPL_ROWS[0]
    img = skin.images.get("knob_rpl_fm.png") or A.knob_strip(20, A.FGB_HUE, True, KF)
    comps.append(knob(skin, "knob_rpl_fm.png", img, 127, 24 + 50, y + 59, "rpl_fm"))
    comps.append(value_label(skin, 24 + 86, y + 58, 110, 26, "rpl_fm", 17, A.CREAM, "left verticallyCentred"))
    # FG A / FG B: shape, LOOP, destination
    for r, (tag, hue) in enumerate([("rpa", A.FGA_HUE), ("rpb", A.FGB_HUE)], start=1):
        y = RPL_ROWS[r]
        on = A.chip(70, 22, "LOOP", True, hue, size=10, radius=6)
        off = A.chip(70, 22, "LOOP", False, hue, size=10, radius=6)
        comps.append(toggle(skin, "%s_loop_on.png" % tag, on, "%s_loop_off.png" % tag, off, 24 + LEFT_W - 82, y + 20,
                            "%s_loop" % tag))
        sw, sh = LEFT_W - 36, 28
        ns = SH_RF * SH_FILL * SH_SL   # mates_core.h's display_shape

        def shape(k, hue=hue, sw=sw):
            sl, fill_i, rf = k % SH_SL, (k // SH_SL) % SH_FILL, k // (SH_SL * SH_FILL)
            return A.fg_shape_frame(sw, sh, rf / (SH_RF - 1), sl / (SH_SL - 1) * 2 - 1, hue,
                                    fill=0.06 + 0.94 * fill_i / (SH_FILL - 1), top=4, bottom=4)
        comps.append(view(skin, "%s_shape.png" % tag, A.strip(shape, ns, sw, sh), ns, 42, y + 48, "%s_shape" % tag))
        bw = int((LEFT_W - 24 - 8) / 3)
        xs = [36 + i * (bw + 4) for i in range(3)]
        comps += chip_buttons(skin, "%s_dest" % tag, "%s_dest" % tag, ["FREQ", "RES", "DRIVE"], xs, y + 82, bw, 18, hue,
                              size=9, radius=5)
    # knobs
    for r, y in enumerate(RPL_ROWS):
        name, hue, panels = RPL_PANELS[r]
        for i, (lab, key, sub, bip) in enumerate(panels):
            bx = KX0 + i * (KW + 10)
            file = "knob_rpl_%d_%s.png" % (r, "bip" if bip else "uni")
            img = skin.images.get(file) or A.knob_strip(22, hue, bip, KF)
            comps.append(knob(skin, file, img, 127, bx + 44, y + 59, key))
            comps.append(value_label(skin, bx + 86, y + 57, KW - 160, 28, key, 17, A.CREAM, "left verticallyCentred"))
    q = [(KX0 - 6, y + 8, 1262 - KX0 + 6, 95) for y in RPL_ROWS]
    tab(skin, "FLTR", 1, comps, q)


# ============================================================ GRAIN
GRN_ROWS = [282, 396, 510]
GRN_CLOUD = (24, 58, 1080, 272)
GRN_GRAPH = (72, 88, 960, 160)      # x, y, w, h of the cloud strips
GR_T, GR_TR, GR_SZ, GR_PR = 5, 2, 3, 2   # must match mates_core.h
GRN_QUALITY = ["HI-FI", "LO-FI", "CLEAN TAPE", "DIRTY TAPE"]
GRN_BUFFER_S = [4.35, 5.80, 11.61, 17.41]  # seconds held at each quality (tings_core.h)
GRN_SEED = ["NOTE", "MPC CLOCK", "LATCHED"]
GRN_PANELS = [
    ("GRAINS", A.GRN_HUE, [("TIME", "grn_time", "HOW FAR BACK", False), ("SIZE", "grn_size", "GRAIN LENGTH", False),
                           ("SHAPE", "grn_shape", "ENVELOPE", False), ("PITCH", "grn_pitch", "TRANSPOSE", True)]),
    ("RANDOM", A.GRN_RND_HUE, [("TIME ±", "grn_time_rnd", "SCATTER", True), ("SIZE ±", "grn_size_rnd", "", True),
                               ("SHAPE ±", "grn_shape_rnd", "", True), ("PITCH ±", "grn_pitch_rnd", "", True)]),
    ("MIX", A.GRN_MIX_HUE, [("DENSITY", "grn_density", "", True), ("FEEDBACK", "grn_feedback", "RE-GRAIN", False),
                            ("DRY/WET", "grn_mix", "", False), ("REVERB", "spring", "SAME AS MOSC", False)]),
]
GRN_HEADER = [("FREEZE", "grn_freeze", ["OFF", "ON"], 52), ("GRAIN", "grn_on", ["BYPASS", "ON"], 80)]


def grn_quality_marks(d, quality):
    """What GRAIN's quality changes on the page: the buffer length, and the time axis."""
    A.text(d, (GRN_CLOUD[2] - 16, GRN_CLOUD[1] + 16), "%s  ·  BUFFER %.1f S" % (GRN_QUALITY[quality], GRN_BUFFER_S[quality]),
           A.F("SemiBold", 10), A.hexc(A.GRN_HUE), "rm", spacing=1.5)
    gx, gy, gw, gh = GRN_GRAPH
    secs = GRN_BUFFER_S[quality]
    step = 1 if secs < 7 else 2 if secs < 13 else 4
    k = 0
    while k <= secs:
        X = gx + gw - 4 - (gw - 8) * k / secs
        d.line([(X * A.S, gy * A.S), (X * A.S, (gy + gh) * A.S)], fill=A.hexc("#181C21"), width=A.S)
        A.text(d, (X, gy + gh + 12), "NOW" if k == 0 else "-%d s" % k, A.F("SemiBold", 9),
               A.hexc(A.GRN_HUE) if k == 0 else A.INK_FAINT, "mm")
        k += step


def grn_quality_overlay(quality):
    """grn_quality_marks on their own, cropped to the cloud box (one small picture per quality)."""
    img = A.canvas(W, H)
    grn_quality_marks(ImageDraw.Draw(img), quality)
    gx, gy, gw, gh = GRN_GRAPH
    box = (int(GRN_CLOUD[0]), int(GRN_CLOUD[1]), int(GRN_CLOUD[2]), int(gy + gh + 22))
    return A.finish(img).crop(box), box


def grn_background(quality=None):
    img = A.canvas(W, H, A.BG)
    A.vignette(img, A.GRN_HUE, W, H)
    d = ImageDraw.Draw(img)
    header(img, d)
    for label, key, opts, w, x0 in right_groups(GRN_HEADER):
        A.text(d, (x0 - 10, 28), label, A.F("SemiBold", 11), A.INK_DIM, "rm", spacing=2)
    # the cloud: the buffer's waveform, its time axis (the quality sets how long it is)
    A.rrect(d, GRN_CLOUD, 16, fill=A.DISPLAY, outline=A.LINE)
    A.text(d, (GRN_CLOUD[0] + 16, GRN_CLOUD[1] + 16), "GRAIN CLOUD", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    gx, gy, gw, gh = GRN_GRAPH
    mid = gy + gh / 2 + 4
    import numpy as np
    rng = np.random.default_rng(3)
    n = 640
    env = np.abs(np.sin(np.linspace(0, 9.5, n))) ** 2 * 0.8 + 0.2
    amp = env * (0.4 + 0.6 * rng.random(n))
    for i in range(n):
        X = gx + gw * i / (n - 1)
        a = amp[i] * 24
        d.line([(X * A.S, (mid - a) * A.S), (X * A.S, (mid + a) * A.S)], fill=A.hexc("#20252D"), width=A.S)
    if quality is not None:
        grn_quality_marks(d, quality)
    for st, lab in [(24, "+24"), (12, "+12"), (0, "0"), (-12, "-12"), (-24, "-24")]:
        Y = mid - st / 24 * (gh / 2 - 14)
        A.text(d, (gx - 10, Y), lab, A.F("SemiBold", 9), A.INK_FAINT, "rm")
    A.text(d, (gx - 10, gy + 2), "ST", A.F("SemiBold", 8), A.INK_FAINT, "rm", spacing=1)
    X = gx + gw - 4
    d.line([(X * A.S, gy * A.S), (X * A.S, (gy + gh) * A.S)], fill=A.hexc(A.GRN_HUE, 200), width=2 * A.S)
    # signal chain
    box = (1090, 58, 1256, 272)
    A.rrect(d, box, 12, fill=A.hexc("#111418"), outline=A.LINE)
    A.text(d, (box[0] + 14, box[1] + 18), "SIGNAL CHAIN", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
    stages = [("MOSC", "#57D98A", False), ("FLTR", A.FILT_HUE, False),
              ("GRAIN", A.GRN_HUE, True), ("REVERB", A.INK_DIM_HEX, False), ("OUT", A.CREAM, False)]
    top, bot = box[1] + 36, box[3] - 12
    hgt = (bot - top - 4 * 6) / 5
    cx = (box[0] + box[2]) / 2
    for i, (nm, hue, lit) in enumerate(stages):
        yy = top + i * (hgt + 6)
        A.rrect(d, (box[0] + 14, yy, box[2] - 14, yy + hgt), 7, fill=A.hexc(hue) if lit else A.hexc("#0F1215"),
                outline=None if lit else A.LINE)
        A.text(d, (cx, yy + hgt / 2), nm, A.F("SemiBold", 11), A.BG if lit else A.hexc(hue), "mm", spacing=2)
        if i < len(stages) - 1:
            ay = yy + hgt + 3
            d.polygon([((cx - 4) * A.S, (ay - 2) * A.S), ((cx + 4) * A.S, (ay - 2) * A.S), (cx * A.S, (ay + 3) * A.S)],
                      fill=A.INK_FAINT)
    # rows
    for r, y in enumerate(GRN_ROWS):
        name, hue, panels = GRN_PANELS[r]
        A.text(d, (26, y + 4), name, A.F("SemiBold", 10), A.hexc(hue), "lm", spacing=2)
        A.rrect(d, (24, y + 14, 24 + LEFT_W, y + 106), 12, fill=A.PANEL, outline=A.LINE)
        if r == 0:
            A.text(d, (38, y + 32), "SEED", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
            A.text(d, (24 + LEFT_W - 14, y + 32), "WHAT FIRES GRAINS", A.F("Regular", 9), A.INK_FAINT, "rm", spacing=1)
            A.text(d, (38, y + 94), "DENSITY AT NOON: ONE GRAIN PER SEED", A.F("Regular", 8), A.INK_FAINT, "lm", spacing=0.5)
        elif r == 1:
            A.text(d, (38, y + 32), "RANDOMISE", A.F("SemiBold", 11), A.hexc(A.GRN_RND_HUE), "lm", spacing=2)
            lines = ["HOW MUCH EACH GRAIN WANDERS", "FROM THE KNOB ABOVE IT.", "RIGHT OF NOON: EVERY GRAIN",
                     "LEFT OF NOON: SOME GRAINS"]
            for i, ln in enumerate(lines):
                A.text(d, (38, y + 52 + i * 13), ln, A.F("Regular", 9), A.INK_DIM if i < 2 else A.INK_FAINT, "lm", spacing=1)
        else:
            A.text(d, (38, y + 32), "QUALITY", A.F("SemiBold", 11), A.INK_DIM, "lm", spacing=2)
        for i, (lab, key, sub, bip) in enumerate(panels):
            bx = KX0 + i * (KW + 10)
            A.rrect(d, (bx, y + 14, bx + KW, y + 106), 12, fill=A.PANEL, outline=A.LINE)
            cy = y + 60
            A.knob_body(img, bx + 44, cy, 22)
            d = ImageDraw.Draw(img)
            A.text(d, (bx + 86, cy - 14), lab, A.F("SemiBold", 12), A.INK_DIM, "lm", spacing=2)
            A.text(d, (bx + KW - 14, cy - 14), "Q%d" % (i + 1), A.F("Bold", 10), A.hexc(hue), "rm")
            if sub:
                A.text(d, (bx + KW - 14, cy + 13), sub, A.F("Regular", 10), A.INK_FAINT, "rm", spacing=1)
    return img


def build_grain(skin):
    comps = []
    comps.append(image_entry(save_bg(skin, "grn_bg.png", grn_background()), 0, 0, W, H))
    for q in range(4):
        ov, box = grn_quality_overlay(q)
        comps.append(image_entry(skin.image("grn_q_%d.png" % q, ov), box[0], box[1], ov.width, ov.height,
                                 inval=["IndexedEnabling/%d/4/%s" % (q, P("grn_quality"))]))
    for label, key, opts, w, x0 in right_groups(GRN_HEADER):
        xs = [x0 + i * (w + 4) for i in range(len(opts))]
        comps += chip_buttons(skin, "grnh_" + key, key, opts, xs, 10, w, 36,
                              A.GRN_HUE if key == "grn_freeze" else A.CREAM, size=13, radius=8)
    # the cloud: one strip per grain length x pitch scatter, one frame per time x time scatter
    gx, gy, gw, gh = GRN_GRAPH
    n = 1 + GR_T * GR_TR
    for si in range(GR_SZ):
        for pi in range(GR_PR):
            def frame(f, si=si, pi=pi):
                if f == 0:
                    return A.grain_cloud_frame(gw, gh, 0, 0, si, 0, empty=True)
                ti, tr = (f - 1) // GR_TR, (f - 1) % GR_TR
                return A.grain_cloud_frame(gw, gh, ti / (GR_T - 1), tr / (GR_TR - 1), si, pi / (GR_PR - 1))
            k = si * GR_PR + pi
            comps.append(view(skin, "grn_cloud_%d.png" % k, A.strip(frame, n, gw, gh), n, gx, gy, "grn_cloud",
                              inval=["IndexedEnabling/%d/%d/%s" % (k, GR_SZ * GR_PR, P("grn_strip"))]))
    # SEED: three buttons in the first row's left slot
    y = GRN_ROWS[0]
    bw = int((LEFT_W - 28 - 8) / 3)
    xs = [38 + i * (bw + 4) for i in range(3)]
    comps += chip_buttons(skin, "grns", "grn_seed", GRN_SEED, xs, y + 46, bw, 30, A.GRN_HUE, size=10, radius=7)
    # QUALITY: a 2 x 2 group in the third row's left slot
    y = GRN_ROWS[2]
    bw = int((LEFT_W - 28 - 4) / 2)
    for i, lab in enumerate(GRN_QUALITY):
        on = A.chip(bw, 24, lab, True, A.GRN_MIX_HUE, size=9, radius=6)
        off = A.chip(bw, 24, lab, False, A.CREAM, size=9, radius=6)
        comps.append(button(skin, "grnq_%d_on.png" % i, on, "grnq_%d_off.png" % i, off, i, 4,
                            38 + (i % 2) * (bw + 4), y + 46 + (i // 2) * 28, "grn_quality"))
    # knobs
    for r, y in enumerate(GRN_ROWS):
        name, hue, panels = GRN_PANELS[r]
        for i, (lab, key, sub, bip) in enumerate(panels):
            bx = KX0 + i * (KW + 10)
            file = "knob_grn_%d_%s.png" % (r, "bip" if bip else "uni")
            img = skin.images.get(file) or A.knob_strip(22, hue, bip, KF)
            comps.append(knob(skin, file, img, 127, bx + 44, y + 60, key))
            comps.append(value_label(skin, bx + 86, y + 58, KW - 100, 28, key, 17, A.CREAM, "left verticallyCentred"))
    q = [(KX0 - 6, y + 8, 1262 - KX0 + 6, 104) for y in GRN_ROWS]
    tab(skin, "GRAIN", 2, comps, q)


# ============================================================ Q-Links
def qlink_column_map(cols):
    """cols: four lists of four parameter keys, top to bottom. Column c is Q-Links 13+c, 9+c, 5+c, 1+c."""
    m = {"Q-Link %d" % i: -1 for i in range(1, 17)}
    for c, keys in enumerate(cols):
        for r, key in enumerate(keys):
            if key:
                m["Q-Link %d" % (13 + c - 4 * r)] = PIDX[key]
    return m


def qlink_row_map(rows):
    """rows: lists of four keys, top row first. Row r is Q-Links 13-4r .. 16-4r."""
    m = {"Q-Link %d" % i: -1 for i in range(1, 17)}
    for r, keys in enumerate(rows):
        for c, key in enumerate(keys):
            if key:
                m["Q-Link %d" % (13 - 4 * r + c)] = PIDX[key]
    return m


def qlinks():
    mosc = qlink_row_map([["model", "harmonics", "timbre", "morph"],
                          ["twist", "coarse", "grn_mix", "spring"]])
    mset = qlink_row_map([["decay", "colour", "aux_mix", "level"],
                          ["env_pitch", "env_timbre", "env_morph", "fine"],
                          ["chord_table", None, None, None]])
    fg = qlink_column_map([["s%d_attack" % n, "s%d_decay" % n, "s%d_slope" % n, "s%d_rate" % n] for n in range(1, 5)])
    route = qlink_column_map([["fg%d_%s" % (n, d) for n in range(1, 5)] for d in DESTS[1:]])
    route_x = qlink_row_map([[d for _, _, d in gen_params.XSLOT_KEYS]])
    mrbles = qlink_row_map([["mrb_rate", "mrb_tbias", "mrb_jitter", "mrb_gate"],
                            ["mrb_spread", "mrb_xbias", "mrb_steps", "mrb_range"],
                            ["mrb_dejavu", "mrb_length", None, None]])
    riple = qlink_row_map([["rpl_freq", "rpl_res", "rpl_drive", "rpl_mix"],
                           ["rpa_attack", "rpa_decay", "rpa_slope", "rpa_depth"],
                           ["rpb_attack", "rpb_decay", "rpb_slope", "rpb_depth"]])
    grain = qlink_row_map([["grn_time", "grn_size", "grn_shape", "grn_pitch"],
                           ["grn_time_rnd", "grn_size_rnd", "grn_shape_rnd", "grn_pitch_rnd"],
                           ["grn_density", "grn_feedback", "grn_mix", "spring"]])
    program = ["model", "harmonics", "timbre", "morph", "twist", "coarse", "grn_mix", "spring",
               "s1_attack", "s2_attack", "s3_attack", "s4_attack", "s1_decay", "s2_decay", "s3_decay", "s4_decay"]
    return {
        "version": 4,
        "info": {"version": 1, "type": "CompleteDescription"},
        "Screen Mode Q-Links": {"version": 4, "map": [
            {"Tab": 1, "SubTab": 1, "Bank Direction": "RowTopDown", "Q-Links": mosc},
            {"Tab": 1, "SubTab": 2, "Bank Direction": "RowTopDown", "Q-Links": mset},
            {"Tab": 2, "SubTab": 1, "Bank Direction": "RowTopDown", "Q-Links": riple},
            {"Tab": 3, "SubTab": 1, "Bank Direction": "RowTopDown", "Q-Links": grain},
            {"Tab": 4, "SubTab": 1, "Bank Direction": "Column", "Q-Links": route},
            {"Tab": 4, "SubTab": 2, "Bank Direction": "RowTopDown", "Q-Links": route_x},
            {"Tab": 5, "SubTab": 1, "Bank Direction": "RowTopDown", "Q-Links": mrbles},
            {"Tab": 6, "SubTab": 1, "Bank Direction": "Column", "Q-Links": fg},
        ]},
        "Program Mode Q-Links": {"Q-Link %d" % (i + 1): PIDX[k] for i, k in enumerate(program)},
    }


# ============================================================ main
def main():
    skin = Skin()
    print("MOSC ...", flush=True)
    build_mosc(skin)
    build_mosc_set(skin)
    print("FLTR ...", flush=True)
    build_riple(skin)
    print("GRAIN ...", flush=True)
    build_grain(skin)
    print("ROUTE ...", flush=True)
    build_route(skin)
    build_route_x(skin)
    print("TURING ...", flush=True)
    build_mrbles(skin)
    print("FG ...", flush=True)
    build_fg(skin)
    tui = {"pageData": {
        "version": 1,
        "componentDefinitions": {
            "version": 2,
            "importFiles": ["/usr/share/Akai/Content/Synths/Generic/Generic Knob Overlay.json"],
            "localComponentDefinitions": [{"key": k, "value": v} for k, v in skin.defs.items()]},
        "info": {"version": 1, "type": "CompleteDescription"},
        "tabs": skin.tabs}}
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    with open(os.path.join(OUT, "TUI.json"), "w") as f:
        json.dump(tui, f, indent=1)
    with open(os.path.join(OUT, "Q-Links.json"), "w") as f:
        json.dump(qlinks(), f, indent=1)
    total = 0
    for name, img in skin.images.items():
        path = os.path.join(OUT, name)
        if img.mode == "RGBA":  # palette PNG with alpha: about a fifth of the size, no visible change
            img = img.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        img.save(path, optimize=True)
        total += os.path.getsize(path)
    print("skin: %d images, %.1f MB, %d components -> %s" % (len(skin.images), total / 1e6, len(skin.defs), OUT))


if __name__ == "__main__":
    main()
