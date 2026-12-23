"""Mates 1.4: what the MPC Plugin SDK 1.2 brought to the screen.

- EXPRESSION, MOSC's third page: where a note's pressure (MPE Press, or the pads' aftertouch)
  and its slide (MPE Slide, CC 74) go, Mates' MPE switch, a touch pad for TIMBRE x MORPH, and each
  voice's pressure, slide and bend, live. The SDK adds its standard MPE settings page after it
  (mpe_ui.json places its button here).
- Live rings: round every knob a modulator can move, a light at the value it plays now.
- The header's output meter and MPE lamp, on every page.
- FLTR: FG A's and the VCA's curves can be dragged (the MPC's Envelope widget).
- Small animations that mean something: the VCA breathing while it drones, GRAIN's buffer
  shimmering while it is frozen.
- Every caption or picture that sat over a button gets an invisible button on top, so the whole
  button takes taps; small buttons get a larger invisible target where there is room.

MATES_SAFE=1 leaves out the two widgets inMusic marks as little tested (the XY pad and the
Envelope): the page then shows TIMBRE and MORPH as knobs, and FLTR its fixed curves.

Layouts shared with src/Mates.cpp: RING_N, METER_N, VOICE_N.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

import skin_art as A
import hw_art as HW

S = A.S
W, H = 1280, 628
RING_N = 49          # ring strips: frame 0 no light, 1..48 the knob's travel (Mates.cpp kRingN)
METER_N = 25         # the meter: 0 silent, 1..23 lit segments, 24 clipping (kMeterN)
VOICE_N = 33         # a voice's pressure / slide / bend: 0 silent, 1..32 the value (kVoiceN)
RING_PAD = 9         # how far a ring's picture reaches beyond its knob's square
RING_HUE = "#FF5A1F"
EXPR_HUE = "#FF8A3D"
SAFE = os.environ.get("MATES_SAFE") == "1"

B = None             # build_skin
PM = None            # pages_mod
RING_KEYS = set()


def install(b, pm):
    global B, PM, RING_KEYS
    B, PM = b, pm
    RING_KEYS = set(b.gen_params.RING_KEYS)


def P(key):
    return B.P(key)


# ====================================================================== live rings
def ring_frame(size, i):
    """A light on the ring round a knob whose square is `size`: frame i of RING_N."""
    full = size + 2 * RING_PAD
    img = A.canvas(full, full)
    if i == 0:
        return img
    v = (i - 1) / (RING_N - 2)
    c = full / 2
    R = size / 2 + 2
    ang = math.radians(135 + 270 * v)
    x, y = c + math.cos(ang) * R, c + math.sin(ang) * R

    def dot(d, r, col):
        d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=col)
    A.glow(img, lambda d: dot(d, 5.5, A.hexc(RING_HUE, 230)), 4)
    d = ImageDraw.Draw(img)
    dot(d, 5.2, A.hexc("#2A1206"))
    dot(d, 4.0, A.hexc(RING_HUE))
    dot(d, 1.8, A.hexc("#FFE7D6"))
    return img


def ring_strip(skin, size):
    file = "ring_%d.png" % size
    if file not in skin.images:
        full = size + 2 * RING_PAD
        skin.image(file, A.strip(lambda i: ring_frame(size, i), RING_N, full, full))
    return file


def add_rings(skin, comps):
    """Before every knob of a ringed parameter: its ring (under it, so the knob keeps every touch)."""
    out = []
    for c in comps:
        cd = c.get("componentData", {})
        key = cd.get("name")
        if str(cd.get("type", "")).startswith("kn_") and key in RING_KEYS:
            x, y, w, h = [float(v) for v in c["bounds"]["bounds"].split()]
            size = int(round(w))
            file = ring_strip(skin, size)
            inval = list(c["bounds"]["additionalInvalidatingHandles"])
            out.append(B.view(skin, file, skin.images[file], RING_N, x - RING_PAD, y - RING_PAD, "ring_" + key,
                              inval=inval))
        out.append(c)
    return out


# ====================================================================== header: MPE lamp and output meter
MPE_LAMP = (640, 18, 58, 24)
METER = (712, 18, 236, 24)


def mpe_lamp_frame(on):
    x, y, w, h = MPE_LAMP
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    if on:
        A.glow(img, lambda dd: A.rrect(dd, (2, 2, w - 2, h - 2), 9, fill=A.hexc(EXPR_HUE, 150)), 3)
        d = ImageDraw.Draw(img)
        A.rrect(d, (2, 2, w - 2, h - 2), 9, fill=A.hexc(EXPR_HUE))
        A.text(d, (w / 2, h / 2), "MPE", A.F("Bold", 12), A.BG, "mm", spacing=1.5)
    else:
        A.rrect(d, (2, 2, w - 2, h - 2), 9, outline=A.hexc("#3A3F47"), width=1.2)
        A.text(d, (w / 2, h / 2), "MPE", A.F("Bold", 12), A.hexc("#4A5058"), "mm", spacing=1.5)
    return img


def meter_frame(f):
    """OUT and 24 segments, -48..0 dBFS: green, then amber from -14, red from -4; all red when clipping."""
    x, y, w, h = METER
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.text(d, (0, h / 2), "OUT", A.F("Bold", 11), A.INK_DIM, "lm", spacing=1.8)
    n, sx, sw, gap = 24, 40, 6, 2
    lit = 24 if f == METER_N - 1 else max(0, f)
    for k in range(n):
        col = "#57D98A" if k < 17 else "#F5B83D" if k < 22 else "#FF4D4D"
        if f == METER_N - 1:
            col = "#FF4D4D"
        on = k < lit
        bx = sx + k * (sw + gap)
        A.rrect(d, (bx, 5, bx + sw, h - 5), 1.5, fill=A.hexc(col, 255 if on else 38))
    return img


def header_live(skin, inval=None):
    lamp = skin.image("hdr_mpe.png", A.strip(lambda i: mpe_lamp_frame(i == 1), 2, MPE_LAMP[2], MPE_LAMP[3]))
    meter = skin.image("hdr_meter.png", A.strip(meter_frame, METER_N, METER[2], METER[3]))
    return [B.view(skin, lamp, skin.images[lamp], 2, MPE_LAMP[0], MPE_LAMP[1], "mpe_state", inval=inval),
            B.view(skin, meter, skin.images[meter], METER_N, METER[0], METER[1], "out_level", inval=inval)]


# ====================================================================== touch targets
def _rect(c):
    return [float(v) for v in c["bounds"]["bounds"].split()]


def _overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def hit_area(skin):
    name = "hit_area.png"
    if name not in skin.images:
        skin.image(name, Image.new("RGBA", (4, 4), (0, 0, 0, 0)))
    return name


def fix_targets(skin, comps):
    """A caption or picture later in the list than a button, over it, takes its taps: put an invisible
    copy of the button on top. A button under 48 px tall gets its invisible copy grown towards 48 px
    where that touches nothing else that takes taps."""
    is_button = lambda c: str(c.get("componentData", {}).get("type", "")).startswith(("bt_", "tg_"))
    out = list(comps)
    adds = []
    for i, c in enumerate(comps):
        if not is_button(c):
            continue
        r = _rect(c)
        covered = any(_overlap(r, _rect(o)) and not is_button(o) and "backdrop" not in o["componentData"]["name"]
                      and _rect(o)[2] < 600 for o in comps[i + 1:])
        grow = r[3] < 48
        if not covered and not grow:
            continue
        nr = list(r)
        if grow:
            for want in (48 - r[3], (48 - r[3]) / 2, 6):
                cand = [r[0], r[1] - want / 2, r[2], r[3] + want]
                others = [o for o in comps if o is not c and is_button(o) and _same_vis(o, c)]
                if not any(_overlap(cand, _rect(o)) for o in others):
                    nr = cand
                    break
        if not covered and nr == r:
            continue
        # an invisible Button over it, bound and numbered like the button inside the component
        btn = [ch for ch in skin.defs[c["componentData"]["type"]]["componentsData"]
               if ch["componentData"]["type"] == "Button"][0]["componentData"]["data"]
        data = dict(btn, onImage=hit_area(skin), offImage=hit_area(skin))
        remap = {m["key"]: m["value"] for m in c["handle remapping"]["map"]}
        adds.append(B.entry("Button", c["componentData"]["name"] + " hit", data, nr[0], nr[1], nr[2], nr[3],
                            remap=remap, inval=list(c["bounds"]["additionalInvalidatingHandles"])))
    return out + adds


def _same_vis(a, b):
    return sorted(a["bounds"]["additionalInvalidatingHandles"]) == sorted(b["bounds"]["additionalInvalidatingHandles"])


# ====================================================================== EXPRESSION (MOSC page 3)
EX_X, EX_W = 22, 560
TO_X, TO_W = 600, 658
XD = ["OFF", "TIMBRE", "MORPH", "HARMON.", "TWIST", "COLOUR", "DECAY", "CUTOFF"]
PRESS_Y, SLIDE_Y = 196, 388
CHIP_W, CHIP_H, CHIP_GAP = 86, 48, 6
XY = (622, 112, 392, 440)         # the touch pad: x, y, w, h (in a dark display)
PUCK = 46
VOI_X0, VOI_Y0, VOI_DY = 1034, 118, 112
BAR_W, BAR_H = 200, 12


def expr_bg():
    img, d = PM.page_canvas("MOSC · EXPRESSION", None, 2)
    d = PM.module_bg(img, EX_X, EX_W, "Expression", None, EXPR_HUE, HW.TH_MI, ("press", "slide"))
    PM.text(d, (EX_X + 24, 140), "MPE", 13, PM.CREAM, "ls", 2.5, "Bold")
    for y, title, sub in ((PRESS_Y, "PRESS", "PAD PRESSURE · MPE PRESS"),
                          (SLIDE_Y, "SLIDE", "CC 74 · MPE SLIDE (PAD Y ON MPCe PADS)")):
        d.line([((EX_X + 18) * S, (y - 16) * S), ((EX_X + EX_W - 18) * S, (y - 16) * S)],
               fill=A.hexc("#CDD0D4"), width=S)
        PM.text(d, (EX_X + 24, y + 6), title, 13, PM.CREAM, "ls", 2.5, "Bold")
        PM.text(d, (EX_X + 100, y + 6), sub, 9, PM.FAINT, "ls", 1.2)
        PM.text(d, (EX_X + 24, y + 28), "GOES TO", 9, PM.DIM, "ls", 1.5)
        PM.knob_head(img, EX_X + 480, y + 96, 30, "AMOUNT", False, (1, 1 if y == PRESS_Y else 2), EXPR_HUE)
        d = ImageDraw.Draw(img)
    PM.text(d, (EX_X + 24, 590), "MPE OFF: THE PADS' PRESSURE STILL PRESSES", 9, PM.FAINT, "ls", 1.2)
    d = PM.module_bg(img, TO_X, TO_W, "Touch", None, EXPR_HUE, HW.TH_MI, ("timbre", "x morph"))
    x, y, w, h = XY
    PM.display_box(d, x - 6, y - 6, w + 12, h + 12)
    for k in range(1, 8):
        gx, gy = x + w * k / 8, y + h * k / 8
        d.line([(gx * S, y * S), (gx * S, (y + h) * S)], fill=A.hexc("#343B47"), width=S)
        d.line([(x * S, gy * S), ((x + w) * S, gy * S)], fill=A.hexc("#343B47"), width=S)
    if not SAFE:
        A.text(d, (x + w - 8, y + h - 12), "TIMBRE →", A.F("Bold", 11), A.hexc(EXPR_HUE), "rm", spacing=1.5)
        A.text(d, (x + 10, y + 14), "↑ MORPH", A.F("Bold", 11), A.hexc(EXPR_HUE), "lm", spacing=1.5)
    PM.text(d, (x + w / 2, y + h + 34), "Q1·3 TIMBRE   ·   Q1·4 MORPH", 10, PM.DIM, "ms", 1.5)
    # the voices
    for k in range(4):
        vy = VOI_Y0 + k * VOI_DY
        PM.text(d, (VOI_X0, vy + 2), "VOICE %d" % (k + 1), 11, PM.CREAM, "ls", 2, "Bold")
        for j, lab in enumerate(["PRESS", "SLIDE", "BEND"]):
            PM.text(d, (VOI_X0, vy + 26 + j * 24), lab, 8, PM.FAINT, "ls", 1.2)
    return img


def bar_frame(i, kind):
    """A voice's pressure (a bar from the left), slide (a dot on a line) or bend (a bar from the middle)."""
    w, h = BAR_W - 50, BAR_H
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0, 2, w, h - 2), 4, fill=A.hexc("#2A303A"))
    if i == 0:
        return img
    v = (i - 1) / (VOICE_N - 2)
    col = A.hexc(EXPR_HUE)
    if kind == "press":
        if v > 0.005:
            A.rrect(d, (0, 2, max(4, w * v), h - 2), 4, fill=col)
    elif kind == "slide":
        cx = 5 + (w - 10) * v
        d.ellipse([(cx - 5) * S, 1 * S, (cx + 5) * S, (h - 1) * S], fill=col)
    else:
        mid = w / 2
        end = w * v
        if abs(end - mid) > 1:
            A.rrect(d, (min(mid, end), 2, max(mid, end), h - 2), 3, fill=col)
        d.line([(mid * S, 0), (mid * S, h * S)], fill=A.hexc("#ECE8E0"), width=S)
    return img


MPE_SUB, MOSC_SUBS = 3, 4   # the SDK's MPE settings page: MOSC's fourth sub-page (mpe_ui.json, no button of its own)


def settings_button(skin, x, y, w, h):
    """MPE SETTINGS: opens the SDK's MPE settings page (zone, channels, bend range), MOSC's next sub-page."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0.5, 0.5, w - 0.5, h - 0.5), 8, fill=A.hexc("#2A303A"))
    A.text(d, (w / 2, h / 2), "MPE SETTINGS  ›", A.F("SemiBold", 11), A.INK, "mm", spacing=1.2)
    f = skin.image("xmpe_settings.png", A.finish(img))
    return B.entry("Button", "MPE settings", {"version": 2, "onImage": f, "offImage": f, "buttonId": MPE_SUB,
                                              "numButtonsInGroup": MOSC_SUBS, "handleName": "Data",
                                              "gestureBehaviour": "Instant"}, x, y, w, h,
                   remap={"Data": "CurrentSubTab"})


def puck():
    img = A.canvas(PUCK, PUCK)
    c = PUCK / 2
    A.glow(img, lambda d: d.ellipse([(c - 15) * S, (c - 15) * S, (c + 15) * S, (c + 15) * S],
                                    fill=A.hexc(EXPR_HUE, 200)), 5)
    d = ImageDraw.Draw(img)
    d.ellipse([(c - 15) * S, (c - 15) * S, (c + 15) * S, (c + 15) * S], fill=A.hexc(EXPR_HUE),
              outline=A.hexc("#FFE7D6"), width=int(2 * S))
    d.ellipse([(c - 4) * S, (c - 4) * S, (c + 4) * S, (c + 4) * S], fill=A.hexc("#FFE7D6"))
    return A.finish(img)


def xy_entry(skin):
    pk = skin.image("xy_puck.png", puck())
    x, y, w, h = XY
    return B.entry("XYPad", "touch pad", {"version": 1, "xPositionHandle": P("timbre"),
                                          "yPositionHandle": P("morph"), "image": pk}, x, y, w, h)


def build_expr(skin):
    comps = [B.image_entry(B.save_bg(skin, "expr_bg.png", expr_bg()), 0, 0, W, H)]
    comps += PM.chips(skin, "xmpe", "spare10", ["OFF", "ON"], EX_X + 170, 118, 200, 48, EXPR_HUE, 13)
    comps.append(settings_button(skin, EX_X + 384, 118, 156, 48))
    for y, key, amt in ((PRESS_Y, "spare6", "spare7"), (SLIDE_Y, "spare8", "spare9")):
        for i, lab in enumerate(XD):
            on = A.chip(CHIP_W, CHIP_H, lab, True, EXPR_HUE, size=11, radius=8)
            off = A.chip(CHIP_W, CHIP_H, lab, False, EXPR_HUE, size=11, radius=8)
            comps.append(B.button(skin, "%s_%d_on.png" % (key, i), on, "%s_%d_off.png" % (key, i), off, i, len(XD),
                                  EX_X + 24 + (i % 4) * (CHIP_W + CHIP_GAP), y + 40 + (i // 4) * (CHIP_H + 8), key))
        comps += PM.knob(skin, EX_X + 480, y + 96, 30, amt, EXPR_HUE, True, 110, 15)
    x, y, w, h = XY
    if SAFE:
        for k, key in enumerate(["timbre", "morph"]):
            comps += PM.knob(skin, x + w * (0.3 + 0.4 * k), y + h / 2, 44, key, EXPR_HUE, False, 140, 16)
    else:
        comps.append(xy_entry(skin))
    comps.append(PM.vlabel(skin, x, y + h + 8, w / 2 - 10, 22, "timbre", 15, PM.CREAM))
    comps.append(PM.vlabel(skin, x + w / 2 + 10, y + h + 8, w / 2 - 10, 22, "morph", 15, PM.CREAM))
    strips = {k: skin.image("vbar_%s.png" % k, A.strip(lambda i, k=k: bar_frame(i, k), VOICE_N, BAR_W - 50, BAR_H))
              for k in ("press", "slide", "bend")}
    for v in range(4):
        vy = VOI_Y0 + v * VOI_DY
        for j, kind in enumerate(["press", "slide", "bend"]):
            f = strips[kind]
            comps.append(B.view(skin, f, skin.images[f], VOICE_N, VOI_X0 + 50, vy + 15 + j * 24,
                                "v%d_%s" % (v + 1, kind)))
    q = [(EX_X + 400, PRESS_Y + 36, 1018 - EX_X - 400, SLIDE_Y + 150 - PRESS_Y - 36)]
    PM.tab(skin, "MOSC", 0, comps, q, sub=2)


# ====================================================================== FLTR: drag the curves
def envelope_entry(tag, x, y, w, h, hue):
    """The MPC's Envelope widget as an AD over FG A's / the VCA's picture: drag RISE and FALL."""
    data = {
        "version": 1, "envelopeType": "AD", "envelopeStyle": "WithoutHeader", "envelopeName": "",
        "backgroundColour": A.argb("#2A303A"), "scaleColour": A.argb("#343B47"), "lineColour": A.argb(hue),
        "fillColour": A.argb(hue, 64), "highlightColour": "ffffffff", "lineWidth": 3,
        "handleWidth": 22, "handleHeight": 22, "handleShape": "Circle", "handleLineWidth": 2,
        "handleLineColour": "ffffffff", "handleFillColour": A.argb("#2A303A"), "handleTextColour": "ffffffff",
        "handleLineWidthOnPressed": 2, "handleLineColourOnPressed": "ffffffff",
        "handleFillColourOnPressed": A.argb(hue), "handleTextColourOnPressed": "ffffffff",
        "handleArrowLineColourOnPressed": "ffffffff", "handleArrowFillColourOnPressed": A.argb(hue),
        "attackHandle": P("%s_attack" % tag), "decayHandle": P("%s_decay" % tag), "decayFromEndHandle": "Invalid",
        "attackShapeHandle": "Invalid", "decayShapeHandle": "Invalid",
        "forceHideShapeHandles": True, "forceCurveShape": 0.5, "curveType": "Exponential",
    }
    return B.entry("Envelope", "%s curve" % tag, data, x, y, w, h)


# ====================================================================== animations
def anim_entry(skin, file, img, frames, x, y, w, h, inval):
    skin.image(file, img)
    return B.entry("Image", file, {"version": 2, "imageType": "FilmStrip", "colour": "0", "image": file,
                                   "numFrames": frames, "handleName": "Data", "animated": True},
                   x, y, w, h, remap={"Data": "Parameter 0"}, inval=inval)


def breathe_frame(i, n, w, h, hue):
    """A soft glow that swells and fades: the VCA, open, droning."""
    img = A.canvas(w, h)
    a = 0.5 - 0.5 * math.cos(2 * math.pi * i / n)
    A.glow(img, lambda d: A.rrect(d, (6, 6, w - 6, h - 6), 10, outline=A.hexc(hue, int(60 + 170 * a)), width=3), 4)
    return img


def frost_frame(i, n, w, h, hue):
    """Specks drifting over GRAIN's frozen buffer."""
    import random
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    rnd = random.Random(7)
    for k in range(26):
        px, py, sp = rnd.uniform(0, w), rnd.uniform(4, h - 4), rnd.uniform(0.5, 1.5)
        ph = (i / n + rnd.random()) % 1.0
        a = math.sin(math.pi * ph)
        x = (px + sp * 30 * i / n) % w
        r = 1.2 + 1.6 * a
        d.ellipse([(x - r) * S, (py - r) * S, (x + r) * S, (py + r) * S], fill=A.hexc(hue, int(220 * a)))
    return img


def drone_anim(skin, x, y, w, h, hue):
    n = 16
    img = A.strip(lambda i: breathe_frame(i, n, w, h, hue), n, w, h)
    vis = ["IndexedEnabling/2/3/%s" % P("rpl_view")]
    return anim_entry(skin, "anim_drone.png", img, n, x, y, w, h, vis)


def freeze_anim(skin, x, y, w, h, hue):
    n = 16
    img = A.strip(lambda i: frost_frame(i, n, w, h, hue), n, w, h)
    vis = ["IndexedEnabling/1/2/%s" % P("grn_freeze")]
    return anim_entry(skin, "anim_freeze.png", img, n, x, y, w, h, vis)
