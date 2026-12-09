"""Pictures for Mates' MOSC pages: the slot (Plaits' column of eight lights in the bank's
colour), the engine's name and what its knobs do, its waveform, the knob bars, the model
picker's names and the low-pass gate.

Which engine is in which slot is only known when the plugin runs (it reads the Plaits
Palette build), so everything that depends on the engine is a film strip with one frame per
engine Mates knows (palette::EngineId, src/palette/palette_config.h), chosen by a display
value the plugin writes. Frames are drawn at skin_art's scale and returned unfinished:
A.strip() finishes them. No Mutable Instruments or Rubato Audio artwork is used; the
waveforms are Mates' own engines (data/mosc2_waves.npy: engine x 3 timbre x 3 morph x
OUT/AUX x 1536 samples of A2, from design/tools/render_waves.cpp)."""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import skin_art as A

S = A.S
HERE = os.path.dirname(os.path.abspath(__file__))

# Plaits' banks as the module lights them; a fourth for 32-slot builds; then Mates' own
# Rings bank (Model 32-39, whatever the build).
BANKS = [("GREEN", "#57D98A"), ("RED", "#FF5F5A"), ("AMBER", "#F5B83D"), ("BANK 4", "#6FB7FF"),
         ("RINGS", "#B48CFF")]
BANK_CODE = "GRABM"
RINGS_SLOT = 32
AUX_HUE = "#7FA8FF"

# Every engine Mates knows, in palette::EngineId order: name, what it is, what HARMONICS,
# TIMBRE, MORPH and TWIST do, and what AUX carries (mono). After Plaits' manual and
# Plaits Palette's field guide. "-" where the engine has no TWIST.
ENGINES = [
    ("EMPTY", "Not an engine Mates has", ["-", "-", "-", "-"], "-"),
    ("VA + VCF", "Classic waves, resonant filter", ["Resonance / character", "Filter cutoff",
                                                     "Waveform and sub", "Drive"], "High-pass output"),
    ("PHASE DIST", "Casio-style phase distortion", ["Distortion frequency", "Distortion amount",
                                                    "Asymmetry", "Modulator ratio"], "Free-running PM voice"),
    ("6-OP FM 1", "DX7 patches, bank 1", ["Patch", "Modulator level", "Envelope / time", "-"], "Same voice, other render"),
    ("6-OP FM 2", "DX7 patches, bank 2", ["Patch", "Modulator level", "Envelope / time", "-"], "Same voice, other render"),
    ("6-OP FM 3", "DX7 patches, bank 3", ["Patch", "Modulator level", "Envelope / time", "-"], "Same voice, other render"),
    ("WAVE TERRAIN", "A path across a 2-D terrain", ["Terrain", "Path radius", "Path offset", "Y offset"],
     "Sine(y + z) projection"),
    ("STRING MACHINE", "Divide-down ensemble strings", ["Chord", "Filter and chorus", "Waveform / registration",
                                                         "Ensemble amount"], "Voices 2 and 4"),
    ("CHIPTUNE", "Square-wave chords, arpeggios", ["Chord", "Arpeggio / chord", "Pulse width", "-"], "Triangle bass"),
    ("VIRTUAL ANALOG", "Two variable oscillators", ["Detune", "Square: pulse to sync", "Saw: triangle to notch",
                                                     "Square / saw balance"], "Hard-synced pair"),
    ("WAVESHAPING", "A waveshaper into a folder", ["Waveshaper waveform", "Fold amount", "Waveform asymmetry",
                                                    "Folder symmetry"], "Other folder response"),
    ("2-OP FM", "Two operators, phase feedback", ["Frequency ratio", "Modulation index", "Feedback", "-"],
     "Sub-oscillator"),
    ("GRANULAR FORMANT", "Formants from windowed grains", ["Formant ratio", "Formant frequency",
                                                            "Width and grain shape", "Carrier bleed"],
     "Filtered-noise variant"),
    ("HARMONIC OSC", "Additive, 24 sine harmonics", ["Number of bumps", "Main harmonic", "Bump shape", "-"],
     "Drawbar organ variant"),
    ("WAVETABLE", "Four banks of 8 x 8 waves", ["Bank", "Row", "Column", "-"], "Low-fi 5-bit version"),
    ("CHORDS", "Four-voice chords", ["Chord", "Inversion / transpose", "Waveform", "Voice-group balance"],
     "Root or other group"),
    ("SPEECH", "Vowels, formants, words", ["Synthesis type", "Species / formants", "Phoneme or word", "-"],
     "Vocal cords, unfiltered"),
    ("SWARM", "Eight sawtooth grains", ["Pitch randomization", "Grain density", "Grain length", "-"],
     "Sine variant"),
    ("FILTERED NOISE", "Clocked noise, resonant filter", ["Filter LP > BP > HP", "Clock frequency", "Resonance",
                                                          "-"], "Two band-pass filters"),
    ("PARTICLE NOISE", "Particles exciting resonators", ["Frequency randomization", "Density", "Filter type",
                                                          "Diffusion"], "Raw particle impulses"),
    ("INHARMONIC STRING", "Plucked and inharmonic strings", ["Inharmonicity", "Brightness", "Damping",
                                                              "Excitation duration"], "Raw exciter"),
    ("MODAL RESONATOR", "Strings, plates, tubes, bells", ["Material", "Brightness", "Damping",
                                                         "Exciter resonance"], "Raw exciter"),
    ("BASS DRUM", "Analog and FM kick", ["Attack / overdrive", "Brightness", "Decay", "-"], "Other synthesis"),
    ("SNARE DRUM", "Analog and noise snare", ["Snappy / tone", "Brightness", "Decay", "-"], "Other synthesis"),
    ("HI-HAT", "Metallic noise hats", ["Metallic / noisy", "Brightness", "Decay", "-"], "Other synthesis"),
    ("CSAW", "Braids' notched sawtooth", ["Notch depth", "Notch width", "Ramp bend", "Notch tilt"],
     "Variable-width pulse"),
    ("SUB OSC", "A shaped wave over a square sub", ["Square to saw", "Width", "Sub: -2 / off / -1 oct",
                                                     "Sub width"], "The sub alone"),
    ("SAW COMB", "An exciter through a free comb", ["Comb resonance", "Comb pitch", "Exciter: saw to pulse",
                                                     "Loop tilt"], "Tap a fifth below"),
    ("WAVE SCAN", "Braids' wavetables in one", ["Banks / map / line", "Scan", "Shape", "Snap"],
     "Neighbouring wave"),
    ("FOLD", "Braids' two wavefolders", ["Sine to triangle folder", "Fold", "Symmetry", "Drive"],
     "Complementary blend"),
    ("ACID", "Saw into a ladder and clipper", ["Resonance", "Drive", "Cutoff (Env > Morph: mod)",
                                               "Pulse / saw / square"], "Clean filter"),
    ("SUPERSAW CHORDS", "Chords on detuned saw stacks", ["Chord", "Drive", "Detune spread", "Stack size 1-3"],
     "Root voice"),
    ("WAVE PARAPHONIC", "Four wavetable chord voices", ["Chord", "Wave", "Fan", "Interval spread"],
     "First voice alone"),
    ("HELIX", "An endless Shepard chord", ["Chord", "Glide down / up", "Fold", "Octave spread"],
     "Unfolded chord"),
    ("VOWEL FOF", "Five narrow vowel formants", ["Buzz to breath", "Vowel  a e i o u", "Register",
                                                  "Formant tilt"], "Glottal source"),
    ("RING MOD", "A carrier ring-modulated twice", ["Detune 1", "Detune 2", "Depth", "Drive"],
     "First modulator"),
    ("SAW SQUARE", "Braids' coupled saw and square", ["Saw / square blend", "Shape", "Square phase",
                                                       "Square level"], "Complementary blend"),
    ("NOISE BANK", "Braids' three noise models", ["Filtered / peaks / clocked", "Colour", "Shape", "Drive"],
     "Notch / difference / 2nd"),
    # Rings, in Mates' own bank: Harmonics, Timbre, Morph and Twist are its STRUCTURE,
    # BRIGHTNESS, DAMPING and POSITION; OUT and AUX its two outputs' sum and difference.
    ("RINGS MODAL", "Rings: modal resonator", ["Structure: material", "Brightness", "Damping", "Position"],
     "Odd minus even"),
    ("RINGS SYMPATHETIC", "Rings: sympathetic strings", ["Structure: intervals", "Brightness", "Damping",
                                                         "Position"], "Odd minus even"),
    ("RINGS STRING", "Rings: modulated string", ["Structure: inharmonicity", "Brightness", "Damping", "Position"],
     "Odd minus even"),
    ("RINGS FM VOICE", "Rings: FM voice", ["Structure: FM ratio", "Brightness: index", "Damping",
                                            "Position: feedback"], "Odd minus even"),
    ("RINGS QUANTIZED", "Rings: strings in chords", ["Structure: chord", "Brightness", "Damping", "Position"],
     "Odd minus even"),
    ("RINGS STRING+VERB", "Rings: string into reverb", ["Structure: inharmonicity", "Brightness",
                                                         "Damping and reverb", "Position and width"],
     "The other side"),
]
N_ENGINES = len(ENGINES)
KNOBS = ["HARMONICS", "TIMBRE", "MORPH", "TWIST"]
INFO_Y0, INFO_DY = 44, 34   # the rows of info_frame (build_skin puts the knob bars under them)
_WAVES = None


def waves():
    global _WAVES
    if _WAVES is None:
        _WAVES = np.load(os.path.join(HERE, "data", "mosc2_waves.npy")).astype(np.float32)
        assert _WAVES.shape[0] == N_ENGINES, "mosc2_waves.npy does not match ENGINES"
    return _WAVES


def bank_of(slot):
    return min(slot // 8, 4)


def bank_hue(slot):
    return BANKS[bank_of(slot)][1]


def slot_code(slot):
    return "%s%d" % (BANK_CODE[bank_of(slot)], slot % 8 + 1)


def slot_frame(slot, w, h):
    """Plaits' column of eight lights, the slot's lit in its bank's colour, and its code."""
    img = A.canvas(w, h)
    hue = bank_hue(slot)
    pos = slot % 8
    x = 9
    for i in range(8):
        cy = 9 + i * min(17, (h - 18) / 7)
        d = ImageDraw.Draw(img)
        d.ellipse([(x - 6) * S, (cy - 6) * S, (x + 6) * S, (cy + 6) * S], fill=A.hexc("#0B0D10"),
                  outline=A.hexc("#2A3038"), width=S)
        if i == pos:
            lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay).ellipse([(x - 9) * S, (cy - 9) * S, (x + 9) * S, (cy + 9) * S], fill=A.hexc(hue, 200))
            img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(5 * S)))
            d = ImageDraw.Draw(img)
            d.ellipse([(x - 5) * S, (cy - 5) * S, (x + 5) * S, (cy + 5) * S], fill=A.hexc(hue))
        A.text(d, (x + 14, cy), str(i + 1), A.F("SemiBold", 9), A.hexc(hue) if i == pos else A.INK_FAINT, "lm")
    return img


def name_frame(e, w, h):
    """The engine's name and what it is, beside the lights."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    name, what, _, _ = ENGINES[e]
    size = 21 if len(name) <= 12 else (17 if len(name) <= 15 else 15)
    A.text(d, (0, 14), name, A.F("Bold", size), A.INK if e else A.INK_FAINT, "lm", spacing=1.5)
    words, lines, cur = what.upper().split(), [], ""
    for wd in words:
        if len(cur) + len(wd) + 1 > 24 and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines.append(cur)
    for i, ln in enumerate(lines[:2]):
        A.text(d, (0, 42 + i * 15), ln, A.F("SemiBold", 10), A.INK_DIM, "lm", spacing=1.2)
    return img


def slot_label_frame(slot, w, h, n_total=32):
    """'SLOT G1' under the name, in the bank's colour."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.text(d, (0, h / 2), "SLOT %s  ·  %s" % (slot_code(slot), BANKS[bank_of(slot)][0]), A.F("SemiBold", 10),
           A.hexc(bank_hue(slot)), "lm", spacing=1.5)
    return img


def wave_frame(e, ti, mi, w, h):
    """About two cycles of OUT (bright) with AUX (blue) behind it."""
    img = A.canvas(w, h)
    if e == 0:
        d = ImageDraw.Draw(img)
        A.text(d, (w / 2, h / 2), "THIS SLOT'S ENGINE IS NOT IN MATES  ·  IT STAYS SILENT", A.F("SemiBold", 11),
               A.INK_FAINT, "mm", spacing=1.5)
        return img
    wv = waves()[e, ti, mi]
    n = 900
    out, aux = wv[0][200:200 + n], wv[1][200:200 + n]
    peak = max(0.05, float(np.abs(out).max()), float(np.abs(aux).max()) * 0.8)
    cy = h / 2
    for seg, which in ((aux, "aux"), (out, "out")):
        pts = [((2 + (w - 4) * i / (n - 1)) * S, (cy - float(seg[i]) / peak * h * 0.42) * S) for i in range(n)]
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        if which == "aux":
            ImageDraw.Draw(lay).line(pts, fill=A.hexc(AUX_HUE, 150), width=2 * S, joint="curve")
            img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(3 * S)))
            img.alpha_composite(lay)
        else:
            ImageDraw.Draw(lay).line(pts, fill=A.hexc("#EDE6D6", 200), width=3 * S, joint="curve")
            img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6 * S)))
            lay2 = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay2).line(pts, fill=A.hexc("#FFF4E0"), width=2 * S, joint="curve")
            img.alpha_composite(lay2)
    return img


def info_frame(e, w, h, hue="#57D98A"):
    """'On this engine': what each knob does, and what AUX carries."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    name, _, rows, aux = ENGINES[e]
    A.text(d, (w - 2, 12), name, A.F("SemiBold", 10), A.INK_DIM, "rm", spacing=1.5)
    for i, (k, v) in enumerate(zip(KNOBS, rows)):
        y = INFO_Y0 + i * INFO_DY
        A.text(d, (0, y), k, A.F("SemiBold", 10), A.INK_FAINT, "lm", spacing=1.5)
        A.text(d, (100, y), v.upper(), A.F("SemiBold", 11), A.INK if v != "-" else A.INK_FAINT, "lm", spacing=1)
    A.text(d, (0, INFO_Y0 + 4 * INFO_DY), "AUX", A.F("SemiBold", 10), A.hexc(AUX_HUE), "lm", spacing=1.5)
    A.text(d, (100, INFO_Y0 + 4 * INFO_DY), aux.upper(), A.F("SemiBold", 11), A.INK, "lm", spacing=1)
    return img


def aux_frame(e, w, h):
    """The settings page: what AUX carries on this engine."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    name, _, _, aux = ENGINES[e]
    A.text(d, (0, 10), "AUX ON %s:" % name, A.F("SemiBold", 10), A.hexc(AUX_HUE), "lm", spacing=1.5)
    A.text(d, (0, 32), aux.upper(), A.F("SemiBold", 13), A.INK, "lm", spacing=1.2)
    return img


def bar_frame(v, w, h, hue):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.rrect(d, (0, 0, w, h), h / 2, fill=A.hexc("#1E2228"))
    if v > 0:
        A.rrect(d, (0, 0, max(h, w * v), h), h / 2, fill=A.hexc(hue))
    return img


def picker_name_frame(e, w, h, label=None):
    """A model picker cell's engine name (the cell's button lies over it)."""
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    name = label or ENGINES[e][0]
    size = 12 if len(name) <= 15 else 11
    A.text(d, (0, h / 2), name if e else "NOT IN MATES", A.F("SemiBold", size), A.INK if e else A.INK_FAINT, "lm",
           spacing=1.2)
    return img


def lpg_frame(di, ci, n, w, h, hue="#57D98A"):
    """The low-pass gate after a note: level (filled) and brightness (blue)."""
    img = A.canvas(w, h)
    decay, colour = di / (n - 1), ci / (n - 1)
    tau = 0.05 + decay * decay * 0.9
    lvl, bri = [], []
    for i in range(200):
        t = i / 199 * 1.4
        g = math.exp(-t / tau)
        lvl.append(((2 + (w - 4) * t / 1.4) * S, (h - 3 - (h - 10) * g) * S))
        b = g ** (0.4 + 1.6 * (1 - colour))
        bri.append(((2 + (w - 4) * t / 1.4) * S, (h - 3 - (h - 10) * b * 0.92) * S))
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).polygon(lvl + [((w - 2) * S, (h - 3) * S), (2 * S, (h - 3) * S)], fill=A.hexc(hue, 45))
    img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    d.line(lvl, fill=A.hexc(hue), width=2 * S, joint="curve")
    d.line(bri, fill=A.hexc(AUX_HUE), width=2 * S, joint="curve")
    d.line([(2 * S, (h - 3) * S), ((w - 2) * S, (h - 3) * S)], fill=A.LINE, width=S)
    return img


SOURCES = ["THE BUILD BUILT INTO MATES", "FROM THE PALETTE FOLDER", "FROM THE PALETTE FOLDER  ·  SOME SLOTS SILENT"]


def source_frame(k, w, h):
    img = A.canvas(w, h)
    d = ImageDraw.Draw(img)
    A.text(d, (0, h / 2), SOURCES[k], A.F("SemiBold", 10), A.hexc("#F5B83D") if k == 2 else A.INK_DIM, "lm",
           spacing=1.2)
    return img
