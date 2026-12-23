#!/usr/bin/env python3
"""Render PNG previews of the built skin (../skins/TUI.json) the way the MPC lays it out,
for a given set of parameter values. Shows what each page looks like without the MPC.

  python3 design/preview_skin.py [out_dir] [key=value ...]

Values are plain (e.g. model=2 structure=0.8 s1_loop=1 live_view=1). The display-only
parameters are computed here the way Tings.cpp does. Value texts are approximations of the
plugin's own (the MPC asks the plugin); the font is Fira instead of the MPC's Titillium.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import gen_params  # noqa: E402
import skin_art as A  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

SKIN = os.path.join(ROOT, "skins")
PARAMS = gen_params.PARAMS
IDX = {p[0]: i for i, p in enumerate(PARAMS)}


def pmin(p):
    return gen_params.engine_min(p)


def pmax(p):
    return gen_params.engine_max(p)


def defaults():
    return {p[0]: gen_params.engine_default(p) for p in PARAMS}


def ad_panel(n):
    return 0.004 * (8 / 0.004) ** max(0, min(1, n))


def qbin(v, n):
    return max(0, min(n - 1, int(round(max(0, min(1, v)) * (n - 1)))))


def atten(a, quartic):
    y = abs(a) ** 2
    if quartic:
        y *= y
    return math.copysign(y, a)


def _engine_ids():
    """Palette's engine ids in palette::EngineId order (src/palette/palette_config.cc)."""
    import re
    src = open(os.path.join(ROOT, "src", "palette", "palette_config.cc")).read()
    return re.findall(r'\{"([^"]*)", (?:NULL|"[^"]*"), "[^"]*"\}', src)


def palette_slots():
    """The built-in build's slots as EngineIds."""
    import glob
    import json
    ids = _engine_ids()
    f = os.path.join(ROOT, "design", "data", "builtin.plaits-palette.json")
    slots = json.load(open(f))["recipe"]["slots"]
    return [ids.index(s["engine"]) if s["engine"] in ids else 0 for s in slots]


def compute_display(v, phase=0.3):
    """Mirror of tings_core.h display_* (with Live View showing a mid-cycle state)."""
    fv = lambda f, n: f / (n - 1)
    # as mates_core.h display_mosc_* and Mates.cpp, with the built-in Palette build
    v["mosc_wave"] = fv(qbin(v["timbre"], 3) * 3 + qbin(v["morph"], 3), 9)
    v["mosc_lpg"] = fv(qbin(v["decay"], 8) * 8 + qbin(v["colour"], 8), 64)
    slots = palette_slots()
    ne = len(_engine_ids())
    slot = int(round(v["model"]))
    if slot >= gen_params.RINGS_SLOT:   # Mates' Rings bank
        eng = ne - gen_params.RINGS_COUNT + min(slot - gen_params.RINGS_SLOT, gen_params.RINGS_COUNT - 1)
    else:
        eng = slots[min(slot, len(slots) - 1)]
    v["mosc_engine"] = fv(eng, ne)
    for k in range(gen_params.MAX_SLOTS):
        v["slot%d_eng" % (k + 1)] = fv(slots[k] if k < len(slots) else 0, ne)
    v["pal_nslots"] = (len(slots) // 8) / 4
    v["pal_tables"] = 4 / 16
    v["pal_source"] = 0
    # the Builds panel, as the mock-up's three builds
    v["pal_count"] = 3 / 8
    v["pal_playing"] = 0
    v["pal_state"] = 0
    for n, st in enumerate([1, 1, 3, 0, 0, 0, 0, 0], 1):
        v["pal_row%d" % n] = st / 4
        v["pal_det%d" % n] = 0
    live = True   # 1.2: Live View is always on
    v["signs_wave"] = fv(qbin(v.get("rpl_fm", 0.0), 9) * 5 + qbin(v.get("pal_slots", 1.0), 5), 45)
    for s in range(1, 5):
        r, f = ad_panel(v["s%d_attack" % s]), ad_panel(v["s%d_decay" % s])
        rf = qbin(r / (r + f), 5)
        fill = qbin(math.log((r + f) / 0.008) / math.log(2000), 3)
        v["fg%d_shape" % s] = fv((rf * 3 + fill) * 9 + qbin((v["s%d_slope" % s] + 1) / 2, 9), 135)
        v["fg%d_phase" % s] = fv(1 + int(round(((phase * s) % 1) * 31)), 33) if live else 0
        v["fg%d_leds" % s] = ([1, 0, 2, 3][s - 1] / 3) if live else 0
    for d, dest in enumerate(gen_params.DESTS):
        key = dest[0]
        lo, hi, n = [], [], 0
        for s in range(1, 5):
            a = atten(v["fg%d_%s" % (s, key)], d == 0)
            if abs(a) < 1e-4:
                continue
            loop = v["s%d_loop" % s] > 0.5
            lo.append(-abs(a) if loop else min(a, 0))
            hi.append(abs(a) if loop else max(a, 0))
        lg = int(round(v["%s_mix" % key]))
        L = H = 0.0
        if len(lo) == 1 and lg != 0:
            L, H = lo[0], hi[0]
        elif lg == 1:
            H = max([0] + hi)
        else:
            L, H = sum(lo), sum(hi)
            if lg == 0:
                L, H = -H, -L
        v["%s_range" % key] = fv(qbin(-max(-1, min(0, L)), 9) * 9 + qbin(max(0, min(1, H)), 9), 81)
        v["%s_out" % key] = fv(1 + int(round(((L + H) / 2 + 1) / 2 * 32)), 34) if live else 0


def compute_mrbles(v):
    """A sample MRBLES state: 16 steps of history, the current step and an 8-step loop."""
    on = v["mrb_on"] > 0.5
    rows = [3, 9, 14, 9, 17, 12, 7, 12, 3, 9, 14, 20, 17, 12, 7, 12]
    hits = [1, 2, 1, 1, 2, 1, 2, 1, 1, 2, 1, 1, 2, 1, 1, 2]
    pos = 11
    for k in range(16):
        f = (26 if hits[k] == 1 else 1) + rows[k] if on else 0
        v["mrb_col%d" % (k + 1)] = f / 50
    v["mrb_head"] = (1 + pos) / 16 if on else 0
    length = 8
    looping = (v["mrb_dv_t"] > 0.5 or v["mrb_dv_x"] > 0.5) and v["mrb_dejavu"] > 0.02
    v["mrb_loop"] = (1 + pos * 16 + length - 1) / 256 if on and looping else 0
    v["mrb_dist"] = (round(v["mrb_spread"] * 7) * 8 + round(v["mrb_xbias"] * 7)) / 63


def compute_riple(v):
    lo = hi = 0.0
    for g, tag in enumerate(("rpa",)):   # FG A only moves the filter (its old FM value, 3, is the cutoff too)
        a = 0.0
        if round(v["%s_dest" % tag]) in (0, 3):
            a += 5 * atten(v["%s_depth" % tag], False)
        if abs(a) < 1e-3:
            continue
        loop = v["%s_loop" % tag] > 0.5
        lo += -abs(a) if loop else min(a, 0)
        hi += abs(a) if loop else max(a, 0)
    if hi - lo < 0.05:
        v["rpl_sweep"] = 0
    else:
        base = 9.9658 * v["rpl_freq"]
        v["rpl_sweep"] = (1 + qbin((base + lo) / 9.9658, 12) * 12 + qbin((base + hi) / 9.9658, 12)) / 144
    for tag in ("rpa", "rpb"):
        r, f = ad_panel(v["%s_attack" % tag]), ad_panel(v["%s_decay" % tag])
        rf = qbin(r / (r + f), 5)
        fill = qbin(math.log((r + f) / 0.008) / math.log(2000), 3)
        v["%s_shape" % tag] = ((rf * 3 + fill) * 7 + qbin((v["%s_slope" % tag] + 1) / 2, 7)) / 104


def grn_atten(x):
    x = min(1, max(0, x)) - 0.5
    return max(-1, min(1, (2 / 0.47) * x * max(abs(x) - 0.03, 0)))


def grn_detune(x):
    det = 2 * min(1, max(0, x)) - 1
    sign = -1 if det < 0 else 1
    det = det * sign * 6
    i = min(6, int(det))
    fr = max((det - i - 1 / 3) * 1.5, 0)
    iv = [0, 1, 3, 4, 7, 12, 24, 24]
    sm = fr * fr * (3 - 2 * fr)
    return (iv[i] + (iv[i + 1] - iv[i]) * sm) * sign


def grn_seconds(d):
    rev = d < 1 / 3
    sh = d * 3 * (2 - d * 3) if rev else 1 - 1.5 * (d - 1 / 3)
    return 4 * 2 ** (min(1, 1.025 * sh) * -9)


def compute_grain(v):
    """As tings_core.h display_grn_cloud / display_grn_strip."""
    if v["grn_on"] < 0.5:
        v["grn_cloud"] = 0
    else:
        v["grn_cloud"] = (1 + qbin(v["grn_time"], 12) * 4 + qbin(abs(grn_atten(v["grn_time_rnd"])), 4)) / 48
    sec = grn_seconds(v["grn_size"])
    si = 0 if sec < 0.08 else 1 if sec < 0.6 else 2
    v["grn_strip"] = (si * 3 + qbin(abs(grn_atten(v["grn_pitch_rnd"])), 3)) / 8


def span(t):
    return "%.2f s" % t if t >= 1 else "%.0f ms" % (t * 1000)


def display_text(key, v):
    x = v[key]
    if key == "model":
        import json, glob
        f = os.path.join(ROOT, "design", "data", "builtin.plaits-palette.json")
        slots = json.load(open(f))["recipe"]["slots"]
        k = int(round(x))
        if k >= gen_params.RINGS_SLOT:
            names = ["Modal", "Sympathetic", "String", "FM Voice", "Quantized", "String+Verb"]
            return "M%d Rings %s" % (k - 31, names[min(k - 32, 5)])
        return "%s%d %s" % ("GRAB"[k // 8], k % 8 + 1, slots[k]["engine"].replace("-", " ").title() if k < len(slots) else "")
    BUILDS = [("Stock", "BUILT INTO MATES  ·  24 SLOTS  ·  1 TABLE"), ("Bass and Leads", "WITH MATES  ·  24 SLOTS  ·  4 TABLES"),
              ("Dark Bells", "SD CARD  ·  32 SLOTS  ·  6 TABLES  ·  SAVED 05 DEC 14:52"),
              ("Glisson Experiments", "MPC-STICK  ·  24 SLOTS  ·  2 TABLES  ·  3 SILENT  ·  SAVED 05 DEC 14:58")]
    if key.startswith("pal_row"):
        n = int(key[7:]) - 1
        return BUILDS[n][0] if n < len(BUILDS) else ""
    if key.startswith("pal_det"):
        n = int(key[7:]) - 1
        return BUILDS[n][1] if n < len(BUILDS) else ""
    if key == "pal_name":
        return "Stock"
    if key == "pal_where":
        return "BUILT INTO MATES"
    if key == "pal_nslots":
        return "24"
    if key == "pal_tables":
        return "4"
    if key == "pal_source":
        return "ALL ENGINES IN MATES"
    if key == "pal_count":
        return "3 FOUND"
    if key == "chord_table":
        return ["Original", "Colour Chords (edited)", "Disastrous Peace", "Tonnetz Walk"][min(3, int(round(x)))]
    if key in ("env_pitch", "env_timbre", "env_morph"):
        return "0%" if abs(x) < 0.005 else "%+d%%" % round(x * 100)
    if key == "aux_mix":
        return "OUT" if x < 0.005 else ("AUX" if x > 0.995 else "%d%% AUX" % round(x * 100))
    if key == "fine":
        return "%+d ct" % round(x * 100)
    if key == "grn_time":
        return span(x * [4.35, 5.80, 11.61, 17.41][int(round(v["grn_quality"]))])
    if key == "grn_size":
        return "Delay" if x > 0.99 else ("Rev " if x < 1 / 3 else "") + span(grn_seconds(x))
    if key == "grn_shape":
        return ["Square", "Decay", "Bell", "Reverse"][0 if x < 0.17 else 1 if x < 0.5 else 2 if x < 0.83 else 3]
    if key == "grn_pitch":
        st = grn_detune(x)
        return "0 st" if abs(st) < 0.05 else "%+d st" % round(st)
    if key.startswith("grn_") and key.endswith("_rnd"):
        pct = round(grn_atten(x) * 100)
        return "Off" if pct == 0 else "%s %d%%" % ("Every" if pct > 0 else "Some", abs(pct))
    if key == "grn_density":
        if x < 0.48:
            return "Even %d%%" % round((0.48 - x) / 0.48 * 100)
        if x > 0.52:
            return "Random %d%%" % round((x - 0.52) / 0.48 * 100)
        return "Seed only"
    return display_text_base(key, v)


def display_text_base(key, v):
    p = PARAMS[IDX[key]]
    law = p[2]
    x = v[key]
    if key == "coarse":
        return "%+d st" % round(x) if round(x) else "0 st"
    if law == "opt":
        return gen_params.OPTS[p[3]][int(round(x))]
    if law == "time":
        t = ad_panel(x)
        return "%.2f s" % t if t >= 1 else "%.0f ms" % (t * 1000)
    if law == "slope":
        pct = round(x * 100)
        return "Log" if pct <= -100 else "Exp" if pct >= 100 else "Linear" if pct == 0 else "%+d" % pct
    if key == "rpl_freq":
        hz = 20 * 1000 ** x
        return "%.1f kHz" % (hz / 1000) if hz >= 1000 else "%d Hz" % hz
    if key == "rpl_drive":
        return "+%d dB" % round(20 * x)
    if key == "mrb_rate":
        semis = x * 120 - 60
        return ("%.1f Hz" % (2 * 2 ** (semis / 12))) if v["mrb_clock"] > 0.5 else "x1 (1/8)"
    if key == "mrb_xbias":
        return "%+d%%" % round((x - 0.5) * 200)
    if key == "mrb_length":
        return "%d steps" % [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 16][min(11, int(x * 11 + 0.5))]
    if law == "depth":
        pct = round(x * 100)
        return "Off" if pct == 0 else "%+d%%" % pct
    if law == "hz":
        if x <= 0.015:
            return "Off"
        if x <= 0.5:
            return "x%d" % [16, 8, 6, 4, 3, 2, 1][int(round((x - 0.015) / 0.485 * 6))]
        return "/%d" % [2, 3, 4, 6, 8, 16][int(round((x - 0.5) / 0.5 * 5))]
    return "%d%%" % round(x * 100)


def norm(key, x):
    p = PARAMS[IDX[key]]
    lo, hi = pmin(p), pmax(p)
    return (x - lo) / (hi - lo) if hi > lo else 0


_cache = {}


def img(name):
    if name not in _cache:
        _cache[name] = Image.open(os.path.join(SKIN, name)).convert("RGBA")
    return _cache[name]


def handle_key(h):
    if h.startswith("Local/") or h == "CurrentSubTab":
        return h            # a UI-only value: kept in v under its handle (0 unless given)
    return PARAMS[int(h.split()[-1])][0]


def step(rest, n, v):
    key = handle_key(rest)
    if key.startswith("Local/"):
        return int(round(v.get(key, 0)))
    p = PARAMS[IDX[key]]
    x = v[key] if p[2] == "opt" else norm(key, v[key]) * (int(n) - 1)
    return int(round(x))


def valid(handles, v):
    for h in handles:
        if h.startswith("IndexedEnabling/"):
            _, i, n, rest = h.split("/", 3)
            if step(rest, n, v) != int(i):
                return False
        elif h.startswith("RangedEnabling/"):
            _, lo, hi, n, rest = h.split("/", 4)
            if not int(lo) <= step(rest, n, v) <= int(hi):
                return False
    return True


def render(defs, d, cnv, ox, oy, data_key, v, font_cache):
    for c in d["componentsData"]:
        cd, b = c["componentData"], c["bounds"]
        if b["whenVisible"] == "WhenFocussed":
            continue
        remap = {m["key"]: m["value"] for m in c["handle remapping"]["map"]}
        key = handle_key(remap["Data"]) if "Data" in remap else data_key
        if not valid(b.get("additionalInvalidatingHandles", []), v):
            continue
        x, y, w, h = (float(t) for t in b["bounds"].split())
        x, y = int(round(x + ox)), int(round(y + oy))
        t = cd["type"]
        if t in defs:
            render(defs, defs[t], cnv, x, y, key, v, font_cache)
        elif t == "Image":
            cnv.alpha_composite(img(cd["data"]["image"]), (x, y))
        elif t == "Knob":
            im = img(cd["data"]["filmStrip"])
            n = cd["data"]["numFrames"]
            fh = im.height // n
            fr = int(round(norm(key, v[key]) * (n - 1)))
            cnv.alpha_composite(im.crop((0, fr * fh, im.width, (fr + 1) * fh)), (x, y))
        elif t == "Button":
            dd = cd["data"]
            val = v.get(key, 0)
            nb = dd["numButtonsInGroup"]
            if nb > 1 and re.fullmatch(r"s[1-4]_rate", key or ""):   # a 0..1 float in nb steps (FG Clock)
                on = int(round(val * (nb - 1))) == dd["buttonId"]
            else:
                on = (int(round(val)) == dd["buttonId"]) if nb > 1 else val > 0.5
            cnv.alpha_composite(img(dd["onImage"] if on else dd["offImage"]), (x, y))
        elif t == "Label":
            ts = cd["data"]["textStyle"]
            size = int(ts["font"]["height"])
            if size not in font_cache:
                font_cache[size] = ImageFont.truetype(os.path.join(HERE, "fonts", "FiraSans-SemiBold.ttf"), int(size * 0.92))
            s = display_text(key, v)
            dr = ImageDraw.Draw(cnv)
            col = ts["colour"]
            rgba = (int(col[2:4], 16), int(col[4:6], 16), int(col[6:8], 16), int(col[0:2], 16))
            tw = dr.textlength(s, font=font_cache[size])
            tx = x + (w - tw) / 2 if ts["justification"].startswith("horizontallyCentred") else x
            dr.text((tx, y + h / 2), s, font=font_cache[size], fill=rgba, anchor="lm")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 and "=" not in sys.argv[1] else os.path.join(ROOT, "build", "previews")
    os.makedirs(out, exist_ok=True)
    v = defaults()
    for a in sys.argv[1:]:
        if "=" in a:
            k, x = a.split("=", 1)
            v[k] = x if k == "_tag" else float(x)
    compute_display(v)
    compute_mrbles(v)
    compute_riple(v)
    compute_grain(v)
    tui = json.load(open(os.path.join(SKIN, "TUI.json")))["pageData"]
    defs = {d["key"]: d["value"] for d in tui["componentDefinitions"]["localComponentDefinitions"]}
    q = json.load(open(os.path.join(SKIN, "Q-Links.json")))
    for t in tui["tabs"]:
        cnv = Image.new("RGBA", (1280, 628), (14, 16, 19, 255))
        render(defs, defs[t["componentName"]], cnv, 0, 0, None, v, {})
        dr = ImageDraw.Draw(cnv)
        for k, r in enumerate([] if os.environ.get("NOQ") else t["qlinkBoundsData"][:1]):
            x, y, w, h = (float(s) for s in r.split())
            dr.rectangle((x, y, x + w, y + h), outline=(255, 255, 255, 160), width=2)
        sub = t.get("fnKeySubIndex", 0)
        tag = "_" + v["_tag"] if "_tag" in v else ""
        fn = os.path.join(out, "preview_%s%s%s.png" % (t["tabName"], "_%d" % (sub + 1) if sub else "", tag))
        cnv.convert("RGB").save(fn)
        print(fn)


if __name__ == "__main__":
    main()
