#!/usr/bin/env python3
"""Write params.json, presets.json and src/param_data.h from one table.

The order of PARAMS is permanent: saved projects and the skin refer to parameters by
position and by key. Append new parameters at the end.
"""
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))

# MOSC plays a Plaits Palette build: up to 32 slots (four banks of eight), filled from the
# configuration in palette/ (or, on the MPC, the plugin folder's Palette folder). The slot
# names are only known at run time; the plugin names them (Mates.cpp formatValue).
MAX_SLOTS = 32
ALL_SLOTS = 40        # and Mates' own bank of eight (Rings' six models) from Model 32
RINGS_SLOT, RINGS_COUNT = 32, 6
MAX_TABLES = 16
OPTS = {
    "poly": ["1", "2", "4"],
    # Palette's TRIG response (options menu, light 4), played by notes: Trigger pings the
    # low-pass gate; Gate holds it open while the note is held; the velocity versions follow
    # how hard the pad is hit.
    "trig": ["Trigger", "Gate", "Vel Trig", "Vel Gate"],
    "auxmode": ["Aux", "Stereo", "Sub Osc"],          # light 1
    "subosc": ["Square", "Sqr -1", "Sqr -2", "Sine", "Sine -1", "Sine -2"],   # light 2
    "hold": ["Off", "S&H"],                            # light 7
    "atten": ["Stock", "Drift", "Step"],               # light 8
    "type": ["LFO", "ADSR", "AD"],
    "shape": ["Sine", "Triangle", "Saw", "Square"],
    "sync": ["Off", "On"],
    "loop": ["Off", "Loop"],
    "dest": ["Pitch", "Timbre", "Morph", "Fine", "Level"],
    "logic": ["Inverse", "Or", "Sum"],
    "open": ["Closed", "Open"],
    "onoff": ["Off", "On"],
    # TURING plays notes (Note: t1-t3 and X1-X3 play up to three voices) or only moves
    # ROUTE's Turing X slots (Mod). Off and Note keep the old Off and On values.
    "mrbmode": ["Off", "Note", "Mod"],
    # A Turing X slot's source: X1, X2 or X3, stepped or smoothed (one parameter, so
    # the four slots fit in FG5's old keys, below parameter 256).
    "xsrc": ["X1", "X1 Smooth", "X2", "X2 Smooth", "X3", "X3 Smooth"],
    "mclock": ["MPC", "Free"],
    "trange": ["/4", "x1", "x4"],
    "tmode": ["Coin", "Clusters", "Drums", "Divide", "3 States", "Markov"],
    "mscale": ["Major", "Minor", "Penta", "Pelog", "Bhairav", "Shri"],
    "mrange": ["%d Oct" % n for n in range(1, 11)],   # 1.0.1: every octave (was 2, 5, 10)
    "bypass": ["Bypass", "On"],
    "rmode": ["BP2", "LP2", "LP4", "HP2", "BP4"],   # BP4 appended: saved modes keep their values
    "rplon": ["Bypass", "HQ", "Eco"],
    "vshape": ["AD", "Hold"],                       # the VCA (FG B): rise and fall, or hold while a key is down               # HQ second: projects saved with "On" open in HQ
    "rkey": ["Off", "50%", "100%"],
    # FG A / FG B into the filter: FM (the FM knob's amount) and Mix added after the first three,
    # so older projects keep theirs
    "rdest": ["Freq", "Res", "Drive", "FM", "Mix"],
    "gseed": ["Note", "MPC Clock", "Latched"],
    "gqual": ["Hi-Fi", "Lo-Fi", "Clean Tape", "Dirty Tape"],
}

# law: float, int, opt, hz, time, slope
# MOSC: Plaits (with Palette's fourth control, TWIST). Model is the slot; Decay and Colour are
# the low-pass gate's; Env > Pitch / Timbre / Morph are Plaits' three attenuverters, which with
# nothing patched set how far the internal decay envelope moves each.
CORE = [
    ("poly", "Polyphony", "opt", "poly", "1"),
    ("model", "Model", "int", (0, ALL_SLOTS - 1, 0, "")),   # the build's slots, then Mates' Rings bank
    ("coarse", "Coarse", "int", (-36, 36, 0, "st")),
    ("fine", "Fine", "float", (-1, 1, 0.0)),
    ("harmonics", "Harmonics", "float", (0, 1, 0.5)),
    ("timbre", "Timbre", "float", (0, 1, 0.5)),
    ("morph", "Morph", "float", (0, 1, 0.5)),
    ("twist", "Twist", "float", (0, 1, 0.5)),
    ("level", "Level", "float", (0, 1, 0.75)),
    ("trig", "Trig", "opt", "trig", "Gate"),
    ("decay", "LPG Decay", "float", (0, 1, 0.5)),
    ("colour", "LPG Colour", "float", (0, 1, 0.5)),
    ("aux_mix", "Aux Mix", "float", (0, 1, 0.0)),
    ("env_pitch", "Env > Pitch", "float", (-1, 1, 0.0)),
    ("env_timbre", "Env > Timbre", "float", (-1, 1, 0.0)),
    ("env_morph", "Env > Morph", "float", (-1, 1, 0.0)),
    ("aux_mode", "Aux Out", "opt", "auxmode", "Stereo"),
    ("sub_osc", "Sub Osc", "opt", "subosc", "Square"),
    ("hold", "Hold", "opt", "hold", "Off"),
    ("atten", "Attenuverters", "opt", "atten", "Stock"),
    ("chord_table", "Chord Table", "int", (0, MAX_TABLES - 1, 0, "")),
]

# Per modulator, wired to frequency, structure, brightness, damping, position.
SRC = [
    ("AD", "Sine", 0.0, "Off", 0.0, 0.42, 0.0, 0.50, 0.0, "Off"),
    ("AD", "Sine", 0.0, "Off", 0.0, 0.42, 0.0, 0.50, 0.0, "Off"),
    ("AD", "Sine", 0.0, "Off", 0.0, 0.42, 0.0, 0.50, 0.0, "Off"),
    ("AD", "Sine", 0.0, "Off", 0.0, 0.42, 0.0, 0.50, 0.0, "Off"),
    ("AD", "Sine", 0.0, "Off", 0.0, 0.42, 0.0, 0.50, 0.0, "Off"),
]
DEST_DEFAULT = ["Pitch", "Timbre", "Morph", "Fine", "Level"]   # the old per-FG routing; unused
SRC_FIELDS = [
    ("type", "Type", "opt", "type"),
    ("shape", "Shape", "opt", "shape"),
    ("rate", "Sync", "hz", None),
    ("sync", "Sync", "opt", "sync"),
    ("attack", "Attack", "time", None),
    ("decay", "Decay", "time", None),
    ("sustain", "Sustain", "float", (0, 1)),
    ("release", "Release", "time", None),
    ("slope", "Slope", "slope", None),
    ("loop", "Loop", "opt", "loop"),
]


def src_params(i, defaults):
    n = i + 1
    vals = {
        "type": defaults[0], "shape": defaults[1], "rate": defaults[2], "sync": defaults[3],
        "attack": defaults[4], "decay": defaults[5], "sustain": defaults[6], "release": defaults[7],
        "slope": defaults[8], "loop": defaults[9],
    }
    out = []
    for field, name, law, opt in SRC_FIELDS:
        key = "s%d_%s" % (n, field)
        label = "FG%d %s" % (n, name)
        if law == "opt":
            out.append((key, label, "opt", opt, vals[field]))
        elif law == "hz":
            out.append((key, label, "hz", vals[field]))
        elif law == "time":
            out.append((key, label, "time", vals[field]))
        elif law == "slope":
            out.append((key, label, "slope", vals[field]))
        else:
            lo, hi = opt
            out.append((key, label, "float", (lo, hi, vals[field])))
    return out


# ---- ROUTE's second page, four Turing X slots (A-D): each sends X1, X2 or X3 (stepped or
# smoothed) to any of ROUTE's destinations with its own depth. FG5 never had a page, so its
# keys carry them (the MPC's screen does not set parameters past 255). The defaults of FG5's
# old keys are chosen so an older project loads them as a slot sending nowhere; Mates.cpp
# also resets the slots when a project saved before the Turing X page loads.
XSLOT = {   # FG5 key -> (name, law, ...)
    "s5_type": ("Turing XA Source", "opt", "xsrc", "X1"),
    "s5_shape": ("Turing XA Dest", "opt", "xtarget", "Off"),
    "s5_rate": ("Turing XB Dest", "opt", "xtarget", "Off"),
    "s5_sync": ("Turing XC Dest", "opt", "xtarget", "Off"),
    "s5_attack": ("Turing XB Source", "opt", "xsrc", "X2"),
    "s5_decay": ("Turing XC Source", "opt", "xsrc", "X3"),
    "s5_sustain": ("Turing XD Dest", "opt", "xtarget", "Off"),
    "s5_release": ("Turing XD Source", "opt", "xsrc", "X2 Smooth"),
    "s5_slope": ("Turing XA Depth", "depth", 0.0),
    "s5_loop": ("Turing XB Depth", "depth", 0.0),
    "s5_depth": ("Turing XC Depth", "depth", 0.0),
    "position_logic": ("Turing XD Depth", "depth", 0.0),
}
# slot k: (source key, dest key, depth key)
XSLOT_KEYS = [("s5_type", "s5_shape", "s5_slope"), ("s5_attack", "s5_rate", "s5_loop"),
              ("s5_decay", "s5_sync", "s5_depth"), ("s5_release", "s5_sustain", "position_logic")]


def xslot(key):
    return (key,) + XSLOT[key]


PARAMS = list(CORE)
for i, d in enumerate(SRC):
    if i == 4:
        PARAMS.extend(xslot("s5_" + f[0]) for f in SRC_FIELDS)
    else:
        PARAMS.extend(src_params(i, d))
for i, dest in enumerate(DEST_DEFAULT):
    n = i + 1
    if n == 5:
        # FG5 never had a page, so its old Dest key now carries the Builds panel's buttons
        # (Mates.cpp): 1-8 play that row of the list, 9 is Reload. The plugin sets it back to
        # 0 once it has seen it. (It must sit below parameter 256: the MPC's screen does not
        # set parameters past 255.)
        PARAMS.append(("s5_dest", "Palette Pick", "int", (0, 9, 0, "")))
    else:
        PARAMS.append(("s%d_dest" % n, "FG%d Dest" % n, "opt", "dest", dest))
    if n == 5:
        PARAMS.append(xslot("s5_depth"))
    else:
        PARAMS.append(("s%d_depth" % n, "FG%d Depth" % n, "float", (-1, 1, 0.0)))
# One Inverse / Or / Sum per generator. The keys stay in their old places; the names
# are the generators. FG5 has no page, and its logic stays so an older project loads.
for key, name in (
    ("frequency_logic", "FG1 Logic"),
    ("structure_logic", "FG2 Logic"),
    ("brightness_logic", "FG3 Logic"),
    ("damping_logic", "FG4 Logic"),
):
    PARAMS.append((key, name, "opt", "logic", "Sum"))
PARAMS.append(xslot("position_logic"))
PARAMS.append(("spring", "Reverb", "float", (0, 1, 0.0)))  # key as in Tings
# Live scope meters on FG1–FG4. The engine writes them from attack, decay, slope
# and the loop phase. Appended so every older index stays put.
for n in range(1, 5):
    PARAMS.append(("s%d_scope" % n, "FG%d Scope" % n, "float", (0, 1, 0.0), "live"))

# The routing matrix: FG1–FG4 each reach all five destinations, with their own depth.
# Order is generator-major (fg1_frequency .. fg1_position, fg2_frequency, ...).
# Since 1.5 the last four are ROUTE's assignable slots 1-4 (each slot's target is its
# routeN_dest; by default Structure, Brightness, Damping and Position, as before), so the
# keys stay and only the names say "Route N".
DESTS = [("frequency", "Pitch"), ("structure", "Route 1"), ("brightness", "Route 2"),
         ("damping", "Route 3"), ("position", "Route 4")]   # keys as in Tings: slot 0 and slots 1-4
for n in range(1, 5):
    for key, short in DESTS:
        PARAMS.append(("fg%d_%s" % (n, key), "FG%d>%s" % (n, short), "depth", 0.0))
# How the generators that reach one destination are mixed: Inverse / Or / Sum.
for key, short in DESTS:
    PARAMS.append(("%s_mix" % key, "%s Mix" % short, "opt", "logic", "Sum"))
# Off: only the knob-driven pictures update. On: playheads, EOR/EOC lights and the
# mix meters move with the generators (a screen update at most every 100 ms).
PARAMS.append(("live_view", "Live View", "opt", "onoff", "Off"))
# Display-only values the plugin writes for the skin's film strips. Not for automation.
DISPLAY = ["mosc_wave", "mosc_engine", "mosc_lpg"]   # MOSC's waveform, the slot's engine, the LPG
DISPLAY += ["fg%d_shape" % n for n in range(1, 5)]
DISPLAY += ["fg%d_phase" % n for n in range(1, 5)]
DISPLAY += ["fg%d_leds" % n for n in range(1, 5)]
DISPLAY += ["%s_range" % k for k, _ in DESTS]
DISPLAY += ["%s_out" % k for k, _ in DESTS]
for key in DISPLAY:
    PARAMS.append((key, "View " + key.replace("_", " ").title(), "disp", 0.0, "live"))

# ---- 1.3: TURING (was MRBLES), Mutable Instruments Marbles' random engine playing Tings -----------
# One trigger output (Tings' notes) and one CV output (pitch above the last MIDI note).
PARAMS += [
    ("mrb_on", "Turing", "opt", "mrbmode", "Off"),
    ("mrb_clock", "Turing Clock", "opt", "mclock", "MPC"),
    ("mrb_trange", "Turing t Range", "opt", "trange", "x1"),
    ("mrb_tmode", "Turing t Mode", "opt", "tmode", "Coin"),
    ("mrb_scale", "Turing Scale", "opt", "mscale", "Minor"),
    ("mrb_rate", "Turing Rate", "float", (0, 1, 0.5)),
    ("mrb_tbias", "Turing t Bias", "float", (0, 1, 0.5)),
    ("mrb_jitter", "Turing Jitter", "float", (0, 1, 0.0)),
    ("mrb_gate", "Turing Gate", "float", (0, 1, 0.5)),
    ("mrb_spread", "Turing Spread", "float", (0, 1, 0.5)),
    ("mrb_xbias", "Turing X Bias", "float", (0, 1, 0.5)),
    ("mrb_steps", "Turing Steps", "float", (0, 1, 0.5)),
    ("mrb_range", "Turing Range", "opt", "mrange", "2 Oct"),
    ("mrb_dejavu", "Turing Deja Vu", "float", (0, 1, 0.0)),
    ("mrb_length", "Turing Length", "float", (0, 1, 0.75)),
    ("mrb_dv_t", "Turing DV t", "opt", "onoff", "On"),
    ("mrb_dv_x", "Turing DV X", "opt", "onoff", "On"),
]
# The page's sequence picture: one column per step of a 16-step ring, the current step,
# the deja vu loop, and the pitch distribution. Written by Tings.cpp.
MRB_DISPLAY = ["mrb_col%d" % n for n in range(1, 17)] + ["mrb_head", "mrb_loop", "mrb_dist"]
for key in MRB_DISPLAY:
    PARAMS.append((key, "View " + key.replace("_", " ").title(), "disp", 0.0, "live"))

# ---- 1.4: FLTR (was RIPLE), a Ripples-style 4-pole filter after the resonator, with its own two
# function generators. Bypassed by default, so older projects sound as they did.
PARAMS += [
    ("rpl_on", "Fltr", "opt", "rplon", "HQ"),
    ("rpl_mode", "Fltr Mode", "opt", "rmode", "LP4"),
    ("rpl_freq", "Fltr Freq", "float", (0, 1, 1.0)),     # starts wide open, flat and clean
    ("rpl_res", "Fltr Res", "float", (0, 1, 0.0)),
    ("rpl_drive", "Fltr Drive", "float", (0, 1, 0.0)),
    ("rpl_mix", "Fltr Mix", "float", (0, 1, 1.0)),
    ("rpl_fm", "Unused (Fltr FM)", "depth", 0.0),     # 1.0.1: FM left the page (FG A has a depth); read once to migrate
    ("rpl_key", "Fltr Key Track", "float", (0, 2, 0.0)),   # 0..2 = 0..100%, so the old Off / 50% / 100% load as they were
]
# FG B is the VCA after the filter since 1.0.1: its depth is the VCA depth (0 open; negative ducks)
# and its dest is no longer used (read once to migrate older projects).
# 1.0.1 defaults: every rise starts at 0, FG A's depth halfway, the VCA's all the way.
for tag, name, dest, depth in (("rpa", "Fltr FGA", "Freq", 0.5), ("rpb", "VCA", "Res", 1.0)):
    PARAMS += [
        ("%s_attack" % tag, "%s Rise" % name, "time", 0.0),
        ("%s_decay" % tag, "%s Fall" % name, "time", 0.42),
        ("%s_slope" % tag, "%s Slope" % name, "slope", 0.0),
        ("%s_depth" % tag, "%s Depth" % name, "depth", depth),
        ("%s_loop" % tag, "%s Loop" % name, "opt", "loop", "Off"),
        ("%s_dest" % tag, "%s Dest" % name, "opt", "rdest", dest),
    ]
# 1.0.1: rpl_view (FLTR's old response graph) is the VCA's shape switch now (the key stays: params.lock)
PARAMS.append(("rpl_view", "VCA Shape", "opt", "vshape", "Hold"))
RPL_DISPLAY = ["rpl_sweep", "rpa_shape", "rpb_shape"]
for key in RPL_DISPLAY:
    PARAMS.append((key, "View " + key.replace("_", " ").title(), "disp", 0.0, "live"))


# ---- 1.5: GRAIN, Mutable Instruments Beads' granular processor after the filter, into the
# one Beads reverb (its REVERB knob is "spring", shared with RES). Since 1.7 on by default,
# as a delay (SIZE fully clockwise) seeded by notes.
# The knobs keep Beads' pot positions (0..1); tings_core.h applies Beads' own laws.
PARAMS += [
    ("grn_on", "Grain", "opt", "bypass", "On"),
    ("grn_freeze", "Grain Freeze", "opt", "onoff", "Off"),
    ("grn_seed", "Grain Seed", "opt", "gseed", "Note"),
    ("grn_quality", "Grain Quality", "opt", "gqual", "Clean Tape"),
    ("grn_time", "Grain Time", "float", (0, 1, 0.3)),
    ("grn_size", "Grain Size", "float", (0, 1, 1.0)),   # fully clockwise: Beads' delay
    ("grn_shape", "Grain Shape", "float", (0, 1, 0.6)),
    ("grn_pitch", "Grain Pitch", "float", (0, 1, 0.5)),
    ("grn_time_rnd", "Grain Time Rnd", "float", (0, 1, 0.5)),
    ("grn_size_rnd", "Grain Size Rnd", "float", (0, 1, 0.5)),
    ("grn_shape_rnd", "Grain Shape Rnd", "float", (0, 1, 0.5)),
    ("grn_pitch_rnd", "Grain Pitch Rnd", "float", (0, 1, 0.5)),
    ("grn_density", "Grain Density", "float", (0, 1, 0.7)),
    ("grn_feedback", "Grain Feedback", "float", (0, 1, 0.0)),
    ("grn_mix", "Grain Dry/Wet", "float", (0, 1, 0.0)),   # 1.7.1: fully dry by default
]
# The cloud picture: which strip (size x pitch randomness) and which frame (time x time
# randomness). Written by Tings.cpp.
GRN_DISPLAY = ["grn_cloud", "grn_strip"]
for key in GRN_DISPLAY:
    PARAMS.append((key, "View " + key.replace("_", " ").title(), "disp", 0.0, "live"))

# ---- 1.5: ROUTE's four slots take any Q-Link knob of any page as their destination.
# The list follows the pages (RES, FLTR, GRAIN, FG, TURING); ROUTE's own depths are left
# out (a generator does not route its own routing). Frequency joined in 1.6. Index 0 is Off. tings_core.h reads ROUTE_TARGET[] for the
# parameter each entry moves.
ROUTE_TARGETS = [
    ("coarse", "MOSC Pitch"), ("model", "MOSC Model"), ("harmonics", "MOSC Harmonics"),
    ("timbre", "MOSC Timbre"), ("morph", "MOSC Morph"), ("twist", "MOSC Twist"),
    ("grn_mix", "MOSC Grain D/W"), ("spring", "MOSC Reverb"),
    ("decay", "SET LPG Decay"), ("colour", "SET LPG Colour"), ("aux_mix", "SET Aux Mix"), ("level", "SET Level"),
    ("env_pitch", "SET Env>Pitch"), ("env_timbre", "SET Env>Timbre"), ("env_morph", "SET Env>Morph"),
    ("fine", "SET Fine"),
    ("rpl_freq", "FLTR Cutoff"), ("rpl_res", "FLTR Resonance"), ("rpl_drive", "FLTR Drive"), ("rpl_mix", "FLTR Mix"),
    ("rpa_attack", "FLTR FGA Rise"), ("rpa_decay", "FLTR FGA Fall"), ("rpa_slope", "FLTR FGA Slope"),
    ("rpa_depth", "FLTR FGA Depth"),
    ("rpb_attack", "FLTR VCA Rise"), ("rpb_decay", "FLTR VCA Fall"), ("rpb_slope", "FLTR VCA Slope"),
    ("rpb_depth", "FLTR VCA Depth"),
    ("grn_time", "GRAIN Time"), ("grn_size", "GRAIN Size"), ("grn_shape", "GRAIN Shape"), ("grn_pitch", "GRAIN Pitch"),
    ("grn_time_rnd", "GRAIN Time Rnd"), ("grn_size_rnd", "GRAIN Size Rnd"), ("grn_shape_rnd", "GRAIN Shape Rnd"),
    ("grn_pitch_rnd", "GRAIN Pitch Rnd"), ("grn_density", "GRAIN Density"), ("grn_feedback", "GRAIN Feedback"),
] + [("s%d_%s" % (n, k), "FG%d %s" % (n, lab)) for n in range(1, 5)
     for k, lab in [("attack", "Rise"), ("decay", "Fall"), ("slope", "Slope"), ("rate", "Clock")]] + [
    ("mrb_rate", "TURING Rate"), ("mrb_tbias", "TURING t Bias"), ("mrb_jitter", "TURING Jitter"),
    ("mrb_gate", "TURING Gate"), ("mrb_spread", "TURING Spread"), ("mrb_xbias", "TURING X Bias"),
    ("mrb_steps", "TURING Steps"), ("mrb_range", "TURING Range"), ("mrb_dejavu", "TURING Deja Vu"),
    ("mrb_length", "TURING Length"),
]
OPTS["rtarget"] = ["Off"] + [lab for _, lab in ROUTE_TARGETS]
# A Turing X slot may also go to Notes: its output (t with its X) plays MOSC, in either
# TURING mode. Last, so ROUTE's list keeps its numbers.
OPTS["xtarget"] = OPTS["rtarget"] + ["Notes"]
for n, default in enumerate(["MOSC Harmonics", "MOSC Timbre", "MOSC Morph", "MOSC Twist"], 1):
    PARAMS.append(("route%d_dest" % n, "Route %d Dest" % n, "opt", "rtarget", default))


# ---- MOSC's pictures that depend on the Palette build, which only the plugin knows: the
# engine in every slot (for the model picker), how many slots and chord tables the build has,
# and whether it came from a file. Written by Mates.cpp.
# 1.2: these indices held slot1_engine..slot32_engine (display-only). The MPC's screen can
# set only parameters below 256, so SIGNS took them over (the keys changed, so a project
# saved before carries nothing into them) and the slot engines moved to the end (slotN_eng).
#   SIGNS: 8 phase-shifted sines, one rate and one depth, each lane to any ROUTE destination.
OPTS["ssync"] = ["Free", "MPC"]
SIGNS_PARAMS = [
    ("signs_rate", "Signs Rate", "float", (0, 1, 0.515)),     # 0.01 Hz * 2000^v: 0.5 Hz
    ("signs_depth", "Signs Depth", "float", (0, 1, 0.5)),
    ("signs_sync", "Signs Sync", "opt", "ssync", "Free"),
] + [("lane%d_dest" % n, "Lane %d Dest" % n, "opt", "rtarget", "Off") for n in range(1, 9)] + [
    ("lane%d_amt" % n, "Lane %d Amt" % n, "float", (-1, 1, 1.0)) for n in range(1, 9)] + [
    ("lane_sel", "Lane", "int", (1, 8, 1, "")),
    ("lane_amt", "Lane Amt", "float", (-1, 1, 1.0)),
    ("signs_random", "Signs Random", "opt", "onoff", "Off"),
]
# FG1-FG4 RETRIG: a looping generator restarts its cycle on each note (Off: it runs on).
SIGNS_PARAMS += [("s%d_retrig" % n, "FG%d Retrig" % n, "opt", "onoff", "Off") for n in range(1, 5)]
# 1.2: RANDOM deals only the first N lanes (as Friends 1.3.7); the rest keep theirs
SIGNS_PARAMS += [("signs_rand_n", "Signs Rand Lanes", "int", (1, 8, 8, ""))]
SIGNS_PARAMS += [("spare%d" % n, "Unused %d" % n, "disp", 0.0, "live") for n in range(6, 11)]
assert len(SIGNS_PARAMS) == MAX_SLOTS
PARAMS += SIGNS_PARAMS
PAL_DISPLAY = ["pal_slots", "pal_tables", "pal_source"]
for key in PAL_DISPLAY:
    PARAMS.append((key, "View " + key.replace("_", " ").title(), "disp", 0.0, "live"))

# ---- Switching builds on the MPC (MOSC's second page). Two commands the screen's buttons
# send (the plugin sets them back to 0 once it has seen them, so presets and projects never
# carry one): Pick plays row 1-8 of the Builds list; Reload looks on the drives again. Then
# what the screen shows, all written by the plugin; most are text (Mates.cpp formatValue):
# the build playing, where it is, how many builds were found, each row's name and details.
PARAMS.append(("pal_pick", "Unused (Pick)", "int", (0, 8, 0, "")))     # moved to s5_dest
PARAMS.append(("pal_cmd", "Unused (Reload)", "int", (0, 1, 0, "")))    # moved to s5_dest
PAL_LIST_DISPLAY = (["pal_playing", "pal_count", "pal_state", "pal_name", "pal_where"]
                    + ["pal_row%d" % n for n in range(1, 9)] + ["pal_det%d" % n for n in range(1, 9)])
for key in PAL_LIST_DISPLAY:
    PARAMS.append((key, "View " + key.replace("_", " ").title(), "disp", 0.0, "live"))


# ---- TURING's t2/t3 and X2/X3 in the sequence picture (one column per step for each,
# as mrb_col1..16 are t1/X1's), and X1-X3 now, for ROUTE's Turing X meters. Written by Mates.cpp.
MRB_LANE_DISPLAY = (["mrb_l2_%d" % n for n in range(1, 17)] + ["mrb_l3_%d" % n for n in range(1, 17)]
                    + ["mrb_x1", "mrb_x2", "mrb_x3"])
for key in MRB_LANE_DISPLAY:
    PARAMS.append((key, "View " + key.replace("_", " ").title(), "disp", 0.0, "live"))

# 1.2: the engine in every slot of the build, for the model picker (were slotN_engine, whose
# indices SIGNS took). Written by Mates.cpp.
SLOT_ENG_DISPLAY = ["slot%d_eng" % n for n in range(1, MAX_SLOTS + 1)]
for key in SLOT_ENG_DISPLAY:
    PARAMS.append((key, "View Slot %s Engine" % key[4:-4], "disp", 0.0, "live"))


def json_param(p):
    key, name, law = p[0], p[1], p[2]
    d = {"key": key, "name": name}
    if law == "opt":
        d["options"] = OPTS[p[3]]
        d["default"] = p[4]
    elif law == "int":
        lo, hi, df, unit = p[3]
        d.update(min=lo, max=hi, default=df, unit=unit, display="int")
    elif law == "hz":
        d.update(min=0, max=1, default=p[3], dynamic_display=True)
    elif law == "time":
        d.update(min=0, max=1, default=p[3], dynamic_display=True)
    elif law == "slope":
        d.update(min=-1, max=1, default=p[3], dynamic_display=True)
    elif law == "depth":
        d.update(min=-1, max=1, default=p[3], dynamic_display=True)
    elif law == "disp":
        d.update(min=0, max=1, default=p[3])
    else:
        lo, hi, df = p[3]
        d.update(min=lo, max=hi, default=df)
    if len(p) > 4 and p[4] == "live":
        d["live"] = True
    return d


def engine_default(p):
    law = p[2]
    if law == "opt":
        return float(OPTS[p[3]].index(p[4]))
    if law == "int":
        return float(p[3][2])
    if law in ("hz", "time", "slope", "depth", "disp"):
        return float(p[3])
    return float(p[3][2])


def engine_min(p):
    law = p[2]
    if law == "opt":
        return 0.0
    if law == "int":
        return float(p[3][0])
    if law in ("hz", "time", "disp"):
        return 0.0
    if law in ("slope", "depth"):
        return -1.0
    return float(p[3][0])


def engine_max(p):
    law = p[2]
    if law == "opt":
        return float(len(OPTS[p[3]]) - 1)
    if law == "int":
        return float(p[3][1])
    if law in ("hz", "time", "disp", "slope", "depth"):
        return 1.0
    return float(p[3][1])


LAW_ID = {"float": 0, "int": 1, "opt": 2, "hz": 3, "time": 4, "slope": 5, "depth": 6, "disp": 7}

ENUMS = []
for i, p in enumerate(PARAMS):
    ENUMS.append("P_%s = %d" % (p[0].upper(), i))


def preset_values(overrides, for_json=False):
    base = {}
    for p in PARAMS:
        # Live meters are written by the DSP; keep them out of the Mac preset
        # file so host_test does not expect a stale 0 after A/D reshape them.
        if for_json and len(p) > 4 and p[4] == "live":
            continue
        law = p[2]
        if law == "opt":
            base[p[0]] = p[4]
        elif law == "int":
            base[p[0]] = p[3][2]
        elif law in ("hz", "time", "slope", "depth", "disp"):
            base[p[0]] = p[3]
        else:
            base[p[0]] = p[3][2]
    base.update(overrides)
    return base


# Factory programs. The slots are the build's, so these set the model by slot number:
# with the built-in build, 1 Virtual Analog, 9 Chords, 13 Modal Resonator, 17 Vowel FOF,
# 8 Acid, 12 Helix.
PRESETS = [
    ("Init", {}),
    ("Acid Line", {"model": 7, "trig": "Vel Trig", "harmonics": 0.7, "timbre": 0.45,
                   "morph": 0.25, "env_morph": 0.6, "decay": 0.35, "coarse": -12}),
    ("Chord Pad", {"poly": "2", "model": 8, "harmonics": 0.45, "morph": 0.62, "decay": 0.75,
                   "spring": 0.4, "grn_mix": 0.2}),
    ("Modal Bell", {"poly": "4", "model": 12, "trig": "Trigger", "harmonics": 0.62, "timbre": 0.55,
                    "morph": 0.6, "spring": 0.35}),
    ("Vowel Choir", {"poly": "4", "model": 16, "timbre": 0.3, "morph": 0.55, "spring": 0.45,
                     "s2_loop": "Loop", "s2_attack": 0.6, "s2_decay": 0.6, "fg2_structure": 0.25}),
    ("Helix Rise", {"model": 11, "timbre": 0.62, "morph": 0.15, "twist": 0.7, "spring": 0.5}),
]


def embed_palette():
    """design/data/builtin.plaits-palette.json, the build built into the plugin (the one Mates
    plays before it finds others). The project's palette/ folder is for the install script."""
    path = os.path.join(ROOT, "design", "data", "builtin.plaits-palette.json")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    json.loads(text)
    files = [path]
    lines = ["// generated by gen_params.py from design/data/%s: the build built into Mates."
             % os.path.basename(files[0]),
             "// Do not edit.",
             "#pragma once", "static const char PALETTE_DEFAULT_JSON[] ="]
    raw = text.encode("utf-8")
    for i in range(0, len(raw), 160):
        chunk = raw[i:i + 160]
        lit = "".join(chr(b) if 32 <= b < 127 and b not in (34, 92) else "\\%03o" % b for b in chunk)
        lines.append('    "%s"' % lit)
    lines[-1] += ";"
    with open(os.path.join(ROOT, "src", "palette", "palette_default.h"), "w") as f:
        f.write("\n".join(lines) + "\n")


def check_lock():
    """vst/params.lock is every key ever shipped, in order. The table may only add to its end."""
    path = os.path.join(ROOT, "vst", "params.lock")
    keys = [p[0] for p in PARAMS]
    old = []
    if os.path.exists(path):
        with open(path) as f:
            old = [l.strip() for l in f if l.strip()]
    if keys[:len(old)] != old:
        for i, (a, b) in enumerate(zip(old, keys)):
            if a != b:
                raise SystemExit("gen_params.py: parameter %d is %r, but projects know it as %r. "
                                 "Append new parameters at the end; never reorder." % (i, b, a))
        raise SystemExit("gen_params.py: the table lost parameters that params.lock still lists.")
    if len(keys) > len(old):
        with open(path, "w") as f:
            f.write("\n".join(keys) + "\n")


def main():
    check_lock()
    embed_palette()
    params = [json_param(p) for p in PARAMS]
    doc = {
        "name": "Mates",
        "sections": [
            {"label": "MOSC", "keys": ["poly", "model", "harmonics", "timbre", "morph", "twist", "coarse", "trig",
                                       "spring"]},
            {"label": "Settings", "keys": ["decay", "colour", "aux_mix", "level", "env_pitch", "env_timbre",
                                          "env_morph", "fine", "aux_mode", "sub_osc", "hold", "atten",
                                          "chord_table"]},
            {"label": "Logic", "keys": [
                "frequency_logic", "structure_logic", "brightness_logic", "damping_logic"]},
        ],
        "params": params,
    }
    doc["sections"].append({"label": "Turing X", "keys": [k for slot in XSLOT_KEYS for k in slot]})
    for i in range(4):
        n = i + 1
        keys = ["s%d_%s" % (n, f[0]) for f in SRC_FIELDS]
        keys += ["s%d_dest" % n, "s%d_depth" % n]
        doc["sections"].append({"label": "FG%d" % n, "keys": keys})
    doc["sections"].append({"label": "Fltr", "keys": [p[0] for p in PARAMS if p[0][:4] in ("rpl_", "rpa_", "rpb_") and len(p) < 5]})
    doc["sections"].append({"label": "Grain", "keys": [p[0] for p in PARAMS if p[0].startswith("grn_") and len(p) < 5]})
    doc["sections"].append({"label": "Turing", "keys": [p[0] for p in PARAMS if p[0].startswith("mrb_") and len(p) < 5]})
    doc["sections"].append({"label": "Routing", "keys": [
        p[0] for p in PARAMS if (p[2] == "depth" or (p[0].endswith("_mix") and p[0][:4] not in ("rpl_", "grn_")))
        and not p[1].startswith("Unused")] + ["route%d_dest" % n for n in range(1, 5)] + ["live_view"]})
    with open(os.path.join(ROOT, "vst", "params.json"), "w") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    presets = {"presets": [{"name": n, "values": preset_values(o, for_json=True)} for n, o in PRESETS]}
    with open(os.path.join(ROOT, "vst", "presets.json"), "w") as f:
        json.dump(presets, f, indent=2)
        f.write("\n")

    lines = [
        "/* generated by gen_params.py — do not edit */",
        "#pragma once",
        "enum {",
        "    " + ",\n    ".join(ENUMS) + ",",
        "    P_COUNT = %d" % len(PARAMS),
        "};",
        "enum { LAW_FLOAT = 0, LAW_INT = 1, LAW_OPT = 2, LAW_HZ = 3, LAW_TIME = 4, LAW_SLOPE = 5, LAW_DEPTH = 6, LAW_DISP = 7 };",
        "typedef struct { const char *key; float min, max, def; int law; } tings_pdef_t;",
        "static const tings_pdef_t PDEF[P_COUNT] = {",
    ]
    def cfloat(x):
        s = "%.8g" % x
        if "." not in s and "e" not in s.lower():
            s += ".0"
        return s + "f"

    for p in PARAMS:
        lines.append('    {"%s", %s, %s, %s, %d},' % (
            p[0], cfloat(engine_min(p)), cfloat(engine_max(p)), cfloat(engine_default(p)), LAW_ID[p[2]]))
    lines.append("};")

    # Screen names, option lists and factory programs, for the MPC build (src/Tings.cpp).
    def cstr(x):
        return '"%s"' % str(x).replace("\\", "\\\\").replace('"', '\\"')

    opt_max = max(len(v) for v in OPTS.values())
    lines.append("static const char *const PNAME[P_COUNT] = {")
    for p in PARAMS:
        lines.append("    %s," % cstr(p[1]))
    lines.append("};")
    lines.append("enum { POPT_MAX = %d };" % opt_max)
    lines.append("/* Option names of an opt parameter, in value order. The list ends at the first NULL. */")
    lines.append("static const char *const POPT[P_COUNT][POPT_MAX] = {")
    for p in PARAMS:
        opts = OPTS[p[3]] if p[2] == "opt" else []
        lines.append("    {%s}," % (", ".join(cstr(o) for o in opts) if opts else "0"))
    lines.append("};")
    lines.append("/* ROUTE's slot destinations: the parameter each option of route1_dest..route4_dest")
    lines.append(" * moves (option 0, Off, moves none). */")
    lines.append("enum { ROUTE_TARGET_N = %d };" % (len(ROUTE_TARGETS) + 1))
    lines.append("static const int ROUTE_TARGET[ROUTE_TARGET_N] = {-1, %s};" % ", ".join(
        "P_" + k.upper() for k, _ in ROUTE_TARGETS))
    lines.append("enum { PRESET_COUNT = %d };" % len(PRESETS))
    lines.append("static const char *const PRESET_NAME[PRESET_COUNT] = {%s};" % ", ".join(cstr(n) for n, _ in PRESETS))
    lines.append("/* One row per preset, one value per parameter, in the engine's units. */")
    lines.append("static const float PRESET_VALUE[PRESET_COUNT][P_COUNT] = {")
    for _, overrides in PRESETS:
        vals = preset_values(overrides)
        row = []
        for p in PARAMS:
            v = vals[p[0]]
            row.append(cfloat(float(OPTS[p[3]].index(v)) if p[2] == "opt" else float(v)))
        lines.append("    {%s}," % ", ".join(row))
    lines.append("};")
    with open(os.path.join(ROOT, "src", "param_data.h"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote %d params" % len(PARAMS))


if __name__ == "__main__":
    main()
