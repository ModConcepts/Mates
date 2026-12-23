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
    "vshape": ["AD", "Hold", "Drone"],              # the VCA (FG B): rise and fall, hold while a key is down, or always open               # HQ second: projects saved with "On" open in HQ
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
    # 1.0.1: FM left the page (FG A has a depth; a pre-1.0.1 project's FM is read once to migrate).
    # 1.5: the key carries LFO's SHAPE (sine > triangle > saw > square), a free index below 256
    ("rpl_fm", "LFO Shape", "float", (0, 1, 0.0)),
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
    ("signs_rate", "LFO Rate", "float", (0, 1, 0.515)),     # 0.01 Hz * 2000^v: 0.5 Hz
    ("signs_depth", "LFO Depth", "float", (0, 1, 0.5)),
    ("signs_sync", "LFO Sync", "opt", "ssync", "Free"),
] + [("lane%d_dest" % n, "Lane %d Dest" % n, "opt", "rtarget", "Off") for n in range(1, 9)] + [
    ("lane%d_amt" % n, "Lane %d Amt" % n, "float", (-1, 1, 1.0)) for n in range(1, 9)] + [
    ("lane_sel", "Lane", "int", (1, 8, 1, "")),
    ("lane_amt", "Lane Amt", "float", (-1, 1, 1.0)),
    ("signs_random", "LFO Random", "opt", "onoff", "Off"),
]
# FG1-FG4 RETRIG: a looping generator restarts its cycle on each note (Off: it runs on).
SIGNS_PARAMS += [("s%d_retrig" % n, "FG%d Retrig" % n, "opt", "onoff", "Off") for n in range(1, 5)]
# 1.2: RANDOM deals only the first N lanes (as Friends 1.3.7); the rest keep theirs
SIGNS_PARAMS += [("signs_rand_n", "LFO Rand Lanes", "int", (1, 8, 8, ""))]
# 1.4: MPE. The five spare keys below 256 (the MPC's screen sets only parameters below 256) carry
# Mates' own expression settings: where a note's pressure (MPE Press, or the pads' aftertouch)
# and its slide (MPE Slide, CC 74) go, and how far. The keys stay spare6..spare10 (params.lock);
# a project saved before 1.4 loads 0 into them: Press and Slide Off, so it plays as it did.
# spare10 mirrors the SDK's MPE On (which sits past 255, appended by enableMpe in Mates.cpp).
OPTS["xdest"] = ["Off", "Timbre", "Morph", "Harmonics", "Twist", "LPG Colour", "LPG Decay", "Cutoff"]
SIGNS_PARAMS += [
    ("spare6", "Press To", "opt", "xdest", "Off"),
    ("spare7", "Press Amount", "float", (-1, 1, 0.5)),
    ("spare8", "Slide To", "opt", "xdest", "Off"),
    ("spare9", "Slide Amount", "float", (-1, 1, 0.5)),
    ("spare10", "MPE", "opt", "onoff", "Off"),
]
assert len(SIGNS_PARAMS) == MAX_SLOTS
PARAMS += SIGNS_PARAMS
# 1.5: pal_slots (index 255, below 256 so the screen can set it) carries LFO's SPREAD: how far
# apart the eight lanes are, 0 (together) to 100% (an eighth of a cycle each, as before 1.5).
# A project saved before 1.5 gets 100% on load (Mates.cpp, "LF1"). The slot count it showed
# moved to pal_nslots, at the end.
PARAMS.append(("pal_slots", "LFO Spread", "float", (0, 1, 1.0)))
PAL_DISPLAY = ["pal_tables", "pal_source"]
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


# ---- 1.4: live displays, all written by Mates.cpp.
# A ring of light round every knob a modulator can move (ROUTE's targets, and the MPE ones):
# the value it is playing at now, 0 while nothing moves it.
RING_KEYS = [k for k, _ in ROUTE_TARGETS if k not in ("coarse", "model", "mrb_range")]
# MPE: each voice's pressure, slide and bend, and the output level (the meter in the header).
EXPR_DISPLAY = (["ring_" + k for k in RING_KEYS]
                + ["v%d_press" % n for n in range(1, 5)] + ["v%d_slide" % n for n in range(1, 5)]
                + ["v%d_bend" % n for n in range(1, 5)] + ["out_level", "mpe_state"]
                # SIGNS: the eight lanes scrolling past (frame 0: too fast to follow, the still
                # picture), and each lane's value now, for its destination card
                + ["signs_scope"] + ["sg_lane%d" % n for n in range(1, 9)]
                # 1.5: the build's slot count (was pal_slots), and the LFO's lanes as drawn (SHAPE x SPREAD)
                + ["pal_nslots", "signs_wave"])
# Room for later displays: new parameters must come before the SDK's MPE parameters, which
# enableMpe() appends after the last of these.
EXPR_DISPLAY += ["spare_d%d" % n for n in range(1, 97 - len(EXPR_DISPLAY) + 1)]
for key in EXPR_DISPLAY:
    PARAMS.append((key, "View " + key.replace("_", " ").title(), "disp", 0.0, "live"))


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


# Factory programs (1.2). Every one is written for the build built into Mates ("Stock",
# 24 slots) and Mates' own Rings bank (Model 32-37), so it sounds the same on every MPC.
# Stock slots: 0 VA, 1 Waveshaping, 2 2-op FM, 3 Granular Formant, 4 Harmonic, 5 Wavetable,
# 6 Chords, 7 Speech, 8 Swarm, 9 Filtered Noise, 10 Particle Noise, 11 Inharmonic String,
# 12 Modal Resonator, 13 Bass Drum, 14 Snare, 15 Hi-Hat, 16 VA VCF, 17 Phase Distortion,
# 18-20 DX7 banks, 21 Wave Terrain, 22 String Machine, 23 Chiptune.
# Rings bank: 32 Modal, 33 Sympathetic, 34 String, 35 FM Voice, 36 Quantized, 37 String+Verb.
import math as _m

VA, SHAPE, FM2, FORMANT, HARM, WTBL, CHORD, SPEECH, SWARM, FNOISE, PNOISE, KSTRING, MODAL, \
    BD, SD, HH, VCF, PD, DXA, DXB, DXC, TERRAIN, STRINGS, CHIP = range(24)
R_MODAL, R_SYMP, R_STRING, R_FM, R_QUANT, R_VERB = range(32, 38)


def T(ms):
    """An FG / VCA time knob for a time in ms (4 ms - 8 s, exponential)."""
    return round(_m.log(max(4.0, ms) / 4.0) / _m.log(2000.0), 3)


def F(hz):
    """FLTR Freq for a cutoff in Hz (20 Hz - 20 kHz)."""
    return round(min(1.0, max(0.0, _m.log2(hz / 20.0) / 9.9658)), 3)


def HZ(hz):
    """SIGNS Rate for a rate in Hz (0.01 - 20 Hz)."""
    return round(min(1.0, max(0.0, _m.log(hz / 0.01) / _m.log(2000.0))), 3)


CLK = {"free": 0.0, "/8": 0.125, "/4": 0.25, "/3": 0.375, "x1": 0.5, "x2": 0.625, "x3": 0.75, "x4": 0.875, "x8": 1.0}
LEN = {2: 0.08, 3: 0.22, 4: 0.37, 5: 0.47, 6: 0.57, 7: 0.67, 8: 0.74, 10: 0.81, 12: 0.88, 14: 0.95, 16: 1.0}
LOCK = 0.5                                     # Deja Vu at noon: the loop repeats exactly


def fg(n, dest, depth, rise, fall, slope=0.0, loop=False, clock="free", retrig=False):
    """FG n sends to its own route (FG1 > Route 1 ...) with `depth`."""
    key = ["structure", "brightness", "damping", "position"][n - 1]
    d = {"route%d_dest" % n: dest, "fg%d_%s" % (n, key): depth, "s%d_attack" % n: T(rise),
         "s%d_decay" % n: T(fall), "s%d_slope" % n: slope, "s%d_loop" % n: "Loop" if loop else "Off",
         "s%d_rate" % n: CLK[clock], "s%d_retrig" % n: "On" if retrig else "Off"}
    return d


def lanes(rate_hz=None, depth=0.5, sync="Free", beats=None, **dests):
    """SIGNS: lanes as lane3=("FLTR Cutoff", 0.4)."""
    d = {"signs_depth": depth, "signs_sync": sync}
    if rate_hz:
        d["signs_rate"] = HZ(rate_hz)
    if beats:                                  # MPC-synced: one cycle every `beats` beats at 120 BPM
        d["signs_sync"] = "MPC"
        d["signs_rate"] = HZ(2.0 / beats)
    for k, (dest, amt) in dests.items():
        d["%s_dest" % k] = dest
        d["%s_amt" % k] = amt
    return d


def turing(mode="Off", tmode="Coin", trange="x1", rate=0.5, tbias=0.5, jitter=0.0, gate=0.5, scale="Minor",
           spread=0.4, xbias=0.5, steps=0.7, octs=1, dejavu=0.5, length=8, dvt="On", dvx="On", **x):
    """TURING, set up for every preset (Off ones too: switch it to NOTE or MOD and it grooves)."""
    d = {"mrb_on": mode, "mrb_clock": "MPC", "mrb_tmode": tmode, "mrb_trange": trange, "mrb_rate": rate,
         "mrb_tbias": tbias, "mrb_jitter": jitter, "mrb_gate": gate, "mrb_scale": scale, "mrb_spread": spread,
         "mrb_xbias": xbias, "mrb_steps": steps, "mrb_range": "%d Oct" % octs, "mrb_dejavu": dejavu,
         "mrb_length": LEN[length], "mrb_dv_t": dvt, "mrb_dv_x": dvx}
    keys = {"xa": ("s5_type", "s5_shape", "s5_slope"), "xb": ("s5_attack", "s5_rate", "s5_loop"),
            "xc": ("s5_decay", "s5_sync", "s5_depth"), "xd": ("s5_release", "s5_sustain", "position_logic")}
    for k, (src, dest, amt) in x.items():
        ks, kd, ka = keys[k]
        d.update({ks: src, kd: dest, ka: amt})
    return d


# A TURING X slot on MOSC Pitch moves by the scale's own steps when its depth is this with a
# 1-octave Range (X's 0..1 V spread over -6..+6 semitones: COARSE +6 puts 0 V on the note).
X_PITCH_1OCT = 0.5946


def filt(freq, res=0.0, mode="LP4", drive=0.0, key=0.0, env=0.0, rise=0, fall=300, slope=0.0, dest="Freq",
         loop=False, mix=1.0):
    return {"rpl_on": "HQ", "rpl_mode": mode, "rpl_freq": freq, "rpl_res": res, "rpl_drive": drive, "rpl_key": key,
            "rpl_mix": mix, "rpa_depth": env, "rpa_attack": T(rise), "rpa_decay": T(fall), "rpa_slope": slope,
            "rpa_dest": dest, "rpa_loop": "Loop" if loop else "Off"}


def vca(rise=0, fall=100, shape="Hold", slope=0.0, depth=1.0):
    return {"rpb_attack": T(rise), "rpb_decay": T(fall), "rpb_slope": slope, "rpb_depth": depth, "rpl_view": shape}


GRN_BUF_S = {"Hi-Fi": 4.35, "Lo-Fi": 5.80, "Clean Tape": 11.61, "Dirty Tape": 17.41}


def grain(mix, time=0.3, size=1.0, shape=0.6, pitch=0.5, density=0.7, feedback=0.0, quality="Clean Tape",
          trnd=0.5, srnd=0.5, shrnd=0.5, prnd=0.5, seed="Note"):
    return {"grn_on": "On", "grn_mix": mix, "grn_time": time, "grn_size": size, "grn_shape": shape,
            "grn_pitch": pitch, "grn_density": density, "grn_feedback": feedback, "grn_quality": quality,
            "grn_time_rnd": trnd, "grn_size_rnd": srnd, "grn_shape_rnd": shrnd, "grn_pitch_rnd": prnd,
            "grn_seed": seed}


# GRAIN with SIZE fully up is Beads' delay. With SEED on MPC Clock it locks to the tempo: the
# eighth-note clock times a ratio DENSITY picks (an eighth at 0.45, a sixteenth at 0.325) times
# a whole multiple TIME picks (1 at 0, 2 at 0.07, 3 at 0.14). Measured at 120 BPM: 3/16 379 ms,
# 1/4 500 ms, 1/8 254 ms, 3/8 753 ms.
ECHO_DIV = {"1/16": (0.325, 0.0), "1/8": (0.45, 0.0), "3/16": (0.325, 0.14), "1/4": (0.45, 0.07),
            "3/8": (0.45, 0.14)}


def echo(mix, div="3/16", feedback=0.5, quality="Dirty Tape"):
    """A tempo-locked tape echo (div: 1/16, 1/8, 3/16 dotted eighth, 1/4, 3/8)."""
    d, t = ECHO_DIV[div]
    return grain(mix, time=t, size=1.0, density=d, feedback=feedback, quality=quality, seed="MPC Clock")


def pump(n, depth=0.7, clock="x1"):
    """FG n as a sidechain: a looping, clocked dip on SET Level on every beat (x1)."""
    return fg(n, "SET Level", depth, 300, 12, 0.3, True, clock)


def P(name, *parts, **kw):
    d = {}
    for p_ in parts:
        d.update(p_)
    d.update(kw)
    return (name, d)


# Chord tables in the Stock build (Chord Table): 0 Original (Oct, 5, sus4, m, m7, m9, m11, 6/9,
# M9, M7, M), 1 Colour Chords (Jon Butler), 2 Disastrous Peace (Joe McMullen: one key's
# functional chords), 3 Tonnetz Walk (each chord a neighbour of the last).
M7, M9, M11, SIX9, MAJ9, MAJ7 = 0.4, 0.5, 0.6, 0.7, 0.8, 0.9

# Deep, not busy: TURING lines lean on the scale's strong notes (Steps high: root, fifth,
# seventh), keep a small Spread, and loop (Deja Vu locked). Minor and Penta throughout.
DEEP = dict(scale="Minor", spread=0.3, steps=0.8, dejavu=LOCK)

PRESETS = [
    P("Init"),
    # ================================================================== BASS (played)
    P("Bass: Detroit Sub", turing(tmode="Coin", tbias=0.5, gate=0.45, length=16, **DEEP),
      filt(F(320), 0.2, "LP4", 0.3, 1.0, 0.3, 0, 180, -0.3), vca(0, 160),
      model=VA, coarse=-12, harmonics=0.5, timbre=0.55, morph=0.15, trig="Vel Gate", colour=0.0,
      aux_mode="Sub Osc", sub_osc="Sine -1", aux_mix=0.5, level=0.75),
    P("Bass: Rubber Fold", turing(tmode="Coin", rate=0.69, tbias=0.5, gate=0.3, length=16, **DEEP),
      filt(F(900), 0.25, "LP2", 0.25, 1.0, 0.35, 0, 150), vca(0, 100),
      model=SHAPE, coarse=-12, harmonics=0.22, timbre=0.25, morph=0.5, env_timbre=0.45, trig="Vel Trig",
      decay=0.42, colour=0.5, aux_mode="Sub Osc", sub_osc="Sine", aux_mix=0.3, level=0.85),
    P("Bass: FM Thump", turing(tmode="Divide", gate=0.4, length=8, **DEEP),
      filt(F(700), 0.15, "LP4", 0.4, 1.0, 0.4, 0, 120), vca(0, 120),
      model=FM2, coarse=-12, harmonics=0.5, timbre=0.3, morph=0.25, env_timbre=0.35, trig="Vel Gate", colour=0.0,
      decay=0.45, aux_mode="Sub Osc", sub_osc="Sine -1", aux_mix=0.4, level=0.75),
    P("Bass: Rings Pluck", turing(tmode="Coin", tbias=0.45, gate=0.35, length=16, **DEEP),
      filt(F(1200), 0.1, "LP2", 0.55, 1.0), echo(0.1, "1/8", 0.3),
      model=R_STRING, coarse=-12, harmonics=0.3, timbre=0.5, morph=0.35, trig="Vel Trig", level=0.95),
    # ================================================================== BASSLINE (TURING plays)
    P("Bassline: Acid Shadow", turing("Note", tmode="Coin", tbias=0.55, gate=0.4, length=16, octs=1,
                                      xa=("X2", "FLTR Cutoff", 0.25), **DEEP),
      filt(F(240), 0.6, "LP4", 0.4, 1.0, 0.55, 0, 220, -0.3), vca(0, 80), echo(0.15, "3/16", 0.45),
      lanes(depth=0.6, beats=64, lane1=("FLTR Cutoff", 0.4), lane2=("FLTR Resonance", 0.15)),
      model=VA, coarse=-12, harmonics=0.5, timbre=0.0, morph=1.0, trig="Vel Gate", colour=0.0,
      aux_mode="Sub Osc", sub_osc="Sqr -1", aux_mix=0.25, level=0.7),
    P("Bassline: Deep Minimal", turing("Note", tmode="Coin", tbias=0.45, gate=0.45, length=16,
                                       xa=("X3 Smooth", "FLTR Cutoff", 0.2), **DEEP),
      filt(F(380), 0.3, "LP4", 0.35, 1.0, 0.35, 0, 200), vca(0, 120), echo(0.12, "1/8", 0.3),
      model=VCF, coarse=-12, harmonics=0.35, timbre=0.3, morph=0.6, trig="Vel Gate", colour=0.0,
      aux_mode="Sub Osc", sub_osc="Sine -1", aux_mix=0.35, level=0.7),
    P("Bassline: Reese Roll", turing("Note", tmode="Coin", tbias=0.5, gate=0.55, length=8, **DEEP),
      filt(F(380), 0.3, "LP4", 0.55, 1.0, 0.25, 0, 300), vca(0, 160),
      lanes(depth=0.5, beats=16, lane1=("MOSC Harmonics", 0.3), lane2=("FLTR Cutoff", 0.25)),
      model=VA, coarse=-12, harmonics=0.66, timbre=0.5, morph=0.95, trig="Gate", colour=0.0,
      aux_mode="Sub Osc", sub_osc="Sine -1", aux_mix=0.35, level=0.55),
    P("Bassline: Modal Thud", turing("Note", tmode="Coin", tbias=0.5, gate=0.3, length=16, **DEEP),
      echo(0.12, "3/16", 0.35), filt(F(900), 0.1, "LP2"),
      model=R_MODAL, coarse=-12, harmonics=0.2, timbre=0.3, morph=0.3, trig="Vel Trig", level=0.95),
    P("Bassline: Electro Funk", turing("Note", tmode="Clusters", rate=0.5, tbias=0.5, gate=0.3, length=16,
                                       octs=2, xa=("X2", "MOSC Timbre", 0.3), **DEEP),
      filt(F(1100), 0.35, "LP4", 0.4, 1.0, 0.4, 0, 120), vca(0, 70),
      model=PD, coarse=-12, harmonics=0.3, timbre=0.3, morph=0.4, env_timbre=0.4, trig="Vel Gate", colour=0.0,
      aux_mode="Sub Osc", sub_osc="Sqr -1", aux_mix=0.2, level=0.72),
    # ================================================================== CHORDS (played)
    P("Chords: Detroit Stab", turing(tmode="Coin", tbias=0.4, gate=0.3, length=16, xb=("X2", "MOSC Harmonics", 0.2),
                                     **DEEP),
      filt(F(1000), 0.35, "LP4", 0.25, 0.5, 0.45, 0, 260, -0.3), vca(0, 220, "AD"), echo(0.3, "3/16", 0.55),
      lanes(depth=0.5, beats=32, lane1=("FLTR Cutoff", 0.3)), spring=0.35,
      model=CHORD, chord_table=0, harmonics=M9, timbre=0.5, morph=0.35, trig="Vel Gate", colour=0.0, level=0.6),
    P("Chords: Dub Techno", turing(tmode="Divide", gate=0.2, length=8, xb=("X2", "MOSC Harmonics", 0.15), **DEEP),
      filt(F(600), 0.5, "LP4", 0.25, 0.0, 0.35, 0, 130), vca(0, 130, "AD"), echo(0.45, "3/16", 0.68),
      lanes(depth=0.7, beats=64, lane1=("FLTR Cutoff", 0.45), lane2=("GRAIN Feedback", 0.15),
            lane3=("MOSC Morph", 0.25)), spring=0.45,
      model=CHORD, chord_table=0, harmonics=M7, timbre=0.4, morph=0.3, trig="Vel Gate", colour=0.0, level=0.7),
    P("Chords: Warm Organ", turing(tmode="Coin", tbias=0.45, gate=0.4, length=8, **DEEP),
      vca(5, 200), filt(F(2200), 0.15, "LP2", 0.3), lanes(rate_hz=5.5, depth=0.2, lane1=("SET Fine", 0.1)),
      echo(0.15, "1/4", 0.35), spring=0.25, poly="4", model=HARM, harmonics=0.5, timbre=0.3, morph=0.2,
      trig="Gate", colour=0.0, level=0.5),
    P("Chords: Deep Rhodes", turing(tmode="Coin", tbias=0.45, gate=0.45, length=8, **DEEP),
      vca(0, 600), lanes(rate_hz=4.0, depth=0.3, lane1=("SET Fine", 0.12)), echo(0.15, "3/16", 0.4), spring=0.3,
      poly="4", model=DXA, harmonics=0.34, timbre=0.45, morph=0.55, trig="Vel Gate", colour=0.0, decay=0.75,
      level=0.5),
    # ================================================================== PROGRESSION (TURING plays chords)
    P("Progression: Disastrous Peace", turing("Note", tmode="Divide", trange="/4", gate=0.8, spread=0.0, steps=1.0,
                                              dejavu=LOCK, length=4),
      filt(F(1500), 0.25, "LP2", 0.2), vca(150, 900), fg(1, "FLTR Cutoff", 0.35, 900, 900, 0.0, True, "/4"),
      echo(0.25, "1/4", 0.5), lanes(depth=0.75, beats=32, lane1=("MOSC Harmonics", 0.75), lane2=("MOSC Timbre", 0.25)),
      spring=0.45, model=CHORD, chord_table=2, harmonics=0.75, timbre=0.5, morph=0.55, trig="Gate", colour=0.0,
      level=0.42),
    P("Progression: Tonnetz Drift", turing("Note", tmode="Coin", tbias=0.45, gate=0.55, spread=0.0, steps=1.0,
                                           dejavu=0.46, length=8),
      filt(F(1200), 0.3, "LP4", 0.2, 0.0, 0.35, 0, 400), vca(0, 450, "AD"), echo(0.3, "3/16", 0.5),
      lanes(depth=0.7, beats=64, lane1=("MOSC Harmonics", 0.55), lane2=("FLTR Cutoff", 0.25)), spring=0.4,
      model=CHORD, chord_table=3, harmonics=0.5, timbre=0.5, morph=0.5, trig="Vel Gate", colour=0.0, level=0.65),
    P("Progression: Dub Chords", turing("Note", tmode="Coin", tbias=0.38, gate=0.3, length=16,
                                        xb=("X2", "MOSC Harmonics", 0.3), xc=("X3 Smooth", "FLTR Cutoff", 0.3), **DEEP),
      filt(F(750), 0.45, "LP4", 0.3, 0.5, 0.45, 0, 200, -0.3), vca(0, 150, "AD"), echo(0.4, "3/16", 0.65),
      lanes(depth=0.6, beats=64, lane1=("FLTR Cutoff", 0.35), lane2=("GRAIN Feedback", 0.2)), spring=0.4,
      model=CHORD, chord_table=0, harmonics=M9, timbre=0.5, morph=0.4, trig="Vel Gate", colour=0.0, level=0.55),
    P("Progression: Colour Chords", turing("Note", tmode="Coin", tbias=0.45, gate=0.45, length=16,
                                           xb=("X2", "MOSC Harmonics", 0.25), **DEEP),
      filt(F(1300), 0.25, "LP2", 0.2, 0.5, 0.3, 0, 350), vca(0, 380, "AD"), echo(0.25, "1/4", 0.5),
      spring=0.4, model=CHORD, chord_table=1, harmonics=0.06, timbre=0.5, morph=0.55, trig="Vel Gate", colour=0.0,
      level=0.6),
    P("Progression: String Ensemble", turing("Note", tmode="Divide", trange="/4", gate=0.9, scale="Minor",
                                             spread=0.35, steps=0.75, dejavu=LOCK, length=8),
      filt(F(2600), 0.15, "LP2"), vca(500, 1600),
      lanes(depth=0.5, beats=32, lane1=("MOSC Timbre", 0.3), lane2=("FLTR Cutoff", 0.25)),
      grain(0.3, time=0.35, size=0.8, density=0.68), spring=0.5,
      poly="4", model=STRINGS, harmonics=0.0, timbre=0.6, morph=0.7, trig="Gate", colour=0.0, level=0.6),
    # ================================================================== KEYS (played)
    P("Keys: Deep Rhodes Bell", turing(tmode="Coin", tbias=0.45, gate=0.4, length=8, **DEEP),
      vca(0, 700), echo(0.18, "3/16", 0.45), spring=0.3, poly="4", model=R_FM, harmonics=0.3, timbre=0.4,
      morph=0.45, trig="Vel Trig", level=0.75),
    P("Keys: Sympathetic Piano", turing(tmode="Coin", tbias=0.45, gate=0.4, length=8, **DEEP),
      echo(0.15, "3/16", 0.4), spring=0.35, poly="4", model=R_SYMP, harmonics=0.4, timbre=0.45, morph=0.55,
      trig="Vel Trig", level=0.55),
    P("Keys: Wood Mallet", turing(tmode="Drums", gate=0.3, scale="Penta", spread=0.4, steps=0.75, dejavu=LOCK,
                                  length=16),
      echo(0.2, "3/16", 0.45), spring=0.3, poly="4", model=MODAL, harmonics=0.2, timbre=0.4, morph=0.45,
      trig="Vel Trig", level=0.65),
    # ================================================================== LINE (TURING plays melodies)
    P("Line: Jupiter Lead", turing("Note", tmode="Coin", tbias=0.42, gate=0.6, length=16, octs=1,
                                   xb=("X2 Smooth", "FLTR Cutoff", 0.2), **DEEP),
      filt(F(1800), 0.3, "LP2", 0.2, 1.0, 0.3, 10, 400), vca(10, 300), echo(0.3, "3/16", 0.55),
      lanes(rate_hz=5.0, depth=0.2, lane1=("SET Fine", 0.08)), spring=0.4,
      model=VA, harmonics=0.55, timbre=0.6, morph=0.2, trig="Vel Gate", colour=0.0, level=0.5),
    P("Line: Modal Bells", turing("Note", tmode="Coin", tbias=0.45, gate=0.3, scale="Penta", spread=0.35, steps=0.75,
                                  dejavu=LOCK, length=12, octs=2),
      echo(0.3, "3/16", 0.55), spring=0.4, poly="2", model=R_MODAL, harmonics=0.4, timbre=0.5, morph=0.55,
      trig="Vel Trig", level=0.6),
    P("Line: Wavetable Steps", turing("Note", tmode="Divide", rate=0.69, gate=0.4, length=16, octs=2,
                                      xc=("X3 Smooth", "MOSC Morph", 0.35), **DEEP),
      filt(F(1300), 0.35, "LP4", 0.2, 1.0, 0.3, 0, 140), vca(0, 100),
      fg(1, "FLTR Cutoff", 0.35, 1800, 1800, 0.0, True, "/8"), echo(0.2, "3/16", 0.45), spring=0.3,
      model=WTBL, harmonics=0.2, timbre=0.45, morph=0.4, trig="Vel Gate", colour=0.0, level=0.55),
    P("Line: Inharmonic Pluck", turing("Note", tmode="Coin", rate=0.69, tbias=0.4, gate=0.3, length=16, octs=2,
                                       **DEEP),
      echo(0.3, "1/4", 0.5), spring=0.35, poly="2", model=KSTRING, harmonics=0.25, timbre=0.4, morph=0.5,
      trig="Vel Trig", level=0.7),
    # ================================================================== ARP
    P("Arp: Detroit Arp", turing("Note", tmode="Divide", rate=0.69, gate=0.45, length=8, octs=2, **DEEP),
      filt(F(1300), 0.4, "LP4", 0.2, 1.0, 0.45, 0, 140), vca(0, 80),
      fg(1, "FLTR Cutoff", 0.4, 900, 900, 0.0, True, "/8"), echo(0.25, "3/16", 0.5), spring=0.3,
      model=VA, harmonics=0.55, timbre=0.4, morph=0.85, trig="Vel Gate", colour=0.0, level=0.35),
    P("Arp: Quantized Strings", turing("Note", tmode="Divide", rate=0.69, gate=0.35, length=12, octs=2, **DEEP),
      echo(0.25, "3/16", 0.5), spring=0.35, poly="2", model=R_QUANT, harmonics=0.35, timbre=0.5, morph=0.45,
      trig="Vel Trig", level=0.5),
    P("Arp: Terrain Pulse", turing("Note", tmode="Divide", rate=0.69, gate=0.4, length=16, octs=2,
                                   xa=("X3 Smooth", "MOSC Timbre", 0.35), **DEEP),
      vca(0, 110), filt(F(2000), 0.3, "LP2", 0.2, 1.0, 0.3, 0, 120), echo(0.2, "1/8", 0.35), pump(1, 0.5),
      spring=0.25, model=TERRAIN, harmonics=0.35, timbre=0.5, morph=0.5, trig="Vel Gate", colour=0.0, level=0.45),
    # ================================================================== PAD (played)
    P("Pad: Detroit Strings", turing(tmode="Divide", trange="/4", gate=0.95, length=4, **DEEP),
      filt(F(2800), 0.2, "LP2"), vca(350, 1200),
      lanes(depth=0.5, beats=32, lane1=("MOSC Timbre", 0.3), lane2=("FLTR Cutoff", 0.25)),
      grain(0.3, time=0.35, size=0.8, density=0.68), spring=0.45,
      poly="4", model=STRINGS, harmonics=0.0, timbre=0.6, morph=0.7, trig="Gate", colour=0.0, level=0.55),
    P("Pad: Deep House Pad", turing(tmode="Divide", trange="/4", gate=0.95, length=4,
                                    xb=("X2", "MOSC Harmonics", 0.25), **DEEP),
      filt(F(1300), 0.2, "LP4", 0.1), vca(900, 1800),
      lanes(depth=0.6, beats=16, lane1=("FLTR Cutoff", 0.35), lane2=("MOSC Morph", 0.2)),
      grain(0.3, time=0.35, size=0.8, density=0.68), spring=0.5,
      model=CHORD, chord_table=0, harmonics=M9, timbre=0.5, morph=0.65, trig="Gate", colour=0.0, level=0.6),
    P("Pad: Sidechain Saws", turing(tmode="Divide", trange="/4", gate=0.95, length=4, **DEEP),
      filt(F(1500), 0.25, "LP4", 0.1, 1.0), vca(400, 1500), pump(1, 0.75),
      lanes(depth=0.4, beats=32, lane1=("FLTR Cutoff", 0.3)), spring=0.4,
      poly="4", model=VA, harmonics=0.62, timbre=0.5, morph=0.9, trig="Gate", colour=0.0, level=0.3),
    P("Pad: Formant Choir", turing(tmode="Divide", trange="/4", gate=0.95, length=4, **DEEP),
      vca(1200, 2200), filt(F(3000), 0.15, "LP2"),
      lanes(depth=0.5, beats=32, lane1=("MOSC Timbre", 0.3), lane2=("MOSC Morph", 0.25)),
      grain(0.35, time=0.35, size=0.7, density=0.7), spring=0.55,
      poly="4", model=FORMANT, harmonics=0.35, timbre=0.4, morph=0.4, trig="Gate", colour=0.0, level=0.35),
    # ================================================================== DRONE (the VCA's Drone shape)
    # They sound with no notes (C3; play a key to move them) and keep moving, in key.
    P("Drone: Walking Chords", turing("Mod", tmode="Divide", trange="/4", rate=0.5, scale="Minor", spread=0.3,
                                      steps=0.85, dejavu=LOCK, length=4, xa=("X1", "MOSC Pitch", X_PITCH_1OCT)),
      vca(shape="Drone"), filt(F(1100), 0.25, "LP4", 0.15),
      lanes(depth=0.6, beats=64, lane1=("FLTR Cutoff", 0.4), lane2=("MOSC Morph", 0.3), lane3=("MOSC Timbre", 0.2)),
      echo(0.3, "3/8", 0.55), spring=0.55,
      model=CHORD, chord_table=0, harmonics=M9, timbre=0.5, morph=0.5, trig="Gate", colour=0.0, coarse=6,
      level=0.35),
    P("Drone: Tonnetz Cathedral", turing("Off", tmode="Divide", trange="/4", length=4, **DEEP),
      vca(shape="Drone"), filt(F(1600), 0.2, "LP2"),
      lanes(depth=0.7, beats=64, lane1=("MOSC Harmonics", 0.6), lane2=("FLTR Cutoff", 0.3), lane3=("MOSC Morph", 0.3)),
      grain(0.5, time=0.35, size=0.6, shape=0.5, density=0.72, feedback=0.3, trnd=0.7, prnd=0.55), spring=0.65,
      model=CHORD, chord_table=3, harmonics=0.5, timbre=0.5, morph=0.6, trig="Gate", colour=0.0, level=0.75),
    P("Drone: Sympathetic Field", turing("Note", tmode="Coin", trange="/4", tbias=0.5, gate=0.5, scale="Minor",
                                         spread=0.35, steps=0.85, dejavu=LOCK, length=8, octs=2),
      vca(shape="Drone"), grain(0.45, time=0.35, size=0.65, density=0.72, feedback=0.3, trnd=0.6),
      lanes(depth=0.5, beats=64, lane1=("MOSC Timbre", 0.25), lane2=("MOSC Morph", 0.2)), spring=0.65,
      poly="4", model=R_SYMP, harmonics=0.4, timbre=0.45, morph=0.75, trig="Vel Trig", level=0.75),
    P("Drone: Harmonic Swell", turing("Mod", tmode="Divide", trange="/4", scale="Minor", spread=0.5, steps=0.2,
                                      dejavu=0.4, length=8, xa=("X1 Smooth", "MOSC Harmonics", 0.4),
                                      xb=("X2 Smooth", "MOSC Timbre", 0.35)),
      vca(shape="Drone"), filt(F(2400), 0.2, "LP2"), echo(0.25, "3/8", 0.5), spring=0.55,
      model=HARM, coarse=-12, harmonics=0.45, timbre=0.4, morph=0.35, trig="Gate", colour=0.0, level=0.45),
    P("Drone: Wavetable Tide", turing("Off", tmode="Divide", trange="/4", length=8, **DEEP),
      vca(shape="Drone"), fg(1, "MOSC Morph", 0.45, 4000, 4000, 0.0, True, "/8"),
      fg(2, "MOSC Timbre", 0.35, 6000, 7000, 0.0, True), filt(F(1400), 0.3, "LP4", 0.1),
      lanes(depth=0.5, beats=64, lane1=("FLTR Cutoff", 0.35)), echo(0.3, "3/8", 0.6), spring=0.55,
      model=WTBL, coarse=-12, harmonics=0.3, timbre=0.45, morph=0.5, trig="Gate", colour=0.0, level=0.5),
    P("Drone: Resonant Wind", turing("Mod", tmode="Divide", trange="/4", scale="Minor", spread=0.35, steps=0.85,
                                     dejavu=LOCK, length=8, xa=("X1", "MOSC Pitch", X_PITCH_1OCT)),
      vca(shape="Drone"), filt(F(1800), 0.4, "BP2"),
      lanes(depth=0.6, beats=32, lane1=("FLTR Cutoff", 0.4), lane2=("MOSC Morph", 0.15)),
      echo(0.3, "3/8", 0.55), spring=0.65,
      model=FNOISE, harmonics=0.5, timbre=0.5, morph=0.92, trig="Gate", colour=0.0, coarse=6, level=0.9),
    # ================================================================== DRUMS (played)
    P("Drums: Deep Kick", turing(tmode="Divide", rate=0.38, gate=0.2, spread=0.0, steps=1.0, dejavu=LOCK, length=4),
      model=BD, harmonics=0.3, timbre=0.25, morph=0.55, trig="Vel Trig", level=0.95),
    P("Drums: Clap Snare", turing(tmode="Drums", gate=0.2, spread=0.0, steps=1.0, dejavu=LOCK, length=16),
      echo(0.15, "3/16", 0.3), spring=0.3, model=SD, harmonics=0.75, timbre=0.55, morph=0.35, trig="Vel Trig",
      level=1.0),
    P("Drums: Open Hat", turing(tmode="Divide", rate=0.69, gate=0.2, spread=0.5, steps=0.0, dejavu=LOCK, length=16,
                                xa=("X2", "MOSC Timbre", 0.25)),
      model=HH, harmonics=0.55, timbre=0.65, morph=0.55, trig="Vel Trig", level=0.85),
    # ================================================================== GROOVE (TURING plays percussion)
    P("Groove: Hats & Ghosts", turing("Note", tmode="Divide", rate=0.69, gate=0.2, spread=0.6, steps=0.0, dejavu=LOCK,
                                      length=16, xa=("X2", "MOSC Morph", 0.3), xb=("X3", "MOSC Timbre", 0.25)),
      model=HH, coarse=12, harmonics=0.55, timbre=0.65, morph=0.3, trig="Vel Trig", level=1.0),
    P("Groove: Tom Rhythm", turing("Note", tmode="Drums", gate=0.2, scale="Penta", spread=0.5, steps=0.72,
                                   dejavu=LOCK, length=16),
      echo(0.18, "3/16", 0.4), spring=0.25, poly="4", model=BD, coarse=12, harmonics=0.2, timbre=0.4, morph=0.45,
      trig="Vel Trig", level=0.8),
    P("Groove: Rim Shuffle", turing("Note", tmode="Clusters", rate=0.69, tbias=0.4, gate=0.2, scale="Minor",
                                    spread=0.4, steps=0.8, dejavu=LOCK, length=16, xa=("X2", "MOSC Timbre", 0.3)),
      echo(0.2, "3/16", 0.45), spring=0.2, model=MODAL, coarse=12, harmonics=0.08, timbre=0.6, morph=0.15,
      trig="Vel Trig", level=0.85),
    P("Groove: Noise Shaker", turing("Note", tmode="Divide", rate=0.69, gate=0.15, spread=0.5, steps=0.0, dejavu=LOCK,
                                     length=16, xa=("X2", "MOSC Morph", 0.3)),
      lanes(depth=0.4, beats=4, lane1=("MOSC Timbre", 0.3)), vca(0, 60, "AD"),
      model=FNOISE, coarse=24, harmonics=0.85, timbre=0.8, morph=0.3, trig="Vel Gate", colour=0.0, level=0.6),
    # ================================================================== TEXTURE
    P("Texture: Space Echo Hit", turing(tmode="Coin", tbias=0.3, gate=0.2, length=16, **DEEP),
      echo(0.55, "3/16", 0.78), lanes(depth=0.5, beats=16, lane1=("GRAIN Time", 0.015)), spring=0.6,
      model=R_MODAL, harmonics=0.55, timbre=0.6, morph=0.35, trig="Vel Trig", level=1.0),
    P("Texture: Noise Riser", turing(tmode="Divide", trange="x4", gate=0.3, spread=0.0, steps=1.0, dejavu=LOCK,
                                     length=16),
      vca(0, 1500), fg(1, "MOSC Timbre", 0.8, 6000, 800, 0.4), fg(2, "FLTR Cutoff", 0.75, 6000, 800, 0.0),
      filt(F(400), 0.45, "BP2"), echo(0.3, "3/16", 0.55), spring=0.6,
      model=FNOISE, harmonics=0.5, timbre=0.2, morph=0.7, trig="Gate", colour=0.0, level=1.0),
    P("Texture: Particle Rain", turing("Mod", tmode="Coin", rate=0.69, spread=0.6, steps=0.0, dejavu=0.4, length=16,
                                       xa=("X1", "MOSC Timbre", 0.4), xb=("X2 Smooth", "FLTR Cutoff", 0.3)),
      vca(shape="Drone"), filt(F(2500), 0.35, "BP2"), echo(0.35, "3/16", 0.6),
      grain(0.45, time=0.3, size=0.4, density=0.75, trnd=0.7, prnd=0.6), spring=0.6,
      model=PNOISE, harmonics=0.4, timbre=0.6, morph=0.5, trig="Gate", colour=0.0, level=0.6),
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
    lines.append("/* 1.4: the knobs with a live ring, in the order of their ring_<key> displays. */")
    lines.append("enum { RING_COUNT = %d };" % len(RING_KEYS))
    lines.append("static const int RING_PARAM[RING_COUNT] = {%s};" % ", ".join("P_" + k.upper() for k in RING_KEYS))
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
