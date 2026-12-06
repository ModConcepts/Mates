/* Mates: a Plaits Palette build, as data.
 *
 * Plaits Palette (Rubato Audio) turns a recipe into firmware for the module. Mates cannot run
 * that firmware (it is code for the module's chip), so it reads the recipe instead: the
 * configuration Palette saves (*.plaits-palette.json). It says which engine sits in each of
 * the 24 or 32 slots, the chord tables, the waves Chords and Wave Paraphonic read, and which
 * engines the build gave stereo. Mates has its own copy of every engine it knows (the stock
 * Plaits engines, and its own versions of Palette's Braids-derived, Rubato and community
 * engines, written from Palette's field guide); a slot whose engine it does not know stays
 * silent.
 *
 * The build Mates was made with (design/data/builtin.plaits-palette.json, embedded by gen_params.py) is
 * builtin(). Others are found on the MPC's drives and loaded by palette_library.h; each
 * Mates instance plays its own. */
#ifndef MATES_PALETTE_CONFIG_H
#define MATES_PALETTE_CONFIG_H

#include <stdint.h>

namespace palette {

/* Every engine Mates can play. The order is Mates' own and is what the skin's pictures and
 * the display values refer to: append, never reorder. */
enum EngineId {
    E_NONE = 0,
    /* stock Plaits (1.2), in the module's order */
    E_VA_VCF, E_PHASE_DISTORTION, E_SIX_OP_1, E_SIX_OP_2, E_SIX_OP_3, E_WAVE_TERRAIN,
    E_STRING_MACHINE, E_CHIPTUNE,
    E_VA, E_WAVESHAPING, E_FM, E_GRAIN, E_ADDITIVE, E_WAVETABLE, E_CHORDS, E_SPEECH,
    E_SWARM, E_NOISE, E_PARTICLE, E_STRING, E_MODAL, E_BASS_DRUM, E_SNARE, E_HIHAT,
    /* Palette's Braids-derived, Rubato and community engines, as Mates plays them */
    E_CSAW, E_SUB_OSC, E_SAW_COMB, E_WAVE_SCAN, E_FOLD, E_ACID, E_SUPERSAW, E_WAVE_PARA,
    E_HELIX, E_VOWEL_FOF, E_RING_MOD, E_SAW_SQUARE, E_NOISE_BANK,
    /* Mates' own: Rings' six models (palette_rings.h), in the Rings bank */
    E_RINGS_MODAL, E_RINGS_SYMPATHETIC, E_RINGS_STRING, E_RINGS_FM, E_RINGS_QUANTIZED, E_RINGS_REVERB,
    E_COUNT
};

struct EngineInfo {
    const char *id;      /* Palette's engine id */
    const char *alias;   /* another id it may go by, or NULL */
    const char *name;    /* the name Mates shows */
};
extern const EngineInfo ENGINE_INFO[E_COUNT];

int engine_from_id(const char *id);   /* E_NONE when Mates does not know it */

constexpr int MAX_SLOTS = 32;
/* Mates' own bank, after any build's slots: Model values RINGS_SLOT.. play Rings' models,
 * whatever the build. */
constexpr int RINGS_SLOT = 32;
constexpr int RINGS_COUNT = 6;
constexpr int ALL_SLOTS = 40;       /* the Model knob's range: 32 build slots, a bank of 8 */
/* The engine a Model value plays with this build (E_NONE for none). */
struct Config;
int slot_engine(const Config &c, int slot);
constexpr int MAX_TABLES = 16;
constexpr int MAX_CHORDS = 32;
constexpr int CHORDS_LINE = 15;
constexpr int BRAIDS_LINE = 33;

struct ChordTable {
    char name[48];
    int n;                          /* chords in the table */
    float notes[MAX_CHORDS][4];     /* semitones above the played note */
    int arp[MAX_CHORDS];            /* how many of the four the arpeggiator plays */
};

struct WaveRef {
    int bank;                       /* Plaits' factory bank, 0..2 */
    int frame;                      /* 0..63 in the bank */
    float gain;
};

/* Plaits' options menu, as the build starts it. */
enum { AUX_REGULAR = 0, AUX_STEREO = 1, AUX_SUB = 2 };

struct Config {
    char name[64];
    int from_file;                  /* 0: the built-in build */
    char path[512];                 /* the file it came from */
    int n_slots;                    /* 8 to 32, a whole number of banks of eight */
    int slot[MAX_SLOTS];            /* EngineId per slot */
    char slot_id[MAX_SLOTS][48];    /* Palette's id, for a slot Mates does not know */
    int unknown;                    /* how many slots Mates cannot play */
    int n_tables;
    ChordTable table[MAX_TABLES];
    WaveRef chords_line[CHORDS_LINE];
    WaveRef braids_line[BRAIDS_LINE];
    uint64_t stereo;                /* bit per EngineId: the build gave it a stereo render */
    /* 6-op FM slots (Palette's dx7-bank-a/b/c) can carry their own DX7 bank: 32 voices in the
     * DX7's packed format, as Plaits loads them. */
    uint8_t has_fm_bank[MAX_SLOTS];
    uint8_t fm_bank[MAX_SLOTS][4096];
    char fm_bank_name[MAX_SLOTS][24];
    int aux_output;                 /* AUX_* */
};

/* The build Mates was made with (thread-safe, parsed on first use). */
const Config &builtin();

/* Parse one configuration. Returns 1 and fills *out on success, 0 if it is not one. */
int parse_config(const char *json, Config *out);

}  // namespace palette

#endif
