/* Mates core: Plaits (Mutable Instruments' macro oscillator) playing a Plaits Palette build,
 * played by MIDI, in Tings' frame.
 *
 * Mates is Tings with a different sound source, like Raids. The oscillator (MOSC) is
 * the MIT-licensed Plaits engine in src/plaits (Emilie Gillet; see VENDORED.md) hosting a
 * Plaits Palette build (src/palette: the build's slots, chord tables and wave lines, read
 * from its configuration file, and Mates' own versions of Palette's non-stock engines): up to
 * four voices, each with Plaits' trigger, decay envelope and low-pass gate. Everything after
 * it is Tings': four AD function generators routed by ROUTE to any knob, FLTR (Ripples v2
 * modelled from its circuit, ripples_circuit.h, with two function generators of its own), GRAIN
 * (Beads' granular processor, tings_grain.h), Beads' reverb, and TURING (Marbles' random
 * engine, tings_marbles.h) playing the notes. The output chain is MOSC -> FLTR -> GRAIN ->
 * reverb.
 *
 * The oscillator runs in Plaits' 12-sample blocks at the module's corrected 47872.34 Hz (its
 * pitch tables assume it) and is resampled to 44100, the only rate MPC OS runs. The rest
 * runs in blocks of 16 samples behind a small queue, so the output is 15 samples late
 * whatever the host block. */
#ifndef TINGS_CORE_H
#define TINGS_CORE_H

#include "param_data.h"

#include <math.h>
#include <stdlib.h>
#include "palette/palette_config.h"
#include "palette/palette_voice.h"
#include "stmlib/utils/buffer_allocator.h"
#include "beads/dsp/frame.h"
#include "beads/dsp/fx/reverb.h"
#include "beads/dsp/limiter.h"
#include "tings_marbles.h"
#include <string.h>
#include "ripples_circuit.h"
#include "tings_grain.h"

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <new>

namespace tings {

constexpr float SR = 44100.f;
constexpr int BLOCK = 16;
constexpr int SRC_N = 5;
constexpr int FG_N = 4;     /* FG5's keys carry ROUTE's Turing X slots; it no longer runs */
constexpr int NDEST = 5;   /* routing destinations: Frequency, then ROUTE's four assignable slots */
constexpr int F_N = 10;
constexpr int OSC_BLOCK = 12;   /* Plaits' block */
constexpr int OSC_RING = 512;   /* oscillator samples waiting for the resampler */
constexpr int N_MODELS = palette::ALL_SLOTS;   /* the build's 32 slots, then the Rings bank */
constexpr int OSC_RAM = 16384;  /* the RAM the module's engines share, per voice */
constexpr int BEADS_WORDS = 32768;   /* Beads' reverb memory, as on the module */

enum {
    F_TYPE, F_SHAPE, F_RATE, F_SYNC, F_ATTACK, F_DECAY, F_SUSTAIN, F_RELEASE, F_SLOPE, F_LOOP
};

enum { ST_IDLE, ST_ATTACK, ST_DECAY, ST_SUSTAIN, ST_RELEASE };

/* The Sync knob. Hard left is free-running. Across the left half the generator
 * multiplies the clock, from x16 just off the stop down to x1 at centre. The
 * right half divides it, from /2 just past centre out to /16. */
const float CLOCK_OFF = 0.015f;

/* One MOSC voice: a Plaits voice playing the build. */
struct Voice {
    palette::Voice osc;
    alignas(16) uint8_t ram[OSC_RAM];
    float out[OSC_BLOCK], aux[OSC_BLOCK];
    float note;             /* pitch in semitones (TURING's need not be whole) */
    int slot;               /* the MIDI note that holds it */
    int held;
    int age;
    int alive;              /* still sounding after its note ended */
    int quiet;              /* blocks in a row below the silence threshold */
    int blocks;             /* blocks since its note ended */
    int triggered;          /* its trigger was high last block */
    int blank;              /* hold its trigger low for one block, to strike again */
    float vel;
    float hold[4];          /* Hold (S&H): harmonics, timbre, morph, twist at the strike */
    float drift[2];         /* Drift / Step: timbre and morph offsets */
    float drift_v[2];
    /* 1.4: expression. The MIDI channel that struck it (MPE: each note its own), or -1 (TURING),
     * and its pressure, slide and bend now (smoothed: they arrive as steps). */
    int chan;
    float x_press, x_slide, x_bend;
};

struct Mod {
    float phase;
    float level;
    float rel_from;
    double ad_y;
    double cycle_ph;   /* 0..1 over one AD rise+fall when looping */
    int stage;
    int ad_stage;
    double prev_div;
    uint8_t eor, eoc;  /* set at the end of a rise / a cycle; the shell reads and clears them */
};

/* Filmstrip layout must match vst/gen_fg_scope.py.
 * AD: attack alone sets peak X; decay alone sets fall length after the peak.
 * LOOP: phase × slope × attack × decay bins. */
constexpr int SCOPE_AD_ATK = 8;
constexpr int SCOPE_AD_DECAY = 4;
constexpr int SCOPE_AD_SLOPE = 4;
constexpr int SCOPE_AD_FRAMES = SCOPE_AD_ATK * SCOPE_AD_DECAY * SCOPE_AD_SLOPE;  /* 128 */
constexpr int SCOPE_LOOP_PHASE = 16;
constexpr int SCOPE_LOOP_SLOPE = 2;
constexpr int SCOPE_LOOP_ATK = 2;
constexpr int SCOPE_LOOP_DEC = 2;
constexpr int SCOPE_LOOP_FRAMES =
    SCOPE_LOOP_PHASE * SCOPE_LOOP_SLOPE * SCOPE_LOOP_ATK * SCOPE_LOOP_DEC;  /* 128 */

struct Core {
    Voice voice[4];         /* MOSC: Plaits, up to four voices */
    beads::Reverb verb;     /* the output reverb (the "spring" parameter, shown as Reverb) */
    uint16_t *verb_buf;
    mrb::Engine *mrb;       /* MRBLES: Marbles' t and X generators */
    Grain *grain;           /* GRAIN: Beads' granular processor (its buffers on the heap) */
    float p[P_COUNT];       /* what the engine plays: the knobs, plus ROUTE's modulation */
    float base[P_COUNT];    /* the knobs as set (the host's values), in the units of PDEF */
    /* The Plaits Palette build the voices play, and one waiting to replace it (switched while
     * the oscillator is faded out: offer_config). Kept across reset(). */
    const palette::Config *cfg;
    const palette::Config *cfg_next;
    float cfg_gain;         /* the oscillator's fade, 0..1 */
    int cfg_swaps;          /* counts switches, for the plugin */
    /* Everything from here on is state: reset() clears it. */
    float sm_harmonics, sm_timbre, sm_morph, sm_twist, sm_fine;
    float sm_decay, sm_colour, sm_aux, sm_env[3];
    float osc_pitch;        /* this block's pitch modulation into the oscillator, semitones */
    int age_clock;
    uint32_t osc_w, osc_r;  /* the 47.9 kHz -> 44.1 kHz resampler */
    double osc_f;
    float osc_lp[2];
    float osc_ring[2][OSC_RING];
    float sm_depth[5];
    float sm_mdepth[4][NDEST];  /* routing matrix depths, FG x destination, smoothed */
    float bus_out[NDEST];   /* the mixed modulation that reached each destination last block */
    int route_moved[16];    /* the parameters ROUTE's slots (FG 0-3, Turing X 4-7, SIGNS lanes 8-15) moved last block (-1: none) */
    double signs_ph;        /* SIGNS: lane 1's phase, 0..1; lane l is l/8 ahead */
    double signs_hz;        /* SIGNS: the rate it runs at now (for the live displays) */
    float xslot_v[4];       /* each Turing X slot's source after its shape (stepped or smoothed) */
    /* MRBLES state */
    float mrb_root;         /* the last MIDI note played while MRBLES runs */
    int mrb_lgate[3];       /* t1-t3 last sample */
    int mrb_lnote[3];       /* the note slot each of t1-t3 holds, or -1 */
    int mrb_was_on;
    float mrb_x[3];         /* X1-X3 now, -1..1 across the Range */
    float mrb_lpitch[2][16];  /* X2 and X3 at the t2 / t3 triggers of the last 16 steps (volts) */
    uint8_t mrb_lhit[2][16];  /* 1: t2 / t3 fired in that step */
    float mrb_pitch[16];    /* the last 16 steps, a ring: pitch in volts above the root */
    uint8_t mrb_hit[16];    /* 1: triggered, 2: stepped without a trigger, 0: empty */
    int mrb_pos;            /* the newest step in the ring, -1 before the first */
    /* RIPLE state */
    mates::RipplesCircuit riple[2];   /* left and right */
    float rpl_dry[2][32];   /* the dry signal, delayed by the filter's latency for MIX */
    float vca_gain;         /* the VCA's gain at the end of the last block */
    int rpl_dpos;
    Mod rfg[2];             /* its function generators, A and B */
    float sm_rpl_drive, sm_rpl_mix;
    beads::Limiter pre_verb_limiter;  /* as in Beads: before its reverb, and on its output */
    beads::Limiter out_limiter;
    float sm_level;
    float scope[4];         /* live FG1–FG4 meter values, 0..1 */
    int scope_dirty;        /* bitmask of scopes that moved this block */
    Mod mod[SRC_N];
    uint8_t down[128];
    uint8_t sus[128];
    int sustain;
    float bend;
    float vel;
    float cur_note;
    uint32_t rng;
    float in_acc[BLOCK];
    int in_n;
    float oq_l[64], oq_r[64];
    int oq_h, oq_t, oq_n;
    double ppq, bpm;
    int have_clock;
    int applied_poly;
    int ready;
    float sm_spring;
    /* GRAIN state */
    float sm_grn[7];        /* time, size, shape, pitch (pot), density, feedback, dry/wet */
    /* 1.4: expression. MPE (set by the shell each block from the SDK's MPE settings): every note
     * on its own channel, with its own bend, pressure (channel pressure) and slide (CC 74).
     * Without MPE the pads' aftertouch (per note) and channel pressure still press, and CC 74
     * still slides, for every voice. */
    int mpe_on, mpe_master;      /* MPE playing, and its master channel (0 or 15) */
    float mpe_bend_range;        /* semitones */
    int note_chan;               /* the channel of the note being struck */
    float ch_bend[16], ch_press[16], ch_slide[16];
    float note_press[128];       /* polyphonic aftertouch, per key */
    float all_press, all_slide;  /* channel pressure and CC 74 without MPE */
    float x_cut;                 /* the expression's push on FLTR's cutoff, octaves (last block) */
    int x_last;                  /* the voice struck last, for the screen's rings */
    /* 1.5 MIDI out: TURING's notes, queued for the shell's MIDI port (on, lane, note); drained each block */
    uint8_t mout[64][3];
    int mout_n;
};

inline float clampf(float x, float lo, float hi) {
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}

inline int clampi(int x, int lo, int hi) {
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}

inline float expmap(float n, float lo, float hi) {
    return lo * powf(hi / lo, clampf(n, 0.f, 1.f));
}

/* Index 0 was And; it is now Inverse (negate then sum). Or and Sum keep their indices. */
enum { LOGIC_INV = 0, LOGIC_OR = 1, LOGIC_SUM = 2 };

/* The five logic parameters stay in generator order, FG1 then the hidden FG5. */
static_assert(P_POSITION_LOGIC == P_FREQUENCY_LOGIC + SRC_N - 1, "logic params stay contiguous");

/* Generators that share a destination and the same logic combine with that logic:
 * Sum adds, Or takes the highest (ignores negatives), Inverse adds the negated
 * values. Different logics are added together. */
inline float mix_fgs(const float *v, const int *mode, int n) {
    if (n <= 0) return 0.f;
    if (n == 1) {
        if (mode[0] == LOGIC_INV) return -v[0];
        return v[0];
    }
    float sum = 0.f;
    int nsum = 0;
    float orv = 0.f;
    int nor = 0;
    float inv = 0.f;
    int ninv = 0;
    for (int i = 0; i < n; i++) {
        if (mode[i] == LOGIC_OR) {
            if (v[i] > orv) orv = v[i];
            nor++;
        } else if (mode[i] == LOGIC_INV) {
            inv -= v[i];
            ninv++;
        } else {
            sum += v[i];
            nsum++;
        }
    }
    float out = 0.f;
    if (nsum) out += sum;
    if (nor) out += orv;
    if (ninv) out += inv;
    return out;
}

/* Hardware attenuverters are quadratic, and the frequency one is quartic, so the center is fine. */
inline float atten_law(float a, int quartic) {
    float s = a < 0.f ? -1.f : 1.f;
    float y = fabsf(a);
    y *= y;
    if (quartic) y *= y;
    return s * y;
}

inline int poly_voices(const Core *t) {
    int i = (int)lroundf(t->p[P_POLY]);
    return i <= 0 ? 1 : i == 1 ? 2 : 4;
}

inline int src_base(int s) { return P_S1_TYPE + s * F_N; }

/* The routing matrix: FG s (0..3) into destination d. 0 is Frequency (its own strip on
 * ROUTE), 1..4 are ROUTE's four slots, whose targets are route1_dest..route4_dest. */
static_assert(P_FG4_POSITION == P_FG1_FREQUENCY + 19, "routing params stay contiguous");
static_assert(P_POSITION_MIX == P_FREQUENCY_MIX + 4, "mix params stay contiguous");
static_assert(P_ROUTE4_DEST == P_ROUTE1_DEST + 3, "slot targets stay contiguous");
inline int route_param(int s, int d) { return P_FG1_FREQUENCY + s * 5 + d; }
inline int mix_param(int d) { return P_FREQUENCY_MIX + d; }
inline int range_param(int d) { return P_FREQUENCY_RANGE + d; }
inline int out_param(int d) { return P_FREQUENCY_OUT + d; }
/* The parameter ROUTE's slot k (0..3) moves, or -1 for Off. */
inline int route_target(const Core *t, int k) {
    int o = clampi((int)lroundf(t->base[P_ROUTE1_DEST + k]), 0, ROUTE_TARGET_N - 1);
    return ROUTE_TARGET[o];
}
/* ROUTE's Turing X slots A-D, in FG5's old keys: source (X1-X3, stepped or smoothed),
 * destination (ROUTE's list) and depth. Layout shared with gen_params.py (XSLOT_KEYS). */
static const int XSLOT_SRC[4] = {P_S5_TYPE, P_S5_ATTACK, P_S5_DECAY, P_S5_RELEASE};
static const int XSLOT_DEST[4] = {P_S5_SHAPE, P_S5_RATE, P_S5_SYNC, P_S5_SUSTAIN};

/* 1.2 VCA (from ModConcepts Friends 1.3.7): Yves Usson's YuSynth discrete VCA, modelled at
 * circuit level. The input reaches the Q1/Q2 differential pair through 100k / 470R (5 V in is
 * ~23 mV across the pair); Q3 turns the CV into the pair's tail current, linear above its
 * turn-on; the output op-amp takes the collectors' difference, unity at full CV. Character:
 * the pair's tanh (clean to ~10 Vpp, then an odd-harmonic squash), a trace of 2nd harmonic
 * from the Vbe residual after trim, a soft turn-on at the bottom of the CV (tails fade, not
 * snap), a little CV feedthrough, and the TL072's rails at about +/-13.5 V. */
static inline float vca_tanh(float x)
{
    if (x > 3.f) return 1.f;
    if (x < -3.f) return -1.f;
    const float x2 = x * x;
    return x * (27.f + x2) / (27.f + 9.f * x2);
}
static inline float vca_step(float x, float cv)
{
    const float kVin = 5.0f * 470.0f / 100470.0f, k2Vt = 2.0f * 0.02585f;
    const float kOff = 0.00025f, kBleed = 0.004f, kn = 0.012f;
    const float c = cv > 0.f ? cv : 0.f;
    const float it = 0.5f * (c + sqrtf(c * c + kn * kn)) - 0.5f * kn;
    const float vd = x * kVin + kOff;
    float y = it * (vca_tanh(vd / k2Vt) - vca_tanh(kOff / k2Vt)) * (k2Vt / kVin) + it * kBleed;
    const float a = fabsf(y);
    if (a > 2.3f) y = copysignf(2.3f + 0.4f * vca_tanh((a - 2.3f) * 2.5f), y);
    return y;
}

static const int XSLOT_DEPTH[4] = {P_S5_SLOPE, P_S5_LOOP, P_S5_DEPTH, P_POSITION_LOGIC};
/* The destination after ROUTE's list is Notes: the slot's output plays notes. */
inline bool xslot_notes(const Core *t, int k) {
    return (int)lroundf(t->base[XSLOT_DEST[k]]) >= ROUTE_TARGET_N;
}
inline int xslot_target(const Core *t, int k) {
    if (xslot_notes(t, k)) return -1;
    int o = clampi((int)lroundf(t->base[XSLOT_DEST[k]]), 0, ROUTE_TARGET_N - 1);
    return ROUTE_TARGET[o];
}
/* Pitch takes the finer, quartic depth law: Frequency's own routing (d 0, kept for projects
 * made before 1.6, when ROUTE had a Frequency strip) and any slot sent to Frequency. */
inline int quartic_dest(const Core *t, int d) {
    return d == 0 || route_target(t, d - 1) == P_COARSE;
}

/* Display-only parameters, written by the shell for the skin's film strips. */
inline int is_display_param(int i) {
    return (i >= P_S1_SCOPE && i <= P_S4_SCOPE) || (i >= P_MOSC_WAVE && i <= P_POSITION_OUT) ||
           (i >= P_PAL_TABLES && i <= P_PAL_SOURCE) || (i >= P_SLOT1_ENG && i <= P_SLOT32_ENG) || (i >= P_PAL_PLAYING && i <= P_PAL_DET8) ||
           (i >= P_MRB_COL1 && i <= P_MRB_DIST) || (i >= P_RPL_SWEEP && i <= P_RPB_SHAPE) ||
           (i >= P_GRN_CLOUD && i <= P_GRN_STRIP) || (i >= P_MRB_L2_1 && i <= P_MRB_X3) ||
           (i >= P_RING_HARMONICS && i < P_COUNT);
}

inline int key_index(const char *key) {
    for (int i = 0; i < P_COUNT; i++)
        if (!strcmp(PDEF[i].key, key)) return i;
    return -1;
}

/* Set one target, clamped to its range. Whole-number and option parameters are rounded. */
inline void store_param(Core *t, int i, float v) {
    const tings_pdef_t *d = &PDEF[i];
    v = clampf(v, d->min, d->max);
    if (d->law == LAW_INT || d->law == LAW_OPT) v = (float)lroundf(v);
    t->base[i] = v;
    t->p[i] = v;   /* ROUTE's modulation is added back on the next block */
}

/* on = 0 at the left stop. num/den is the clock ratio: num cycles per den beats. */
/* An FG's CLOCK (1.2): nine buttons, the value's ninths. FREE runs on Rise and Fall; the
 * rest lock a looping generator's whole cycle to the MPC's beat: /8 /4 /3 (one cycle every
 * 8, 4 or 3 beats) and x1 x2 x3 x4 x8 (that many cycles a beat). Only a looping generator
 * follows it. */
const int CLOCK_STEPS = 9;
inline void clock_of(float rate, int *on, int *num, int *den) {
    static const int kNum[CLOCK_STEPS] = {1, 1, 1, 1, 1, 2, 3, 4, 8};
    static const int kDen[CLOCK_STEPS] = {1, 8, 4, 3, 1, 1, 1, 1, 1};
    int i = clampi((int)lroundf(clampf(rate, 0.f, 1.f) * (float)(CLOCK_STEPS - 1)), 0, CLOCK_STEPS - 1);
    *on = i > 0;
    *num = kNum[i];
    *den = kDen[i];
}

/* 1.1 and earlier: a knob, Off near the left, then x16 down to x1 at noon, then /2 to /16.
 * Only for reading those projects (Mates.cpp moves them to the nearest button). */
inline void clock_of_v1(float rate, int *on, int *num, int *den) {
    static const int kMult[7] = {16, 8, 6, 4, 3, 2, 1};
    static const int kDiv[6] = {2, 3, 4, 6, 8, 16};
    rate = clampf(rate, 0.f, 1.f);
    if (rate <= CLOCK_OFF) {
        *on = 0;
        *num = 1;
        *den = 1;
        return;
    }
    *on = 1;
    if (rate <= 0.5f) {
        float u = (rate - CLOCK_OFF) / (0.5f - CLOCK_OFF);
        int i = (int)lroundf(u * 6.f);
        if (i < 0) i = 0;
        if (i > 6) i = 6;
        *num = kMult[i];
        *den = 1;
    } else {
        float u = (rate - 0.5f) / 0.5f;
        int i = (int)lroundf(u * 5.f);
        if (i < 0) i = 0;
        if (i > 5) i = 5;
        *num = 1;
        *den = kDiv[i];
    }
}

inline void format_clock(float rate, char *buf, int n) {
    int on = 0, num = 1, den = 1;
    clock_of(rate, &on, &num, &den);
    if (!on) snprintf(buf, (size_t)n, "Free");
    else if (den > 1) snprintf(buf, (size_t)n, "/%d", den);
    else snprintf(buf, (size_t)n, "x%d", num);
}

/* The attack and decay knobs are the actual time of a full rise or fall, whatever
 * the slope is doing to the curve. Four milliseconds to eight seconds puts the
 * middle of the knob at about 0.18 s, so a loop with both knobs centred is a
 * triangle near 3 Hz, and either end is still an obvious change. */
const float AD_MIN = 0.004f;
const float AD_MAX = 8.f;

inline float ad_panel(float n) { return expmap(n, AD_MIN, AD_MAX); }

inline void format_span(float s, char *buf, int n) {
    if (s < 0.01f) snprintf(buf, (size_t)n, "%.1f ms", s * 1000.f);
    else if (s < 1.f) snprintf(buf, (size_t)n, "%.0f ms", s * 1000.f);
    else if (s < 60.f) snprintf(buf, (size_t)n, "%.2f s", s);
    else snprintf(buf, (size_t)n, "%.1f min", s / 60.f);
}

/* ---- GRAIN: Beads' pot laws (beads/cv_reader.h), applied to the 0..1 knob positions. */
/* The four "amount" knobs: an attenuverter with a small dead band at noon. Right of
 * noon each grain draws a fresh random value; left of noon only some grains do. */
inline float grn_atten(float v) {
    v = clampf(v, 0.f, 1.f) - 0.5f;
    float a = fabsf(v) - 0.03f;
    return clampf((2.0f / 0.47f) * v * (a > 0.f ? a : 0.f), -1.f, 1.f);
}
/* PITCH: +/- 24 semitones with flat spots on the unison, minor and major second... as on
 * the module: 0, 1, 3, 4, 7, 12 and 24 semitones, either way. */
inline float grn_detune(float v) {
    float detune = 2.0f * clampf(v, 0.f, 1.f) - 1.0f;
    float sign = detune < 0.0f ? -1.0f : 1.0f;
    detune = detune * sign * 6.0f;
    int ii = (int)detune;
    if (ii > 6) ii = 6;
    float fr = detune - (float)ii;
    static const float iv[8] = {0.f, 1.f, 3.f, 4.f, 7.f, 12.f, 24.f, 24.f};
    fr = (fr - 0.33333333f) * 1.5f;
    if (fr < 0.f) fr = 0.f;
    float sm = fr * fr * (3.f - 2.f * fr);
    return (iv[ii] + (iv[ii + 1] - iv[ii]) * sm) * sign;
}
/* Grain length in seconds for a SIZE position (beads::GranularPlayer::ComputeGrainDuration).
 * Under a third the grains play backwards. */
inline float grn_seconds(float d) {
    const bool rev = d < 0.3333333f;
    float sh = rev ? d * 3.0f * (2.0f - d * 3.0f) : 1.0f - 1.5f * (d - 0.3333333f);
    sh = fminf(1.0f, 1.025f * sh);
    return 4.0f * exp2f(sh * -9.0f);
}

/* The parameter a displayed value also depends on: GRAIN's TIME reads in seconds, and
 * the buffer's length depends on the quality. -1 for the others. */
inline int display_partner(int i) {
    return i == P_GRN_TIME ? P_GRN_QUALITY : -1;
}

/* Text for a sync, time, slope, spring or phaser parameter. partner is unused.
 * Returns 0 for the other kinds, which read as a plain number or an option name.
 * Slope is the envelope curve, and loop does not change it: full left is logarithmic,
 * the centre is linear, full right is exponential. */
inline int format_display(int i, float v, float partner, char *buf, int n) {
    (void)partner;
    /* Live scope meters keep animating after a load; a fixed label lets the
     * host treat the float as display-quantised so project round-trips pass. */
    if (i >= P_S1_SCOPE && i <= P_S4_SCOPE) {
        snprintf(buf, (size_t)n, "-");
        return 1;
    }
    if (is_display_param(i) && i >= P_MOSC_WAVE) {
        snprintf(buf, (size_t)n, "-");
        return 1;
    }
    if (i == P_RPL_FREQ) {
        float hz = 20.f * powf(1000.f, clampf(v, 0.f, 1.f));
        if (hz >= 1000.f) snprintf(buf, (size_t)n, "%.1f kHz", hz / 1000.f);
        else snprintf(buf, (size_t)n, "%.0f Hz", hz);
        return 1;
    }
    if (i == P_RPL_DRIVE) {   /* the input gain stage: 0.3 to 3, so +0 to +20 dB into the zeners */
        snprintf(buf, (size_t)n, "+%d dB", (int)lroundf(20.f * clampf(v, 0.f, 1.f)));
        return 1;
    }
    if (i == P_RPL_FM) {      /* 1.5: LFO Shape */
        static const char *const NAMES[4] = {"Sine", "Triangle", "Saw", "Square"};
        const float x = clampf(v, 0.f, 1.f) * 3.f;
        const int k = (int)lroundf(x);
        if (fabsf(x - (float)k) < 0.04f) snprintf(buf, (size_t)n, "%s", NAMES[k]);
        else snprintf(buf, (size_t)n, "%s > %s", NAMES[(int)x], NAMES[(int)x + 1]);
        return 1;
    }
    if (i == P_PAL_SLOTS) {   /* 1.5: LFO Spread */
        snprintf(buf, (size_t)n, "%d%%", (int)lroundf(clampf(v, 0.f, 1.f) * 100.f));
        return 1;
    }
    if (i == P_SIGNS_RATE) {
        snprintf(buf, n, "%.2f Hz", 0.01 * pow(2000.0, (double)clampf(v, 0.f, 1.f)));
        return 1;
    }
    if (i == P_SIGNS_DEPTH || i == P_LANE_AMT || (i >= P_LANE1_AMT && i <= P_LANE8_AMT)) {
        snprintf(buf, n, "%d%%", (int)lroundf(v * 100.f));
        return 1;
    }
    if (i == P_RPL_KEY) {     /* 0..2 is 0..100% */
        snprintf(buf, (size_t)n, "%d%%", (int)lroundf(50.f * clampf(v, 0.f, 2.f)));
        return 1;
    }
    if (i == P_RPL_RES || i == P_RPL_MIX) {
        snprintf(buf, (size_t)n, "%d%%", (int)lroundf(clampf(v, 0.f, 1.f) * 100.f));
        return 1;
    }
    if (i == P_MRB_XBIAS) {
        snprintf(buf, (size_t)n, "%+d%%", (int)lroundf((clampf(v, 0.f, 1.f) - 0.5f) * 200.f));
        return 1;
    }
    if (i == P_MRB_TBIAS || i == P_MRB_JITTER || i == P_MRB_GATE || i == P_MRB_SPREAD ||
        i == P_MRB_STEPS || i == P_MRB_DEJAVU) {
        snprintf(buf, (size_t)n, "%d%%", (int)lroundf(clampf(v, 0.f, 1.f) * 100.f));
        return 1;
    }
    if (i == P_MRB_LENGTH) {
        int k = (int)lroundf(clampf(v, 0.f, 1.f) * (float)(mrb::kNumLoopLengths - 1));
        snprintf(buf, (size_t)n, "%d steps", mrb::kLoopLength[k]);
        return 1;
    }
    if (i == P_GRN_TIME) {
        /* How far back the grains read: a share of the buffer, whose length the quality
         * sets (partner). Hi-Fi, Lo-Fi, Clean Tape, Dirty Tape at 44.1 kHz. */
        static const float buf_s[4] = {4.35f, 5.80f, 11.61f, 17.41f};
        int q = clampi((int)lroundf(partner), 0, 3);
        format_span(clampf(v, 0.f, 1.f) * buf_s[q], buf, n);
        return 1;
    }
    if (i == P_GRN_SIZE) {
        if (v > 0.99f) { snprintf(buf, (size_t)n, "Delay"); return 1; }
        char sp[24];
        format_span(grn_seconds(v), sp, (int)sizeof sp);
        if (v < 0.3333333f) snprintf(buf, (size_t)n, "Rev %s", sp);
        else snprintf(buf, (size_t)n, "%s", sp);
        return 1;
    }
    if (i == P_GRN_SHAPE) {
        static const char *names[4] = {"Square", "Decay", "Bell", "Reverse"};
        float x = clampf(v, 0.f, 1.f);
        int k = x < 0.17f ? 0 : x < 0.5f ? 1 : x < 0.83f ? 2 : 3;
        snprintf(buf, (size_t)n, "%s", names[k]);
        return 1;
    }
    if (i == P_GRN_PITCH) {
        float st = grn_detune(v);
        if (fabsf(st) < 0.05f) snprintf(buf, (size_t)n, "0 st");
        else if (fabsf(st - roundf(st)) < 0.05f) snprintf(buf, (size_t)n, "%+d st", (int)lroundf(st));
        else snprintf(buf, (size_t)n, "%+.1f st", st);
        return 1;
    }
    if (i >= P_GRN_TIME_RND && i <= P_GRN_PITCH_RND) {
        int pct = (int)lroundf(grn_atten(v) * 100.f);
        if (pct == 0) snprintf(buf, (size_t)n, "Off");
        else snprintf(buf, (size_t)n, "%s %d%%", pct > 0 ? "Every" : "Some", abs(pct));
        return 1;
    }
    if (i == P_GRN_DENSITY) {
        float x = clampf(v, 0.f, 1.f);
        if (x < 0.48f) snprintf(buf, (size_t)n, "Even %d%%", (int)lroundf((0.48f - x) / 0.48f * 100.f));
        else if (x > 0.52f) snprintf(buf, (size_t)n, "Random %d%%", (int)lroundf((x - 0.52f) / 0.48f * 100.f));
        else snprintf(buf, (size_t)n, "Seed only");
        return 1;
    }
    if (i == P_GRN_FEEDBACK || i == P_GRN_MIX) {
        snprintf(buf, (size_t)n, "%d%%", (int)lroundf(clampf(v, 0.f, 1.f) * 100.f));
        return 1;
    }
    if (PDEF[i].law == LAW_DEPTH) {
        int pct = (int)lroundf(clampf(v, -1.f, 1.f) * 100.f);
        if (pct == 0) snprintf(buf, (size_t)n, "Off");
        else snprintf(buf, (size_t)n, "%+d%%", pct);
        return 1;
    }
    if (i == P_FINE) {   /* +/- one semitone, shown in cents */
        snprintf(buf, (size_t)n, "%+d ct", (int)lroundf(clampf(v, -1.f, 1.f) * 100.f));
        return 1;
    }
    if (i == P_ENV_PITCH || i == P_ENV_TIMBRE || i == P_ENV_MORPH) {   /* attenuverters */
        int pct = (int)lroundf(clampf(v, -1.f, 1.f) * 100.f);
        if (pct == 0) snprintf(buf, (size_t)n, "0%%");
        else snprintf(buf, (size_t)n, "%+d%%", pct);
        return 1;
    }
    if (i == P_AUX_MIX) {
        int pct = (int)lroundf(clampf(v, 0.f, 1.f) * 100.f);
        if (pct == 0) snprintf(buf, (size_t)n, "OUT");
        else if (pct == 100) snprintf(buf, (size_t)n, "AUX");
        else snprintf(buf, (size_t)n, "%d%% AUX", pct);
        return 1;
    }
    if (i == P_SPRING || i == P_HARMONICS || i == P_TIMBRE || i == P_MORPH || i == P_TWIST ||
        i == P_LEVEL || i == P_DECAY || i == P_COLOUR) {
        snprintf(buf, (size_t)n, "%d%%", (int)lroundf(clampf(v, 0.f, 1.f) * 100.f));
        return 1;
    }
    switch (PDEF[i].law) {
    case LAW_HZ:
        format_clock(v, buf, n);
        return 1;
    case LAW_TIME:
        format_span(ad_panel(v), buf, n);
        return 1;
    case LAW_SLOPE: {
        int pct = (int)lroundf(clampf(v, -1.f, 1.f) * 100.f);
        if (pct <= -100) snprintf(buf, (size_t)n, "Log");
        else if (pct >= 100) snprintf(buf, (size_t)n, "Exp");
        else if (pct == 0) snprintf(buf, (size_t)n, "Linear");
        else snprintf(buf, (size_t)n, "%+d", pct);
        return 1;
    }
    default:
        return 0;
    }
}

inline int gate_count(const Core *t) {
    int n = 0;
    for (int i = 0; i < 128; i++)
        if (t->down[i] || t->sus[i]) n++;
    return n;
}

/* A trigger during the rise is ignored, which is how Maths divides a clock.
 * During the fall, or from rest, the voltage turns around where it is. */
inline void trig_ad(Mod *m) {
    if (m->stage != ST_IDLE && m->ad_stage == 0) return;
    m->stage = ST_ATTACK;
    m->ad_stage = 0;
}

/* RIPLE's generators: rise, fall, slope, depth, loop, dest, from this index on. */
inline int rfg_base(int g) { return g ? P_RPB_ATTACK : P_RPA_ATTACK; }
enum { RF_ATTACK = 0, RF_DECAY, RF_SLOPE, RF_DEPTH, RF_LOOP, RF_DEST };
static_assert(P_RPA_DEST == P_RPA_ATTACK + RF_DEST && P_RPB_DEST == P_RPB_ATTACK + RF_DEST, "RIPLE FG layout");

inline void trig_mods(Core *t) {
    for (int s = 0; s < FG_N; s++) {
        if ((int)lroundf(t->p[src_base(s) + F_LOOP]) != 0) {
            /* RETRIG: a looping generator starts its cycle again from the bottom on each
             * note (a free-running sync loop restarts its clock too); off, it runs on. */
            if ((int)lroundf(t->base[P_S1_RETRIG + s]) == 0) continue;
            Mod *m = &t->mod[s];
            m->stage = ST_ATTACK;
            m->ad_stage = 0;
            m->ad_y = 0.0;
            m->cycle_ph = 0.0;
            m->phase = 0.f;
            continue;
        }
        trig_ad(&t->mod[s]);
    }
    for (int g = 0; g < 2; g++)
        if ((int)lroundf(t->p[rfg_base(g) + RF_LOOP]) == 0) trig_ad(&t->rfg[g]);
}

inline void release_mods(Core *t) {
    (void)t;
}

/* ---- mOSC1's voices (Raids 1.0's voice handling) */
inline int voice_on(const Core *t, const Voice *v) {
    (void)t;
    return v->held || v->alive;
}

/* The voice already on this note, else the free one that has waited longest (so notes
 * rotate across the stereo spread), else the oldest. */
inline int alloc_voice(Core *t, int slot) {
    int poly = poly_voices(t);
    int same = -1, free_i = -1, free_age = 0x7fffffff, steal = 0, steal_age = 0x7fffffff;
    for (int i = 0; i < poly; i++) {
        Voice *v = &t->voice[i];
        if (v->held && v->slot == slot) same = i;
        if (!voice_on(t, v) && v->age < free_age) {
            free_age = v->age;
            free_i = i;
        }
        if (v->age < steal_age) {
            steal_age = v->age;
            steal = i;
        }
    }
    if (same >= 0) return same;
    if (free_i >= 0) return free_i;
    return steal;
}

inline float uniform(Core *t) {
    t->rng = t->rng * 1664525u + 1013904223u;
    return (float)(t->rng >> 8) * (1.f / 16777216.f);
}

/* A random offset for Step: counterclockwise mostly near the knob, now and then far;
 * clockwise spread evenly. Either way, as far as the attenuverter is turned. */
inline float step_offset(Core *t, float a) {
    float u = uniform(t) * 2.f - 1.f;
    if (a < 0.f) u = u * u * u;
    return u * fabsf(a) * 0.6f;
}

inline void strike_voice(Core *t, float note) {
    int slot = clampi((int)lroundf(note), 0, 127);
    Voice *v = &t->voice[alloc_voice(t, slot)];
    v->note = note;
    v->slot = slot;
    v->held = 1;
    v->alive = 1;
    v->quiet = 0;
    v->blocks = 0;
    v->age = ++t->age_clock;
    v->vel = t->vel;
    v->chan = t->note_chan;
    t->x_last = (int)(v - t->voice);
    if (v->triggered) v->blank = 1;   /* the trigger must fall before it can rise again */
    v->hold[0] = t->p[P_HARMONICS];
    v->hold[1] = t->p[P_TIMBRE];
    v->hold[2] = t->p[P_MORPH];
    v->hold[3] = t->p[P_TWIST];
    if ((int)lroundf(t->p[P_ATTEN]) == 2) {
        v->drift[0] = step_offset(t, t->p[P_ENV_TIMBRE]);
        v->drift[1] = step_offset(t, t->p[P_ENV_MORPH]);
    }
    t->cur_note = note;
}

inline void release_slot(Core *t, int slot) {
    for (int i = 0; i < 4; i++)
        if (t->voice[i].held && t->voice[i].slot == slot) t->voice[i].held = 0;
}

/* TURING's mode: Off; Note (t1-t3 play MOSC, as many as Polyphony allows); Mod (Marbles
 * only feeds ROUTE's Turing X slots, and keys play as usual). */
enum { MRB_OFF = 0, MRB_NOTE = 1, MRB_MOD = 2 };
inline int mrb_mode(const Core *t) { return clampi((int)lroundf(t->p[P_MRB_ON]), 0, 2); }
/* How many of t1-t3 play notes: one per voice, up to three (Poly 1: t1; 2: t1, t2; 4: all). */
inline int mrb_lanes(const Core *t) {
    int poly = poly_voices(t);
    return poly >= 4 ? 3 : poly >= 2 ? 2 : 1;
}
/* Which of t1-t3 play notes (bits 0-2): NOTE mode's by Polyphony, and in either mode any
 * output a Turing X slot sends to Notes. */
inline int mrb_note_mask(const Core *t) {
    int mode = mrb_mode(t);
    if (mode == MRB_OFF) return 0;
    int m = mode == MRB_NOTE ? (1 << mrb_lanes(t)) - 1 : 0;
    for (int k = 0; k < 4; k++)
        if (xslot_notes(t, k)) m |= 1 << (clampi((int)lroundf(t->base[XSLOT_SRC[k]]), 0, 5) >> 1);
    return m;
}
inline bool mrb_held(const Core *t) {
    return t->mrb_lnote[0] >= 0 || t->mrb_lnote[1] >= 0 || t->mrb_lnote[2] >= 0;
}

/* A TURING trigger on t1-t3: strike at a pitch that need not be a whole semitone. */
inline void mrb_strike(Core *t, int lane, float note) {
    note = clampf(note, 0.f, 127.f);
    int slot = clampi((int)lroundf(note), 0, 127);
    t->down[slot] = 1;
    t->mrb_lnote[lane] = slot;
    if (t->mout_n < 64) { t->mout[t->mout_n][0] = 1; t->mout[t->mout_n][1] = (uint8_t)lane; t->mout[t->mout_n][2] = (uint8_t)slot; t->mout_n++; }
    t->vel = 0.8f;
    t->note_chan = -1;   /* TURING's notes have no channel: they take the shared expression */
    strike_voice(t, note);
    trig_mods(t);
}

inline void mrb_release(Core *t, int lane) {
    int slot = t->mrb_lnote[lane];
    t->mrb_lnote[lane] = -1;
    if (slot >= 0 && t->mout_n < 64) { t->mout[t->mout_n][0] = 0; t->mout[t->mout_n][1] = (uint8_t)lane; t->mout[t->mout_n][2] = (uint8_t)slot; t->mout_n++; }
    if (slot >= 0) {
        bool shared = false;   /* two outputs on one note share its voice */
        for (int l = 0; l < 3; l++) shared = shared || t->mrb_lnote[l] == slot;
        if (!shared) {
            t->down[slot] = 0;
            release_slot(t, slot);
        }
    }
    if (!gate_count(t)) release_mods(t);
}

/* TURING's Range in octaves (1-10), and the volts it spans: 0 V up to +n V, and past
 * 5 octaves reaching below 0 V, so 10 octaves is Marbles' -5..+5 V. */
inline int mrb_octaves(const Core *t) { return 1 + clampi((int)lroundf(t->p[P_MRB_RANGE]), 0, 9); }
inline float mrb_vlow(int n) { return n > 5 ? 5.f - (float)n : 0.f; }

/* X in volts to -1..1 across the Range. */
inline float mrb_norm(const Core *t, float v) {
    int n = mrb_octaves(t);
    float x = 2.f * (v - mrb_vlow(n)) / (float)n - 1.f;
    return clampf(x, -1.f, 1.f);
}

/* One block of TURING: run Marbles; in Note mode strike on t1-t3's triggers (each at its own
 * X), keep the step history of all three, and X1-X3 for ROUTE's Turing X slots. */
inline void run_mrbles(Core *t) {
    int mode = mrb_mode(t);
    int mask = mrb_note_mask(t);
    for (int l = 0; l < 3; l++)
        if (!((mask >> l) & 1) && t->mrb_lnote[l] >= 0) mrb_release(t, l);   /* outputs that stopped playing let go */
    if (mode == MRB_OFF) {
        for (int l = 0; l < 3; l++) {
            t->mrb_lgate[l] = 0;
            t->mrb_x[l] = 0.f;
        }
        t->mrb_was_on = 0;
        return;
    }
    t->mrb_was_on = 1;
    mrb::Settings s;
    s.clock_mpc = (int)lroundf(t->p[P_MRB_CLOCK]) == 0;
    s.t_model = clampi((int)lroundf(t->p[P_MRB_TMODE]), 0, 5);
    s.t_range = clampi((int)lroundf(t->p[P_MRB_TRANGE]), 0, 2);
    s.rate = t->p[P_MRB_RATE];
    s.t_bias = t->p[P_MRB_TBIAS];
    s.jitter = t->p[P_MRB_JITTER];
    s.gate = t->p[P_MRB_GATE];
    s.spread = t->p[P_MRB_SPREAD];
    s.x_bias = t->p[P_MRB_XBIAS];
    s.steps = t->p[P_MRB_STEPS];
    s.x_range = mrb_octaves(t);
    s.scale = clampi((int)lroundf(t->p[P_MRB_SCALE]), 0, 5);
    s.deja_vu = t->p[P_MRB_DEJAVU];
    s.length = t->p[P_MRB_LENGTH];
    s.dv_t = t->p[P_MRB_DV_T] > 0.5f;
    s.dv_x = t->p[P_MRB_DV_X] > 0.5f;
    double ppq0 = (t->have_clock && t->bpm > 1.0 && t->ppq >= 0) ? t->ppq : -1.0;
    double dq = t->bpm > 1.0 ? t->bpm / 60.0 / (double)SR : 0.0;
    bool gate[3][BLOCK], step[BLOCK];
    float volts[3][BLOCK];
    t->mrb->process(s, ppq0, dq, BLOCK, gate, volts, step);
    for (int i = 0; i < BLOCK; i++) {
        if (step[i]) {
            t->mrb_pos = (t->mrb_pos + 1) & 15;
            t->mrb_hit[t->mrb_pos] = 2;
            t->mrb_pitch[t->mrb_pos] = volts[0][i];
            t->mrb_lhit[0][t->mrb_pos] = t->mrb_lhit[1][t->mrb_pos] = 0;
        }
        for (int l = 0; l < 3; l++) {
            int g = gate[l][i];
            if (g && !t->mrb_lgate[l]) {
                if ((mask >> l) & 1) {
                    mrb_release(t, l);
                    mrb_strike(t, l, t->mrb_root + volts[l][i] * 12.f);
                }
                if (t->mrb_pos >= 0) {
                    if (l == 0) {
                        t->mrb_hit[t->mrb_pos] = 1;
                        t->mrb_pitch[t->mrb_pos] = volts[0][i];
                    } else {
                        t->mrb_lhit[l - 1][t->mrb_pos] = 1;
                        t->mrb_lpitch[l - 1][t->mrb_pos] = volts[l][i];
                    }
                }
            } else if (!g && t->mrb_lgate[l] && ((mask >> l) & 1)) {
                mrb_release(t, l);
            }
            t->mrb_lgate[l] = g;
        }
    }
    for (int l = 0; l < 3; l++) t->mrb_x[l] = mrb_norm(t, volts[l][BLOCK - 1]);
}

inline void note_on(Core *t, int note, int vel) {
    if (note < 0 || note > 127) return;
    if (mrb_note_mask(t)) {  /* TURING plays the notes; a key or pad sets its root */
        t->mrb_root = (float)note;
        return;
    }
    t->down[note] = 1;
    t->sus[note] = 0;
    t->vel = clampf(vel / 127.f, 0.f, 1.f);
    if (t->vel < 0.02f) t->vel = 0.02f;
    strike_voice(t, (float)note);
    trig_mods(t);
}

inline void note_off(Core *t, int note) {
    if (note < 0 || note > 127) return;
    t->down[note] = 0;
    if (t->sustain) t->sus[note] = 1;
    else release_slot(t, note);
    if (!gate_count(t)) release_mods(t);
}

inline void all_off(Core *t) {
    memset(t->down, 0, sizeof t->down);
    memset(t->sus, 0, sizeof t->sus);
    for (int i = 0; i < 4; i++) t->voice[i].held = 0;
    release_mods(t);
}

/* Jump every smoothed value to its target. */
inline void snap(Core *t) {
    t->sm_harmonics = t->p[P_HARMONICS];
    t->sm_timbre = t->p[P_TIMBRE];
    t->sm_morph = t->p[P_MORPH];
    t->sm_twist = t->p[P_TWIST];
    t->sm_fine = t->p[P_FINE];
    t->sm_decay = t->p[P_DECAY];
    t->sm_colour = t->p[P_COLOUR];
    t->sm_aux = t->p[P_AUX_MIX];
    t->sm_env[0] = t->p[P_ENV_PITCH];
    t->sm_env[1] = t->p[P_ENV_TIMBRE];
    t->sm_env[2] = t->p[P_ENV_MORPH];
    for (int i = 0; i < 5; i++) t->sm_depth[i] = t->p[P_S1_DEPTH + i * 2];
    for (int s = 0; s < 4; s++)
        for (int d = 0; d < NDEST; d++) t->sm_mdepth[s][d] = t->p[route_param(s, d)];
    t->sm_level = t->p[P_LEVEL];
    t->sm_spring = t->p[P_SPRING];
    t->sm_grn[0] = t->p[P_GRN_TIME];
    t->sm_grn[1] = t->p[P_GRN_SIZE];
    t->sm_grn[2] = t->p[P_GRN_SHAPE];
    t->sm_grn[3] = t->p[P_GRN_PITCH];
    t->sm_grn[4] = t->p[P_GRN_DENSITY];
    t->sm_grn[5] = t->p[P_GRN_FEEDBACK];
    t->sm_grn[6] = t->p[P_GRN_MIX];
    t->sm_rpl_drive = t->p[P_RPL_DRIVE];
    t->sm_rpl_mix = t->p[P_RPL_MIX];
}

/* Positive is exponential, through to hyper-exponential at full clockwise.
 * Negative is the extended logarithmic range: slower, and longer overall. */
/* 1.5 LFO shape (Friends 1.1.0): sine > triangle > saw > square (sh 0..1), each rising through zero at
 * phase 0, so the morph never cancels and the lanes line up with the picture. */
inline float lfo_wave(float ph, float sh) {
    ph -= floorf(ph);
    const float si = sinf(6.2831853f * ph);
    const float tr = ph < 0.25f ? 4.f * ph : (ph < 0.75f ? 2.f - 4.f * ph : 4.f * ph - 4.f);
    float sw = ph + 0.5f;
    sw -= floorf(sw);
    sw = 2.f * sw - 1.f;
    const float sq = ph < 0.5f ? 1.f : -1.f;
    sh = clampf(sh, 0.f, 1.f);
    if (sh < 1.f / 3.f) return si + (tr - si) * sh * 3.f;
    if (sh < 2.f / 3.f) return tr + (sw - tr) * (sh * 3.f - 1.f);
    return sw + (sq - sw) * fminf(1.f, sh * 3.f - 2.f);
}
/* Lane l's phase: lane 1's plus l eighths of a cycle times SPREAD. */
inline double lfo_lane_phase(const Core *t, int l) {
    return t->signs_ph + (double)l * 0.125 * (double)clampf(t->p[P_PAL_SLOTS], 0.f, 1.f);
}

inline float ad_shape(float slope) {
    float s = clampf(slope, -1.f, 1.f);
    if (s >= 0.f) return s * 4.5f;
    return s * 3.2f;
}

/* How many times longer than the linear panel time a full trip takes. */
inline double ad_factor(double shape) {
    if (fabs(shape) < 1e-4) return 1.0;
    return (1.0 - exp(-shape)) / shape;
}

inline double ad_go(double y, int rising, double panel, double shape, double h) {
    double T = panel < (double)AD_MIN ? (double)AD_MIN : panel;
    if (h <= 0.0) return y;
    if (fabs(shape) < 1e-4) return y + (rising ? h / T : -h / T);
    if (rising) {
        double e = exp(-shape * y) - shape * (h / T);
        if (e <= 1e-20) return 1.0;
        return -log(e) / shape;
    }
    double e = exp(-shape * y) + shape * (h / T);
    if (e <= 1e-20) return 0.0;
    return -log(e) / shape;
}

inline double ad_span(double y0, double y1, double panel, double shape) {
    double T = panel < (double)AD_MIN ? (double)AD_MIN : panel;
    if (fabs(shape) < 1e-4) return T * fabs(y1 - y0);
    return T * fabs((exp(-shape * y0) - exp(-shape * y1)) / shape);
}

inline float scope_encode_ad(float attack_n, float decay_n, float slope) {
    float an = clampf(attack_n, 0.f, 1.f);
    float dn = clampf(decay_n, 0.f, 1.f);
    /* Attack alone → peak bin (0 = instant vertical edge). */
    int atk_i = an <= 1e-4f ? 0
        : clampi((int)lroundf(an * (float)(SCOPE_AD_ATK - 1)), 1, SCOPE_AD_ATK - 1);
    int dec_i = clampi((int)lroundf(dn * (float)(SCOPE_AD_DECAY - 1)), 0, SCOPE_AD_DECAY - 1);
    int slope_i = clampi((int)lroundf((slope + 1.f) * 0.5f * (float)(SCOPE_AD_SLOPE - 1)),
                         0, SCOPE_AD_SLOPE - 1);
    int frame = atk_i * (SCOPE_AD_DECAY * SCOPE_AD_SLOPE) + dec_i * SCOPE_AD_SLOPE + slope_i;
    return (float)frame / (float)(SCOPE_AD_FRAMES - 1);
}

inline float scope_encode_loop(float phase, float attack_n, float decay_n, float slope) {
    int phase_i = (int)floorf(clampf(phase, 0.f, 0.999f) * (float)SCOPE_LOOP_PHASE);
    int slope_i = clampi((int)lroundf((slope + 1.f) * 0.5f * (float)(SCOPE_LOOP_SLOPE - 1)),
                         0, SCOPE_LOOP_SLOPE - 1);
    int atk_i = clampf(attack_n, 0.f, 1.f) < 0.28f ? 0 : 1;
    int dec_i = clampf(decay_n, 0.f, 1.f) < 0.5f ? 0 : 1;
    phase_i = clampi(phase_i, 0, SCOPE_LOOP_PHASE - 1);
    int stride = SCOPE_LOOP_SLOPE * SCOPE_LOOP_ATK * SCOPE_LOOP_DEC;
    int frame = phase_i * stride + slope_i * (SCOPE_LOOP_ATK * SCOPE_LOOP_DEC)
        + atk_i * SCOPE_LOOP_DEC + dec_i;
    return (float)frame / (float)(SCOPE_LOOP_FRAMES - 1);
}

/* Pull the playhead back out of a saved loop-scope value so a project load
 * lands on the same frame the chunk stored. */
inline float scope_decode_loop_phase(float v) {
    int frame = (int)lroundf(clampf(v, 0.f, 1.f) * (float)(SCOPE_LOOP_FRAMES - 1));
    int stride = SCOPE_LOOP_SLOPE * SCOPE_LOOP_ATK * SCOPE_LOOP_DEC;
    int phase_i = frame / stride;
    phase_i = clampi(phase_i, 0, SCOPE_LOOP_PHASE - 1);
    return ((float)phase_i + 0.5f) / (float)SCOPE_LOOP_PHASE;
}

inline int scope_param(int s) { return P_S1_SCOPE + s; }

inline int is_scope_param(int i) {
    return i >= P_S1_SCOPE && i <= P_S4_SCOPE;
}

inline void advance_mod(Core *t, int s, float dt) {
    int b = src_base(s);
    int loop = (int)lroundf(t->p[b + F_LOOP]) > 0;
    int num = 1, den = 1, synced = 0;
    clock_of(t->p[b + F_RATE], &synced, &num, &den);
    if (!loop) synced = 0;   /* CLOCK is for looping generators only (1.2) */
    Mod *m = &t->mod[s];
    double beats = (double)den / (double)num;
    int locked = synced && t->have_clock && t->bpm > 1.0 && beats > 0;
    float bpm = t->bpm > 1.0 ? (float)t->bpm : 120.f;

    if (synced) {
        double ph;
        int wrapped = 0;
        if (locked) {
            ph = fmod(t->ppq / beats, 1.0);
            if (ph < 0) ph += 1;
        } else {
            ph = m->phase + (double)(bpm / 60.f / (float)beats) * dt;
            if (ph >= 1.0) {
                ph -= floor(ph);
                wrapped = 1;
            }
            m->phase = (float)ph;
        }
        if (locked) {
            if (m->prev_div >= 0 && ph < m->prev_div) wrapped = 1;
            m->prev_div = ph;
        } else {
            m->prev_div = -1;
        }
        if (wrapped && !loop) trig_ad(m);
        if (loop) m->cycle_ph = ph;
    } else {
        m->prev_div = -1;
    }

    /* AD as a function channel. Attack and decay are the time a full rise or fall
     * actually takes. Slope only bends that curve, and loop does not change the bend:
     * full left leaves the bottom quickly, the centre is linear, full right creeps
     * and then snaps. With the slope centred and the two times equal, a loop is a
     * triangle. Looping audio swings around zero. A one-shot stays a 0–1 envelope. */
    double rise_t = ad_panel(t->p[b + F_ATTACK]);
    double fall_t = ad_panel(t->p[b + F_DECAY]);
    double shape = ad_shape(t->p[b + F_SLOPE]);
    if (synced && loop) {
        double cycle = beats * 60.0 / bpm;
        double sum = rise_t + fall_t;
        if (sum < 1e-6) sum = 1e-6;
        double fit = cycle / sum;
        rise_t *= fit;
        fall_t *= fit;
    }
    double factor = ad_factor(shape);
    double rise = rise_t / factor;
    double fall = fall_t / factor;
    double cycle_t = rise_t + fall_t;
    if (cycle_t < 1e-6) cycle_t = 1e-6;
    if (loop && m->stage == ST_IDLE) {
        m->stage = ST_ATTACK;
        m->ad_stage = 0;
    }
    int steps = (int)lroundf(dt * (float)SR);
    if (steps < 1) steps = 1;
    const double h = 1.0 / (double)SR;
    for (int step = 0; step < steps; step++) {
        if (m->stage == ST_IDLE) {
            m->ad_y = 0.0;
            m->level = 0.f;
            continue;
        }
        int rising = m->ad_stage == 0;
        double panel = rising ? rise : fall;
        double y = m->ad_y;
        double y1 = ad_go(y, rising, panel, shape, h);
        if (rising && y1 >= 1.0) {
            double rem = h - ad_span(y, 1.0, panel, shape);
            if (rem < 0.0) rem = 0.0;
            y1 = ad_go(1.0, 0, fall, shape, rem);
            m->ad_stage = 1;
            m->eor = 1;
            if (y1 <= 0.0) {
                m->eoc = 1;
                y1 = 0.0;
                if (loop) m->ad_stage = 0;
                else m->stage = ST_IDLE;
            }
        } else if (!rising && y1 <= 0.0) {
            m->eoc = 1;
            if (loop) {
                double rem = h - ad_span(y, 0.0, panel, shape);
                if (rem < 0.0) rem = 0.0;
                y1 = ad_go(0.0, 1, rise, shape, rem);
                m->ad_stage = 0;
                if (y1 >= 1.0) y1 = 1.0;
            } else {
                m->stage = ST_IDLE;
                y1 = 0.0;
            }
        }
        if (y1 < 0.0) y1 = 0.0;
        if (y1 > 1.0) y1 = 1.0;
        m->ad_y = y1;
        m->level = loop ? (float)(y1 * 2.0 - 1.0) : (float)y1;
        if (loop && !synced) {
            m->cycle_ph += h / cycle_t;
            if (m->cycle_ph >= 1.0) m->cycle_ph -= floor(m->cycle_ph);
        }
    }
}

/* RIPLE's function generators: the same AD core as FG1-FG4 (no clock sync). */
inline void advance_rfg(Core *t, int g, float dt) {
    int b = rfg_base(g);
    Mod *m = &t->rfg[g];
    int loop = (int)lroundf(t->p[b + RF_LOOP]) > 0;
    /* FG B is the VCA: with Hold it stays at the top of its rise while a key (or TURING) holds */
    const bool hold = g == 1 && !loop && (int)lroundf(t->p[P_RPL_VIEW]) == 1 && (gate_count(t) > 0 || mrb_held(t));
    /* 1.2: Drone: the VCA stays fully open, notes or none */
    if (g == 1 && !loop && (int)lroundf(t->p[P_RPL_VIEW]) == 2) {
        m->ad_y = 1.0;
        m->level = 1.f;
        m->stage = ST_ATTACK;
        m->ad_stage = 0;
        return;
    }
    double rise_t = ad_panel(t->p[b + RF_ATTACK]);
    double fall_t = ad_panel(t->p[b + RF_DECAY]);
    double shape = ad_shape(t->p[b + RF_SLOPE]);
    double factor = ad_factor(shape);
    double rise = rise_t / factor, fall = fall_t / factor;
    if (loop && m->stage == ST_IDLE) {
        m->stage = ST_ATTACK;
        m->ad_stage = 0;
    }
    int steps = (int)lroundf(dt * (float)SR);
    if (steps < 1) steps = 1;
    const double h = 1.0 / (double)SR;
    for (int step = 0; step < steps; step++) {
        if (m->stage == ST_IDLE) {
            m->ad_y = 0.0;
            break;
        }
        int rising = m->ad_stage == 0;
        double panel = rising ? rise : fall;
        double y = m->ad_y;
        double y1 = ad_go(y, rising, panel, shape, h);
        if (rising && y1 >= 1.0 && hold) {
            y1 = 1.0;
        } else if (rising && y1 >= 1.0) {
            double rem = h - ad_span(y, 1.0, panel, shape);
            if (rem < 0.0) rem = 0.0;
            y1 = ad_go(1.0, 0, fall, shape, rem);
            m->ad_stage = 1;
            if (y1 <= 0.0) {
                y1 = 0.0;
                if (loop) m->ad_stage = 0;
                else m->stage = ST_IDLE;
            }
        } else if (!rising && y1 <= 0.0) {
            if (loop) {
                double rem = h - ad_span(y, 0.0, panel, shape);
                if (rem < 0.0) rem = 0.0;
                y1 = ad_go(0.0, 1, rise, shape, rem);
                m->ad_stage = 0;
                if (y1 >= 1.0) y1 = 1.0;
            } else {
                m->stage = ST_IDLE;
                y1 = 0.0;
            }
        }
        m->ad_y = y1 < 0.0 ? 0.0 : y1 > 1.0 ? 1.0 : y1;
    }
    m->level = loop ? (float)(m->ad_y * 2.0 - 1.0) : (float)m->ad_y;
}

inline void update_scopes(Core *t) {
    for (int s = 0; s < 4; s++) {
        int b = src_base(s);
        int loop = (int)lroundf(t->p[b + F_LOOP]) > 0;
        float attack_n = t->p[b + F_ATTACK];
        float decay_n = t->p[b + F_DECAY];
        float slope = t->p[b + F_SLOPE];
        float v;
        if (loop) {
            float ph = (float)t->mod[s].cycle_ph;
            if (ph < 0.f) ph = 0.f;
            if (ph >= 1.f) ph -= floorf(ph);
            v = scope_encode_loop(ph, attack_n, decay_n, slope);
        } else {
            v = scope_encode_ad(attack_n, decay_n, slope);
        }
        if (fabsf(v - t->scope[s]) > 1e-5f) {
            t->scope[s] = v;
            t->scope_dirty |= 1 << s;
        }
        t->p[scope_param(s)] = v;
    }
}

inline float noise(Core *t) {
    t->rng = t->rng * 1664525u + 1013904223u;
    return (int32_t)t->rng * (1.f / 2147483648.f);
}

inline void push_out(Core *t, float l, float r) {
    t->oq_l[t->oq_h] = l;
    t->oq_r[t->oq_h] = r;
    t->oq_h = (t->oq_h + 1) & 63;
    if (t->oq_n < 64) t->oq_n++;
    else t->oq_t = (t->oq_t + 1) & 63;
}

inline int pop_out(Core *t, float *l, float *r) {
    if (!t->oq_n) return 0;
    *l = t->oq_l[t->oq_t];
    *r = t->oq_r[t->oq_t];
    t->oq_t = (t->oq_t + 1) & 63;
    t->oq_n--;
    return 1;
}

/* Feedback delays sink into denormals once the input stops. A hard zero keeps
 * the tail from costing cycles on the way down. */
inline float kill_denorm(float x) {
    return (x > -1.0e-20f && x < 1.0e-20f) ? 0.f : x;
}

/* One block of GRAIN. The knobs reach Beads through its own pot laws; SEED decides what
 * fires grains: held notes (TURING's included), the MPC's eighth notes (Beads' clocked
 * mode, where DENSITY divides or thins the clock), or always (the seed button latched). */
inline void run_grain(Core *t, beads::FloatFrame *frames, float dt) {
    Grain *g = t->grain;
    const int quality = clampi((int)lroundf(t->p[P_GRN_QUALITY]), 0, 3);
    g->Configure(3 - quality);  /* Hi-Fi is Beads' DIGITAL, Dirty Tape its DIRTY_TAPE */
    const int seed = clampi((int)lroundf(t->p[P_GRN_SEED]), 0, 2);
    bool gate[BLOCK];
    if (seed == Grain::SEED_NOTE) {
        bool held = gate_count(t) > 0 || mrb_held(t);
        for (int i = 0; i < BLOCK; i++) gate[i] = held;
    } else if (seed == Grain::SEED_CLOCK && t->have_clock && t->bpm > 1.0 && t->ppq >= 0) {
        double dq = t->bpm / 60.0 / (double)SR;
        double q0 = t->ppq - t->bpm / 60.0 * (double)dt;  /* ppq already moved on this block */
        for (int i = 0; i < BLOCK; i++) {
            double e = (q0 + dq * (double)i) * 2.0;  /* eighth notes */
            gate[i] = e >= 0.0 && (e - floor(e)) < 0.5;
        }
    } else {
        for (int i = 0; i < BLOCK; i++) gate[i] = false;
    }
    beads::Parameters prm;
    prm.time.base = clampf(t->sm_grn[0], 0.f, 1.f);
    prm.size.base = clampf(t->sm_grn[1], 0.f, 1.f);
    prm.shape.base = clampf(t->sm_grn[2], 0.f, 1.f);
    prm.pitch.base = grn_detune(t->sm_grn[3]);
    prm.time.attenuverter = grn_atten(t->p[P_GRN_TIME_RND]);
    prm.size.attenuverter = grn_atten(t->p[P_GRN_SIZE_RND]);
    prm.shape.attenuverter = grn_atten(t->p[P_GRN_SHAPE_RND]);
    prm.pitch.attenuverter = grn_atten(t->p[P_GRN_PITCH_RND]);
    prm.time.cv = prm.size.cv = prm.shape.cv = prm.pitch.cv = 0.f;
    prm.time.has_cv = prm.size.has_cv = prm.shape.has_cv = prm.pitch.has_cv = false;
    prm.monophonic_mode = false;
    g->Process(seed, gate, t->p[P_GRN_FREEZE] > 0.5f, clampf(t->sm_grn[4], 0.f, 1.f), prm,
               clampf(t->sm_grn[5], 0.f, 1.f), clampf(t->sm_grn[6], 0.f, 1.f), frames, BLOCK);
}

/* One block: BLOCK samples of mOSC1 -> FLTR -> GRAIN -> reverb, queued for the output. */
/* A new build to play. The oscillator fades out over about 25 ms, the voices change build,
 * and it fades back in; notes keep playing. Audio thread. */
inline void offer_config(Core *t, const palette::Config *c) {
    if (c && c != t->cfg) t->cfg_next = c;
}

/* ---- MOSC: one 12-sample block of the Plaits voices at the module's rate, spread across
 * the stereo field when there is more than one, into the resampler's ring. */
/* 1.4: where Press and Slide go (Press To / Slide To): */
enum { XD_OFF = 0, XD_TIMBRE, XD_MORPH, XD_HARMONICS, XD_TWIST, XD_COLOUR, XD_DECAY, XD_CUTOFF, XD_N };
/* A voice's push on one destination, -1..1 of the knob's travel: its pressure (0..1) times
 * Press Amount, plus its slide around the middle (-1..1) times Slide Amount. */
inline float voice_expr(const Core *t, const Voice *v, int dest) {
    float m = 0.f;
    if (clampi((int)lroundf(t->base[P_SPARE6]), 0, XD_N - 1) == dest) m += v->x_press * t->base[P_SPARE7];
    if (clampi((int)lroundf(t->base[P_SPARE8]), 0, XD_N - 1) == dest) m += (v->x_slide * 2.f - 1.f) * t->base[P_SPARE9];
    return m;
}
/* Follow the voice's channel (MPE) or the shared pressure and slide, smoothed (~8 ms). */
inline void voice_expr_follow(Core *t, Voice *v, float coef) {
    const int mpe = t->mpe_on && v->chan >= 0 && v->chan != t->mpe_master;
    float press = v->slot >= 0 ? t->note_press[v->slot & 127] : 0.f;
    if (t->all_press > press) press = t->all_press;
    if (mpe && t->ch_press[v->chan] > press) press = t->ch_press[v->chan];
    const float slide = mpe ? t->ch_slide[v->chan] : t->all_slide;
    const float bend = mpe ? t->ch_bend[v->chan] : 0.f;
    v->x_press += (press - v->x_press) * coef;
    v->x_slide += (slide - v->x_slide) * coef;
    v->x_bend += (bend - v->x_bend) * coef;
}

inline void render_osc(Core *t) {
    const float dt = (float)OSC_BLOCK / plaits::kCorrectedSampleRate;
    const float follow = 1.f - expf(-dt / 0.012f);
    t->sm_harmonics += (t->p[P_HARMONICS] - t->sm_harmonics) * follow;
    t->sm_timbre += (t->p[P_TIMBRE] - t->sm_timbre) * follow;
    t->sm_morph += (t->p[P_MORPH] - t->sm_morph) * follow;
    t->sm_twist += (t->p[P_TWIST] - t->sm_twist) * follow;
    t->sm_fine += (t->p[P_FINE] - t->sm_fine) * follow;
    t->sm_decay += (t->p[P_DECAY] - t->sm_decay) * follow;
    t->sm_colour += (t->p[P_COLOUR] - t->sm_colour) * follow;
    t->sm_aux += (t->p[P_AUX_MIX] - t->sm_aux) * follow;
    t->sm_env[0] += (t->p[P_ENV_PITCH] - t->sm_env[0]) * follow;
    t->sm_env[1] += (t->p[P_ENV_TIMBRE] - t->sm_env[1]) * follow;
    t->sm_env[2] += (t->p[P_ENV_MORPH] - t->sm_env[2]) * follow;

    /* Switching builds: fade out, change, fade in. */
    const float fade_step = (float)OSC_BLOCK / (0.025f * plaits::kCorrectedSampleRate);
    const float gain_from = t->cfg_gain;
    if (t->cfg_next) {
        t->cfg_gain -= fade_step;
        if (t->cfg_gain <= 0.f) {
            t->cfg_gain = 0.f;
            t->cfg = t->cfg_next;
            t->cfg_next = NULL;
            for (int i = 0; i < 4; i++) {
                t->voice[i].osc.set_config(t->cfg);
                if (t->voice[i].held) t->voice[i].blank = 1;   /* held notes strike the new engine */
            }
            t->cfg_swaps++;
        }
    } else if (t->cfg_gain < 1.f) {
        t->cfg_gain = fminf(1.f, t->cfg_gain + fade_step);
    }
    const float gain_to = t->cfg_gain;

    const int poly = poly_voices(t);
    const int trig = clampi((int)lroundf(t->p[P_TRIG]), 0, 3);
    const int gate_mode = trig == 1 || trig == 3;
    /* 1.2: Drone (the VCA's third shape). With a Gate trig the gate stays open after the key
     * goes up: voice 1 drones from the start (C3 until a note is played), and every voice keeps
     * sounding its last note. With a Trig mode notes still ping, over the open VCA. */
    const int drone = (int)lroundf(t->p[P_RPL_VIEW]) == 2 && (int)lroundf(t->p[P_RPB_LOOP]) == 0;
    const int vel_mode = trig >= 2;
    const int hold = (int)lroundf(t->p[P_HOLD]) != 0;
    const int atten = clampi((int)lroundf(t->p[P_ATTEN]), 0, 2);

    palette::VoiceSettings vs;
    vs.slot = clampi((int)lroundf(t->p[P_MODEL]), 0, N_MODELS - 1);
    vs.aux_mode = clampi((int)lroundf(t->p[P_AUX_MODE]), 0, 2);
    vs.sub_mode = clampi((int)lroundf(t->p[P_SUB_OSC]), 0, 5);
    vs.table = clampi((int)lroundf(t->p[P_CHORD_TABLE]), 0, palette::MAX_TABLES - 1);
    vs.voices = poly_voices(t);

    plaits::Patch patch;
    memset(&patch, 0, sizeof patch);
    patch.decay = clampf(t->sm_decay, 0.f, 1.f);
    patch.lpg_colour = clampf(t->sm_colour, 0.f, 1.f);
    patch.frequency_modulation_amount = clampf(t->sm_env[0], -1.f, 1.f);
    /* Drift and Step take the TIMBRE and MORPH attenuverters away from the envelope. */
    patch.timbre_modulation_amount = atten ? 0.f : clampf(t->sm_env[1], -1.f, 1.f);
    patch.morph_modulation_amount = atten ? 0.f : clampf(t->sm_env[2], -1.f, 1.f);

    /* Pan: one voice in the middle; two or four spread across, at equal power. */
    static const float PAN2[2] = {-0.5f, 0.5f}, PAN4[4] = {-0.6f, -0.2f, 0.2f, 0.6f};
    float gl[4], gr[4];
    for (int vi = 0; vi < poly; vi++) {
        float pan = poly == 1 ? 0.f : poly == 2 ? PAN2[vi] : PAN4[vi];
        float th = (pan + 1.f) * 0.78539816f;
        gl[vi] = poly == 1 ? 1.f : cosf(th) * 1.41421356f;
        gr[vi] = poly == 1 ? 1.f : sinf(th) * 1.41421356f;
    }
    const float coarse = (float)lroundf(t->p[P_COARSE]);
    const float xcoef = 1.f - expf(-dt / 0.008f);
    const float base_decay = patch.decay, base_colour = patch.lpg_colour;
    float x_cut = 0.f;
    int active[4];
    for (int vi = 0; vi < poly; vi++) {
        Voice *v = &t->voice[vi];
        if (drone && gate_mode && vi == 0 && !v->held && !v->alive) {
            if (v->note < 1.f) v->note = 48.f;
            if (v->vel <= 0.f) v->vel = 0.8f;
            v->alive = 1;
            v->blocks = 0;
        }
        voice_expr_follow(t, v, xcoef);
        active[vi] = voice_on(t, v);
        if (!active[vi]) continue;
        const float *src = hold ? v->hold : NULL;
        patch.harmonics = clampf((src ? src[0] : t->sm_harmonics) + voice_expr(t, v, XD_HARMONICS), 0.f, 1.f);
        patch.timbre = clampf((src ? src[1] : t->sm_timbre) + voice_expr(t, v, XD_TIMBRE), 0.f, 1.f);
        patch.morph = clampf((src ? src[2] : t->sm_morph) + voice_expr(t, v, XD_MORPH), 0.f, 1.f);
        vs.twist = clampf((src ? src[3] : t->sm_twist) + voice_expr(t, v, XD_TWIST), 0.f, 1.f);
        patch.decay = clampf(base_decay + voice_expr(t, v, XD_DECAY), 0.f, 1.f);
        patch.lpg_colour = clampf(base_colour + voice_expr(t, v, XD_COLOUR), 0.f, 1.f);
        {
            const float c = voice_expr(t, v, XD_CUTOFF);
            if (fabsf(c) > fabsf(x_cut)) x_cut = c;
        }
        if (atten == 1) {
            /* Drift: a slow random walk, faster and wider the further each knob is turned. */
            for (int k = 0; k < 2; k++) {
                const float a = t->sm_env[1 + k];
                const float speed = 0.002f + 0.03f * fabsf(a);
                v->drift_v[k] += (noise(t) * speed - v->drift_v[k]) * 0.05f;
                v->drift[k] = clampf(v->drift[k] + v->drift_v[k], -1.f, 1.f);
                v->drift[k] *= 0.9995f;
            }
        }
        if (atten) {
            const float ra = atten == 1 ? 0.6f * fabsf(t->sm_env[1]) : 1.f;
            const float rb = atten == 1 ? 0.6f * fabsf(t->sm_env[2]) : 1.f;
            const float dt0 = atten == 1 && t->sm_env[1] < 0.f ? v->drift[0] * v->drift[0] * v->drift[0] : v->drift[0];
            const float dm0 = atten == 1 && t->sm_env[2] < 0.f ? v->drift[1] * v->drift[1] * v->drift[1] : v->drift[1];
            patch.timbre = clampf(patch.timbre + dt0 * ra, 0.f, 1.f);
            patch.morph = clampf(patch.morph + dm0 * rb, 0.f, 1.f);
        }
        patch.note = coarse + t->sm_fine + t->bend + t->osc_pitch + v->x_bend;
        plaits::Modulations m;
        memset(&m, 0, sizeof m);
        m.note = v->note;
        m.trigger_patched = true;
        if (gate_mode) {
            m.level_patched = true;
            m.level = v->held || drone ? (vel_mode ? 0.15f + 0.85f * v->vel : 1.f) : 0.f;
        }
        float trig_in = 0.f;
        if (v->blank) {
            v->blank = 0;
        } else if (v->held) {
            trig_in = 1.f;
        }
        v->triggered = trig_in > 0.5f;
        m.trigger = trig_in;
        vs.velocity_gain = vel_mode && !gate_mode ? 0.25f + 0.75f * v->vel : 1.f;
        v->osc.Render(patch, m, vs, v->out, v->aux, OSC_BLOCK);
        if (!v->held && !(drone && gate_mode)) {
            int quiet = 1;
            for (int i = 0; i < OSC_BLOCK; i++)
                if (fabsf(v->out[i]) > 5e-4f || fabsf(v->aux[i]) > 5e-4f) quiet = 0;
            v->quiet = quiet ? v->quiet + 1 : 0;
            v->blocks++;
            if (v->quiet >= 8 || v->blocks > 48000 / OSC_BLOCK * 10) v->alive = 0;
        }
    }
    t->x_cut = 5.f * x_cut;   /* full Amount: five octaves */
    const float aux_mix = clampf(t->sm_aux, 0.f, 1.f);
    for (int i = 0; i < OSC_BLOCK; i++) {
        float mix[2] = {0.f, 0.f};
        for (int vi = 0; vi < poly; vi++) {
            if (!active[vi]) continue;
            Voice *v = &t->voice[vi];
            if (v->osc.stereo()) {
                /* a stereo pair: OUT left, AUX right, the voice's place as a balance */
                const float bl = poly == 1 ? 1.f : 0.5f * (gl[vi] + 1.f);
                const float br = poly == 1 ? 1.f : 0.5f * (gr[vi] + 1.f);
                mix[0] += v->out[i] * bl;
                mix[1] += v->aux[i] * br;
            } else {
                const float x = v->out[i] + (v->aux[i] - v->out[i]) * aux_mix;
                mix[0] += x * gl[vi];
                mix[1] += x * gr[vi];
            }
        }
        const float fade = gain_from + (gain_to - gain_from) * (float)(i + 1) / (float)OSC_BLOCK;
        for (int c = 0; c < 2; c++) {
            float smp = clampf(mix[c] * fade, -2.f, 2.f);
            /* a gentle lowpass ahead of the resampler */
            t->osc_lp[c] = kill_denorm(t->osc_lp[c] + (smp - t->osc_lp[c]) * 0.85f);
            t->osc_ring[c][t->osc_w & (OSC_RING - 1)] = t->osc_lp[c];
        }
        t->osc_w++;
    }
}

/* One 44.1 kHz stereo sample from the 47.9 kHz oscillator (linear interpolation). */
inline void pull_osc(Core *t, float *l, float *r) {
    while ((int32_t)(t->osc_w - t->osc_r) < 8) render_osc(t);
    const float f = (float)t->osc_f;
    float y[2];
    for (int c = 0; c < 2; c++) {
        float a = t->osc_ring[c][t->osc_r & (OSC_RING - 1)];
        float b = t->osc_ring[c][(t->osc_r + 1) & (OSC_RING - 1)];
        y[c] = clampf(a + (b - a) * f, -2.f, 2.f);
    }
    t->osc_f += (double)plaits::kCorrectedSampleRate / (double)SR;
    int adv = (int)t->osc_f;
    if (adv > 0) {
        t->osc_f -= (double)adv;
        t->osc_r += (uint32_t)adv;
    }
    *l = kill_denorm(y[0]);
    *r = kill_denorm(y[1]);
}

inline void run_block(Core *t) {
    const float dt = (float)BLOCK / SR;
    const float follow = 1.f - expf(-dt / 0.012f);
    /* (The oscillator's own knobs are smoothed at its rate, in render_osc.) */
    for (int i = 0; i < 5; i++)
        t->sm_depth[i] += (t->p[P_S1_DEPTH + i * 2] - t->sm_depth[i]) * follow;
    for (int s = 0; s < 4; s++)
        for (int d = 0; d < NDEST; d++)
            t->sm_mdepth[s][d] += (t->p[route_param(s, d)] - t->sm_mdepth[s][d]) * follow;
    t->sm_level += (t->p[P_LEVEL] - t->sm_level) * follow;
    t->sm_spring += (t->p[P_SPRING] - t->sm_spring) * follow;
    t->sm_rpl_drive += (t->p[P_RPL_DRIVE] - t->sm_rpl_drive) * follow;
    t->sm_rpl_mix += (t->p[P_RPL_MIX] - t->sm_rpl_mix) * follow;
    {
        static const int gk[7] = {P_GRN_TIME, P_GRN_SIZE, P_GRN_SHAPE, P_GRN_PITCH, P_GRN_DENSITY,
                                  P_GRN_FEEDBACK, P_GRN_MIX};
        for (int k = 0; k < 7; k++) t->sm_grn[k] += (t->p[gk[k]] - t->sm_grn[k]) * follow;
    }

    if (t->have_clock && t->bpm > 1.0 && t->ppq >= 0)
        t->ppq += t->bpm / 60.0 * (double)dt;

    float mod[SRC_N] = {0};
    for (int s = 0; s < FG_N; s++) {
        advance_mod(t, s, dt);
        mod[s] = t->mod[s].level;
    }
    update_scopes(t);
    /* FG1–FG4 -> depth -> the destination's mix (Inverse / Or / Sum) -> the parameter.
     * Every generator reaches every destination through its own depth; a depth at
     * zero takes that generator out of the mix. (FG5 is kept only for old projects.) */
    float bus[NDEST];
    for (int d = 0; d < NDEST; d++) {
        float raw[4];
        int mode[4];
        int n = 0;
        int lg = clampi((int)lroundf(t->p[mix_param(d)]), 0, 2);
        for (int s = 0; s < 4; s++) {
            float a = t->sm_mdepth[s][d];
            if (fabsf(a) < 1e-4f) continue;
            raw[n] = mod[s] * atten_law(a, quartic_dest(t, d));
            mode[n] = lg;
            n++;
        }
        bus[d] = mix_fgs(raw, mode, n);
        t->bus_out[d] = bus[d];
    }
    /* ROUTE's slots. A slot sent to MOSC Pitch goes into the oscillator's pitch, with the
     * finer quartic depth curve (+/- 4 octaves at full depth). Any other target is moved
     * where it is stored: its knob position plus the modulation (a full-scale depth sweeps
     * the whole knob), so everything that reads it, its picture included, follows. Two slots
     * on one target add up. A target a slot leaves goes back to its knob. */
    float pitch_mod = bus[0];                  /* semitones / 48 */
    for (int k = 0; k < 16; k++)
        if (t->route_moved[k] >= 0) t->p[t->route_moved[k]] = t->base[t->route_moved[k]];
    /* ROUTE's second page: the Turing X slots, X1-X3 (last block's) through each slot's
     * shape and depth, onto the same destinations, added to whatever the FG slots put there. */
    float xm[4];
    {
        const float coef = 1.f - expf(-(float)BLOCK / (SR * 0.06f));
        for (int k = 0; k < 4; k++) {
            int src = clampi((int)lroundf(t->base[XSLOT_SRC[k]]), 0, 5);
            float x = t->mrb_x[src >> 1];
            if (src & 1) t->xslot_v[k] += (x - t->xslot_v[k]) * coef;
            else t->xslot_v[k] = x;
            xm[k] = t->xslot_v[k];
        }
    }
    /* SIGNS: eight sines 45 degrees apart at one rate (0.01 to 20 Hz, or locked to the MPC's
     * tempo, rounded to a power-of-two number of beats), one depth, each lane to any of
     * ROUTE's destinations with its own amount. */
    {
        double hz = 0.01 * pow(2000.0, (double)clampf(t->p[P_SIGNS_RATE], 0.f, 1.f));
        const int sync = (int)lroundf(t->base[P_SIGNS_SYNC]);
        if (sync == 1) {
            double bpm = t->bpm > 1.0 ? t->bpm : 120.0;
            double beats = clampf((float)(bpm / 60.0 / hz), 0.25f, 64.f);
            beats = exp2(round(log2(beats)));
            hz = bpm / 60.0 / beats;
            if (t->have_clock && t->bpm > 1.0 && t->ppq >= 0) t->signs_ph = fmod(t->ppq / beats, 1.0);
            else t->signs_ph += (double)dt * bpm / 60.0 / beats;
        } else
            t->signs_ph += (double)dt * hz;
        t->signs_ph -= floor(t->signs_ph);
        t->signs_hz = hz;
    }
    const float signs_depth = clampf(t->p[P_SIGNS_DEPTH], 0.f, 1.f);
    for (int k = 0; k < 16; k++) {
        int i;
        if (k < 4) i = route_target(t, k);
        else if (k < 8) i = xslot_target(t, k - 4);
        else i = ROUTE_TARGET[clampi((int)lroundf(t->base[P_LANE1_DEST + k - 8]), 0, ROUTE_TARGET_N - 1)];
        t->route_moved[k] = -1;
        if (i < 0) continue;
        float m;
        if (k < 4) m = bus[1 + k];
        else if (k >= 8) {
            float a = t->base[P_LANE1_AMT + k - 8] * signs_depth;
            if (fabsf(a) < 1e-4f) continue;
            m = lfo_wave((float)fmod(lfo_lane_phase(t, k - 8), 1.0), t->p[P_RPL_FM]) * atten_law(a, i == P_COARSE);
        } else {
            float a = t->base[XSLOT_DEPTH[k - 4]];
            if (fabsf(a) < 1e-4f) continue;
            m = xm[k - 4] * atten_law(a, i == P_COARSE);
        }
        if (i == P_COARSE) pitch_mod += m;
        else {
            const tings_pdef_t *pd = &PDEF[i];
            float v = clampf(t->p[i] + m * (pd->max - pd->min), pd->min, pd->max);
            if (pd->law == LAW_INT || pd->law == LAW_OPT) v = (float)lroundf(v);
            t->p[i] = v;
            t->route_moved[k] = i;
        }
    }

    int poly = poly_voices(t);
    if (!t->ready || poly != t->applied_poly) {
        for (int i = poly; i < 4; i++) {
            t->voice[i].held = 0;
            t->voice[i].alive = 0;
        }
        t->applied_poly = poly;
    }
    t->ready = 1;
    t->osc_pitch = clampf(pitch_mod * 48.f, -48.f, 48.f);

    run_mrbles(t);

    float out[BLOCK], aux[BLOCK];
    for (int i = 0; i < BLOCK; i++) pull_osc(t, &out[i], &aux[i]);
    float g = t->sm_level;
    beads::FloatFrame frames[BLOCK];

    /* RIPLE: its generators move the cutoff (in octaves), the resonance, the drive, the FM
     * amount or the mix; FM is generator B into the cutoff; key tracking follows the note. */
    /* rpl_on: 0 Bypass, 1 HQ, 2 Eco (HQ second so projects saved with "On" open in HQ) */
    const int rpl_state = clampi((int)lroundf(t->p[P_RPL_ON]), 0, 2);
    const int rpl_on = rpl_state > 0;
    const int rpl_mode = clampi((int)lroundf(t->p[P_RPL_MODE]), 0, 4);
    float rpl_mix = 0.f;
    /* FG A moves the filter; FG B is the VCA after it (both run whether or not the filter is on) */
    advance_rfg(t, 0, dt);
    advance_rfg(t, 1, dt);
    if (rpl_on) {
        t->riple[0].set_quality(rpl_state == 1);
        t->riple[1].set_quality(rpl_state == 1);
        float oct = 9.9658f * clampf(t->p[P_RPL_FREQ], 0.f, 1.f) + t->x_cut;
        float res = t->p[P_RPL_RES];
        float drv = t->sm_rpl_drive;
        float mix = t->sm_rpl_mix;
        {
            float a = atten_law(t->p[P_RPA_DEPTH], 0) * t->rfg[0].level;
            int dest = clampi((int)lroundf(t->p[P_RPA_DEST]), 0, 4);   /* 3 was FM: now the cutoff */
            if (dest == 0 || dest == 3) oct += 5.f * a;
            else if (dest == 1) res += a;
            else if (dest == 2) drv += a;
            else mix += a;
        }
        /* key track: 0..2 is 0..100% (the cutoff follows the notes up to one octave per octave) */
        oct += 0.5f * clampf(t->p[P_RPL_KEY], 0.f, 2.f) * (t->cur_note - 60.f) / 12.f;
        float hz = 20.f * exp2f(oct);
        res = clampf(res, 0.f, 1.f);
        drv = clampf(drv, 0.f, 1.f);
        t->riple[0].set(hz, res, drv, BLOCK);
        t->riple[1].set(hz, res, drv, BLOCK);
        rpl_mix = clampf(mix, 0.f, 1.f);
    }
    /* the VCA: depth 0 leaves it open; positive opens it with FG B; negative ducks with it */
    float vca;
    {
        float d = clampf(t->p[P_RPB_DEPTH], -1.f, 1.f);
        int loop = (int)lroundf(t->p[P_RPB_LOOP]) > 0;
        float e = loop ? 0.5f * (t->rfg[1].level + 1.f) : t->rfg[1].level;
        vca = d >= 0.f ? 1.f - d + d * e : 1.f + d * e;
    }
    const float vca0 = t->vca_gain, dvca = (vca - vca0) / (float)BLOCK;
    t->vca_gain = vca;
    for (int i = 0; i < BLOCK; i++) {
        float l = out[i] * g;
        float r = aux[i] * g;
        const float vg = vca0 + dvca * (float)(i + 1);
        if (rpl_on) {
            /* the filter is LATENCY samples late (oversampling); MIX blends it with the dry
             * signal delayed to match, so the blend does not comb */
            const int lat = t->riple[0].latency();
            const int w = t->rpl_dpos, rd = (w - lat) & 31;
            t->rpl_dry[0][w] = l;
            t->rpl_dry[1][w] = r;
            t->rpl_dpos = (w + 1) & 31;
            const float dl = t->rpl_dry[0][rd], dr = t->rpl_dry[1][rd];
            l = dl + (t->riple[0].process(l, rpl_mode) - dl) * rpl_mix;
            r = dr + (t->riple[1].process(r, rpl_mode) - dr) * rpl_mix;
        }
        frames[i].l = vca_step(l, vg);
        frames[i].r = vca_step(r, vg);
    }

    /* GRAIN: Beads' granular processor, fed by everything before it, into the reverb. */
    if (t->p[P_GRN_ON] > 0.5f) run_grain(t, frames, dt);

    /* Beads' reverb on one knob, mapped as Beads maps its REVERB knob in its clean
     * (digital) quality: the amount goes in squared, the decay grows with its cube,
     * and the damping filter stays put. Hard left is dry. Last in the chain. */
    {
        float rv = clampf(t->sm_spring, 0.f, 1.f);
        t->verb.set_mix(rv * rv * 0.9f);
        t->verb.set_time(0.3f + 0.6f * rv * rv * rv);
        t->verb.set_lp(0.6f);
        t->pre_verb_limiter.Process(frames, BLOCK);
        t->verb.Process(frames, BLOCK);
        t->out_limiter.Process(frames, BLOCK);
    }

    for (int i = 0; i < BLOCK; i++) push_out(t, kill_denorm(frames[i].l), kill_denorm(frames[i].r));
}

/* Any number of frames. Raids has no audio input; in_l / in_r are ignored and may be NULL.
 * in and out may be the same buffers. */
inline void process(Core *t, const float *in_l, const float *in_r, float *out_l, float *out_r, int frames) {
    if (!in_l) in_l = in_r;
    if (!in_r) in_r = in_l;
    for (int i = 0; i < frames; i++) {
        float s = 0.f;
        if (in_l) s = 0.5f * (in_l[i] + in_r[i]);
        t->in_acc[t->in_n++] = s;
        if (t->in_n == BLOCK) {
            run_block(t);
            t->in_n = 0;
        }
        float l = 0.f, r = 0.f;
        pop_out(t, &l, &r);
        out_l[i] = l;
        out_r[i] = r;
    }
}

/* ---- Display values for the skin. Film-strip layouts must match design/skin_layout.py. */
constexpr int MW_T = 3, MW_M = 3;                  /* mosc_wave: timbre x morph, per engine (9) */
constexpr int ML_N = 6;                            /* mosc_lpg: decay x colour curve     (36) */
constexpr int SH_RF = 5, SH_FILL = 3, SH_SL = 3;  /* RIPLE's shapes: rise share x length x slope (45) */
constexpr int RPL_SL = 7;                          /* FLTR's FG A and VCA: 7 slope steps (105) */
constexpr int FG_SL = 9;                           /* FG page: 9 slope steps, LOG..linear..EXP (135) */
constexpr int PH_N = 33;                           /* fgN_phase: 0 = none, 1..32  */
constexpr int RG_N = 9;                            /* range: lo x hi              (81) */
constexpr int OUT_N = 34;                          /* out: 0 = none, 1..33        */

inline float frame_value(int frame, int frames) {
    return frames > 1 ? (float)clampi(frame, 0, frames - 1) / (float)(frames - 1) : 0.f;
}
inline int qbin(float v, int bins) {  /* v in 0..1 to 0..bins-1 */
    return clampi((int)lroundf(clampf(v, 0.f, 1.f) * (float)(bins - 1)), 0, bins - 1);
}

/* mOSC1's waveform: one strip per model (the skin shows the model's), one frame per
 * timbre x color setting. */
inline float display_mosc_wave(const Core *t) {
    return frame_value(qbin(t->p[P_TIMBRE], MW_T) * MW_M + qbin(t->p[P_MORPH], MW_M), MW_T * MW_M);
}
/* The engine in the current slot, as Mates numbers them (palette::EngineId). */
inline int slot_engine(const Core *t, int slot) {
    if (slot < 0 || (slot >= t->cfg->n_slots && slot < palette::RINGS_SLOT)) return palette::E_NONE;
    return palette::slot_engine(*t->cfg, slot);
}
inline float display_mosc_engine(const Core *t) {
    /* the engine the voices play: past a short build's last slot, that last slot */
    return frame_value(palette::slot_engine(*t->cfg, clampi((int)lroundf(t->p[P_MODEL]), 0, N_MODELS - 1)),
                       palette::E_COUNT);
}
inline float display_slot_engine(const Core *t, int slot) {
    return frame_value(slot_engine(t, slot), palette::E_COUNT);
}
inline float display_mosc_lpg(const Core *t) {
    return frame_value(qbin(t->p[P_DECAY], ML_N) * ML_N + qbin(t->p[P_COLOUR], ML_N), ML_N * ML_N);
}
inline int rise_bin(const Core *t, int atk, int dec) {
    double r = ad_panel(t->p[atk]), f = ad_panel(t->p[dec]);
    return qbin((float)(r / (r + f)), SH_RF);
}
inline int fg_rise_bin(const Core *t, int s) {
    int b = src_base(s);
    return rise_bin(t, b + F_ATTACK, b + F_DECAY);
}
/* How much of the display one rise and fall takes: a log scale from 8 ms (a thin spike at
 * the left) to 16 s (the whole width), so a trigger looks like a trigger. */
inline int fill_bin(const Core *t, int atk, int dec) {
    double total = ad_panel(t->p[atk]) + ad_panel(t->p[dec]);
    double f = log(total / (2.0 * AD_MIN)) / log(AD_MAX / AD_MIN);
    return qbin((float)f, SH_FILL);
}
inline int fg_fill_bin(const Core *t, int s) {
    int b = src_base(s);
    return fill_bin(t, b + F_ATTACK, b + F_DECAY);
}
/* An envelope's picture from its rise, fall and slope parameters (FG page and RIPLE). */
inline float display_shape(const Core *t, int atk, int dec, int slope) {
    int sl = qbin((t->p[slope] + 1.f) * 0.5f, RPL_SL);
    return frame_value((rise_bin(t, atk, dec) * SH_FILL + fill_bin(t, atk, dec)) * RPL_SL + sl,
                       SH_RF * SH_FILL * RPL_SL);
}
inline float fg_fill(int bin) { return 0.06f + 0.94f * (float)bin / (float)(SH_FILL - 1); }
inline float display_fg_shape(const Core *t, int s) {
    int sl = qbin((t->p[src_base(s) + F_SLOPE] + 1.f) * 0.5f, FG_SL);
    return frame_value((fg_rise_bin(t, s) * SH_FILL + fg_fill_bin(t, s)) * FG_SL + sl, SH_RF * SH_FILL * FG_SL);
}
/* Where the generator is along the drawn cycle, from its level and stage. */
inline float display_fg_phase(const Core *t, int s) {
    const Mod *m = &t->mod[s];
    if (m->stage == ST_IDLE) return 0.f;
    double k = ad_shape(t->p[src_base(s) + F_SLOPE]);
    double y = m->ad_y < 0.0 ? 0.0 : m->ad_y > 1.0 ? 1.0 : m->ad_y;
    double tau;
    if (fabs(k) < 1e-4) tau = m->ad_stage == 0 ? y : 1.0 - y;
    else if (m->ad_stage == 0) tau = (1.0 - exp(-k * y)) / (1.0 - exp(-k));
    else tau = (exp(-k * y) - exp(-k)) / (1.0 - exp(-k));
    double rf = (double)fg_rise_bin(t, s) / (double)(SH_RF - 1);
    double ph = (m->ad_stage == 0 ? tau * rf : rf + tau * (1.0 - rf)) * fg_fill(fg_fill_bin(t, s));
    return frame_value(1 + (int)lround(clampf((float)ph, 0.f, 1.f) * (PH_N - 2)), PH_N);
}

/* LFO on screen (as Friends 1.1.0). The scope draws the lanes as they are, one cycle wide:
 * signs_wave picks SHAPE x SPREAD (LF_SH x LF_SP pictures); signs_scope is the "now" line
 * across them (frame 0: none, past a few Hz the screen can't follow it; 1..LF_POS where lane 1
 * is in its cycle). Each lane's value now, for its destination card: frame 0 while the lane
 * goes nowhere, 1..SG_LANE_N-1 its -1..+1 swing. */
constexpr int LF_SH = 9, LF_SP = 5, LF_POS = 32, SG_LANE_N = 33;
inline float display_signs_wave(const Core *t) {
    const int si = qbin(t->p[P_RPL_FM], LF_SH), pi = qbin(t->p[P_PAL_SLOTS], LF_SP);
    return frame_value(si * LF_SP + pi, LF_SH * LF_SP);
}
inline float display_signs_scope(const Core *t) {
    if (t->signs_hz > 3.0) return 0.f;
    return frame_value(1 + clampi((int)(t->signs_ph * LF_POS), 0, LF_POS - 1), LF_POS + 1);
}
inline float display_sg_lane(const Core *t, int l) {
    const int dest = ROUTE_TARGET[clampi((int)lroundf(t->base[P_LANE1_DEST + l]), 0, ROUTE_TARGET_N - 1)];
    const float a = t->base[P_LANE1_AMT + l] * clampf(t->p[P_SIGNS_DEPTH], 0.f, 1.f);
    if (dest < 0 || fabsf(a) < 1e-4f) return 0.f;
    const float m = lfo_wave((float)fmod(lfo_lane_phase(t, l), 1.0), t->p[P_RPL_FM]) * clampf(a, -1.f, 1.f);
    return frame_value(1 + (int)lroundf((m + 1.f) * 0.5f * (float)(SG_LANE_N - 2)), SG_LANE_N);
}

/* The span the mixed signal can cover at a destination, from the depths and the mix. */
inline float display_range(const Core *t, int d) {
    float lo[4], hi[4];
    int n = 0;
    for (int s = 0; s < 4; s++) {
        float a = atten_law(t->p[route_param(s, d)], quartic_dest(t, d));
        if (fabsf(a) < 1e-4f) continue;
        int loop = (int)lroundf(t->p[src_base(s) + F_LOOP]) > 0;
        lo[n] = loop ? -fabsf(a) : (a < 0.f ? a : 0.f);
        hi[n] = loop ? fabsf(a) : (a > 0.f ? a : 0.f);
        n++;
    }
    float L = 0.f, H = 0.f;
    int lg = clampi((int)lroundf(t->p[mix_param(d)]), 0, 2);
    if (n == 1 && lg != LOGIC_INV) { L = lo[0]; H = hi[0]; }
    else if (lg == LOGIC_OR) { for (int i = 0; i < n; i++) if (hi[i] > H) H = hi[i]; }
    else {
        for (int i = 0; i < n; i++) { L += lo[i]; H += hi[i]; }
        if (lg == LOGIC_INV) { float x = L; L = -H; H = -x; }
    }
    int li = qbin(-clampf(L, -1.f, 0.f), RG_N), hi_i = qbin(clampf(H, 0.f, 1.f), RG_N);
    return frame_value(li * RG_N + hi_i, RG_N * RG_N);
}
/* RIPLE: the response curve (cutoff x resonance; one strip per mode) and the span the
 * generators sweep the cutoff over, on the display's 20 Hz - 20 kHz axis. */
constexpr int SW_N = 12;                           /* rpl_sweep: 0 none, 1 + lo x hi (145) */
inline float display_rpl_sweep(const Core *t) {
    float lo = 0.f, hi = 0.f;
    for (int g = 0; g < 1; g++) {   /* FG A only: FG B is the VCA */
        int b = rfg_base(g);
        int loop = (int)lroundf(t->p[b + RF_LOOP]) > 0;
        float a = 0.f;
        if ((int)lroundf(t->p[b + RF_DEST]) == 0) a += 5.f * atten_law(t->p[b + RF_DEPTH], 0);
        if (fabsf(a) < 1e-3f) continue;
        lo += loop ? -fabsf(a) : (a < 0.f ? a : 0.f);
        hi += loop ? fabsf(a) : (a > 0.f ? a : 0.f);
    }
    if (hi - lo < 0.05f) return 0.f;
    const float span = 9.9658f;
    float base = span * clampf(t->p[P_RPL_FREQ], 0.f, 1.f);
    int li = qbin((base + lo) / span, SW_N), hi_i = qbin((base + hi) / span, SW_N);
    return frame_value(1 + li * SW_N + hi_i, 1 + SW_N * SW_N);
}

/* GRAIN's cloud: one strip per grain length (short, medium, long) x pitch scatter (none,
 * some, lots), picked by grn_strip; in it, one frame per TIME (12 steps back through the
 * buffer) x TIME scatter (4), frame 0 empty while GRAIN is bypassed. Layouts shared with
 * design/build_skin.py (GR_*). */
constexpr int GR_T = 5, GR_TR = 2, GR_SZ = 3, GR_PR = 2;
inline float display_grn_cloud(const Core *t) {
    if (t->p[P_GRN_ON] < 0.5f) return 0.f;
    int ti = qbin(t->p[P_GRN_TIME], GR_T);
    int tr = qbin(fabsf(grn_atten(t->p[P_GRN_TIME_RND])), GR_TR);
    return frame_value(1 + ti * GR_TR + tr, 1 + GR_T * GR_TR);
}
inline float display_grn_strip(const Core *t) {
    float sec = grn_seconds(t->p[P_GRN_SIZE]);
    int si = sec < 0.08f ? 0 : sec < 0.6f ? 1 : 2;
    int pr = qbin(fabsf(grn_atten(t->p[P_GRN_PITCH_RND])), GR_PR);
    return frame_value(si * GR_PR + pr, GR_SZ * GR_PR);
}

inline float display_out(const Core *t, int d) {
    float v = clampf(t->bus_out[d], -1.f, 1.f);
    return frame_value(1 + (int)lroundf((v + 1.f) * 0.5f * (float)(OUT_N - 2)), OUT_N);
}

/* Silence the resonator, drop every held note and restart the modulators. The targets
 * stay as they are and the smoothed values start from them. */
inline void reset(Core *t) {
    char *state = (char *)&t->sm_harmonics;
    memset(state, 0, sizeof(Core) - (size_t)(state - (char *)t));
    for (int i = 0; i < P_COUNT; i++) t->p[i] = t->base[i];  /* no modulation left over */
    for (int k = 0; k < 16; k++) t->route_moved[k] = -1;
    t->signs_ph = 0.0;
    for (int i = 0; i < 4; i++) {
        Voice *v = &t->voice[i];
        /* (not memset: the voice's engines have virtual functions) */
        memset(v->ram, 0, sizeof v->ram);
        stmlib::BufferAllocator allocator(v->ram, sizeof v->ram);
        v->osc.Init(&allocator);
        v->osc.set_config(t->cfg);
        memset(v->out, 0, sizeof v->out);
        memset(v->aux, 0, sizeof v->aux);
        v->note = 60.f;
        v->slot = -1;
        v->held = v->age = v->alive = v->quiet = v->blocks = v->triggered = v->blank = 0;
        v->vel = 0.8f;
        for (int k = 0; k < 4; k++) v->hold[k] = 0.5f;
        v->drift[0] = v->drift[1] = v->drift_v[0] = v->drift_v[1] = 0.f;
    }
    for (int i = 0; i < 4; i++) {
        t->voice[i].chan = -1;
        t->voice[i].x_press = 0.f;
        t->voice[i].x_slide = 0.5f;
        t->voice[i].x_bend = 0.f;
    }
    for (int c = 0; c < 16; c++) t->ch_slide[c] = 0.5f;
    t->all_slide = 0.5f;
    t->mpe_bend_range = 48.f;
    t->applied_poly = -1;
    t->verb.Init(t->verb_buf, SR);
    t->verb.Clear();
    t->mrb->init(SR);
    t->grain->Init(SR);
    t->riple[0].init(SR);
    t->riple[1].init(SR);
    for (int c = 0; c < 2; c++)
        for (int i = 0; i < 32; i++) t->rpl_dry[c][i] = 0.f;
    t->rpl_dpos = 0;
    t->vca_gain = 1.f;
    t->pre_verb_limiter.Init(1.0f / (SR * 4.0f), 0.9f);  /* Beads' own settings */
    t->out_limiter.Init(1.0f / (SR * 6.0f), 0.9f);
    t->mrb_root = 48.f;
    for (int l = 0; l < 3; l++) t->mrb_lnote[l] = -1;
    t->mrb_pos = -1;
    t->rng = 0xA5A5u;
    t->cur_note = 60.f;
    t->vel = 0.8f;
    t->ppq = -1;
    for (int s = 0; s < SRC_N; s++) {
        t->mod[s].prev_div = -1;
        t->mod[s].cycle_ph = 0;
    }
    t->scope_dirty = 0;
    snap(t);
    update_scopes(t);
}

/* A new instance at the default sound, or NULL when memory is short. */
inline Core *create() {
    Core *t = new (std::nothrow) Core();
    if (!t) return NULL;
    t->cfg = &palette::builtin();
    t->cfg_next = NULL;
    t->cfg_gain = 1.f;
    t->cfg_swaps = 0;
    t->verb_buf = (uint16_t *)calloc(BEADS_WORDS, sizeof(uint16_t));
    t->mrb = new (std::nothrow) mrb::Engine();
    t->grain = new (std::nothrow) Grain();
    if (!t->verb_buf || !t->mrb || !t->grain || !t->grain->Allocate()) {
        free(t->verb_buf);
        delete t->mrb;
        if (t->grain) t->grain->Free();
        delete t->grain;
        delete t;
        return NULL;
    }
    for (int i = 0; i < P_COUNT; i++) t->p[i] = t->base[i] = PDEF[i].def;
    reset(t);
    return t;
}

inline void destroy(Core *t) {
    if (!t) return;
    free(t->verb_buf);
    delete t->mrb;
    t->grain->Free();
    delete t->grain;
    delete t;
}

/* One MIDI message: notes, pitch bend (two semitones), sustain, all notes / sound off, and
 * (1.4) expression: polyphonic aftertouch and channel pressure (Press), CC 74 (Slide), and with
 * MPE on each note channel's own bend, pressure and slide. */
inline int mpe_note_channel(const Core *t, int ch) { return t->mpe_on && ch != t->mpe_master; }
inline void midi(Core *t, const uint8_t *msg, int len) {
    if (!t || !msg || len < 1) return;
    int st = msg[0] & 0xf0;
    int ch = msg[0] & 0x0f;
    if ((st == 0x90 || st == 0x80) && len >= 3) {
        int note = msg[1] & 127;
        int vel = msg[2] & 127;
        t->note_chan = ch;
        if (st == 0x90 && vel) {
            t->note_press[note] = 0.f;
            note_on(t, note, vel);
        } else
            note_off(t, note);
    } else if (st == 0xe0 && len >= 3) {
        int v = (msg[1] & 127) | ((msg[2] & 127) << 7);
        if (mpe_note_channel(t, ch)) t->ch_bend[ch] = (v - 8192) * (t->mpe_bend_range / 8192.f);
        else t->bend = (v - 8192) * (2.f / 8192.f);
    } else if (st == 0xa0 && len >= 3) {
        t->note_press[msg[1] & 127] = (msg[2] & 127) / 127.f;
    } else if (st == 0xd0 && len >= 2) {
        float v = (msg[1] & 127) / 127.f;
        if (mpe_note_channel(t, ch)) t->ch_press[ch] = v;
        else t->all_press = v;
    } else if (st == 0xb0 && len >= 3) {
        int cc = msg[1] & 127;
        int v = msg[2] & 127;
        if (cc == 74) {
            if (mpe_note_channel(t, ch)) t->ch_slide[ch] = v / 127.f;
            else t->all_slide = v / 127.f;
        } else if (cc == 64) {
            int was = t->sustain;
            t->sustain = v >= 64;
            if (was && !t->sustain) {
                for (int k = 0; k < 128; k++)
                    if (t->sus[k] && !t->down[k]) release_slot(t, k);
                memset(t->sus, 0, sizeof t->sus);
                if (!gate_count(t)) release_mods(t);
            }
        } else if (cc == 120 || cc == 123) {
            all_off(t);
        }
    }
}

/* Song position in quarter notes and tempo, for the synced modulators. Call it at the
 * start of a host block. ppq < 0 or bpm <= 0 means the host gave no clock; synced
 * modulators then run free at the last tempo (120 if there never was one). */
inline void set_clock(Core *t, double ppq, double bpm) {
    if (ppq < 0 || bpm <= 0) {
        t->have_clock = 0;
        t->ppq = -1;
        return;
    }
    t->ppq = ppq;
    t->bpm = bpm;
    t->have_clock = 1;
}

}  // namespace tings

#endif
