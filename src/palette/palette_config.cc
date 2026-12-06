// Mates: reading a Plaits Palette configuration (see palette_config.h).
#include "palette/palette_config.h"
#include "palette/palette_default.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <algorithm>
#include <string>
#include <utility>
#include <vector>

namespace palette {

const EngineInfo ENGINE_INFO[E_COUNT] = {
    {"", NULL, "Empty"},
    {"virtual-analog-vcf", NULL, "VA + VCF"},
    {"phase-distortion", NULL, "Phase Distortion"},
    {"dx7-bank-a", "six-op-fm-1", "6-Op FM 1"},
    {"dx7-bank-b", "six-op-fm-2", "6-Op FM 2"},
    {"dx7-bank-c", "six-op-fm-3", "6-Op FM 3"},
    {"wave-terrain", NULL, "Wave Terrain"},
    {"string-machine", NULL, "String Machine"},
    {"chiptune", NULL, "Chiptune"},
    {"virtual-analog", NULL, "Virtual Analog"},
    {"waveshaping", NULL, "Waveshaping"},
    {"two-op-fm", "fm", "2-Op FM"},
    {"granular-formant", NULL, "Granular Formant"},
    {"harmonic-oscillator", "additive", "Harmonic Osc"},
    {"wavetable", NULL, "Wavetable"},
    {"chords", NULL, "Chords"},
    {"speech", NULL, "Speech"},
    {"swarm", NULL, "Swarm"},
    {"filtered-noise", "noise", "Filtered Noise"},
    {"particle-noise", NULL, "Particle Noise"},
    {"inharmonic-string", NULL, "Inharmonic String"},
    {"modal-resonator", NULL, "Modal Resonator"},
    {"analog-bass-drum", "bass-drum", "Bass Drum"},
    {"analog-snare-drum", "snare-drum", "Snare Drum"},
    {"analog-hi-hat", "hi-hat", "Hi-Hat"},
    {"csaw", NULL, "CSaw"},
    {"sub-oscillator", NULL, "Sub Osc"},
    {"saw-comb", NULL, "Saw Comb"},
    {"wave-scan", NULL, "Wave Scan"},
    {"fold", NULL, "Fold"},
    {"acid", NULL, "Acid"},
    {"chords-supersaw", NULL, "Supersaw Chords"},
    {"wave-paraphonic", NULL, "Wave Paraphonic"},
    {"helix", NULL, "Helix"},
    {"vowel-fof", NULL, "Vowel FOF"},
    {"ring-mod", NULL, "Ring Mod"},
    {"saw-square", NULL, "Saw Square"},
    {"noise-bank", NULL, "Noise Bank"},
    {"mates-rings-modal", NULL, "Rings Modal"},
    {"mates-rings-sympathetic", NULL, "Rings Sympathetic"},
    {"mates-rings-string", NULL, "Rings String"},
    {"mates-rings-fm", NULL, "Rings FM Voice"},
    {"mates-rings-quantized", NULL, "Rings Quantized"},
    {"mates-rings-reverb", NULL, "Rings String+Verb"},
};

int slot_engine(const Config &c, int slot) {
    if (slot >= RINGS_SLOT) return slot < RINGS_SLOT + RINGS_COUNT ? E_RINGS_MODAL + (slot - RINGS_SLOT) : E_NONE;
    if (c.n_slots <= 0) return E_NONE;
    /* past the build's last slot (a 24-slot build and a knob turned far): its last slot */
    if (slot >= c.n_slots) slot = c.n_slots - 1;
    return slot < 0 ? c.slot[0] : c.slot[slot];
}

int engine_from_id(const char *id) {
    if (!id || !*id) return E_NONE;
    for (int i = 1; i < E_COUNT; i++) {
        if (!strcmp(ENGINE_INFO[i].id, id)) return i;
        if (ENGINE_INFO[i].alias && !strcmp(ENGINE_INFO[i].alias, id)) return i;
    }
    // More names Palette uses (its stock Plaits build: "harmonic", "analog-snare").
    static const char *const MORE[][2] = {{"harmonic", "harmonic-oscillator"}, {"analog-snare", "analog-snare-drum"}};
    for (const auto &m : MORE)
        if (!strcmp(m[0], id)) return engine_from_id(m[1]);
    return E_NONE;
}

// ---- a small JSON reader: enough for a configuration file, run once, off the audio thread.
namespace {

struct JVal {
    enum Type { NUL, BOOL, NUM, STR, ARR, OBJ } t = NUL;
    double num = 0;
    std::string str;
    std::vector<JVal> arr;
    std::vector<std::pair<std::string, JVal>> obj;

    const JVal *get(const char *k) const {
        if (t != OBJ) return NULL;
        for (const auto &kv : obj)
            if (kv.first == k) return &kv.second;
        return NULL;
    }
    double number(const char *k, double def) const {
        const JVal *v = get(k);
        return v && v->t == NUM ? v->num : def;
    }
    std::string string(const char *k) const {
        const JVal *v = get(k);
        return v && v->t == STR ? v->str : std::string();
    }
};

struct Reader {
    const char *p;
    const char *end;
    int depth = 0;

    void ws() {
        while (p < end && (*p == ' ' || *p == '\n' || *p == '\r' || *p == '\t')) p++;
    }
    bool lit(const char *s) {
        size_t n = strlen(s);
        if ((size_t)(end - p) < n || strncmp(p, s, n)) return false;
        p += n;
        return true;
    }
    static void utf8(std::string &out, unsigned c) {
        if (c < 0x80) out += (char)c;
        else if (c < 0x800) { out += (char)(0xc0 | (c >> 6)); out += (char)(0x80 | (c & 63)); }
        else { out += (char)(0xe0 | (c >> 12)); out += (char)(0x80 | ((c >> 6) & 63)); out += (char)(0x80 | (c & 63)); }
    }
    bool str(std::string &out) {
        if (p >= end || *p != '"') return false;
        p++;
        while (p < end && *p != '"') {
            if (*p == '\\') {
                if (++p >= end) return false;
                char c = *p++;
                switch (c) {
                    case 'n': out += '\n'; break;
                    case 't': out += '\t'; break;
                    case 'r': out += '\r'; break;
                    case 'b': out += '\b'; break;
                    case 'f': out += '\f'; break;
                    case 'u': {
                        if (end - p < 4) return false;
                        char hex[5] = {p[0], p[1], p[2], p[3], 0};
                        p += 4;
                        utf8(out, (unsigned)strtoul(hex, NULL, 16));
                        break;
                    }
                    default: out += c;
                }
            } else {
                out += *p++;
            }
        }
        if (p >= end) return false;
        p++;
        return true;
    }
    bool val(JVal &v) {
        if (++depth > 64) return false;
        ws();
        bool ok = true;
        if (p >= end) ok = false;
        else if (*p == '{') {
            v.t = JVal::OBJ;
            p++;
            ws();
            if (p < end && *p == '}') p++;
            else {
                for (;;) {
                    ws();
                    std::string k;
                    if (!str(k)) { ok = false; break; }
                    ws();
                    if (p >= end || *p != ':') { ok = false; break; }
                    p++;
                    v.obj.emplace_back(k, JVal());
                    if (!val(v.obj.back().second)) { ok = false; break; }
                    ws();
                    if (p < end && *p == ',') { p++; continue; }
                    if (p < end && *p == '}') { p++; break; }
                    ok = false;
                    break;
                }
            }
        } else if (*p == '[') {
            v.t = JVal::ARR;
            p++;
            ws();
            if (p < end && *p == ']') p++;
            else {
                for (;;) {
                    v.arr.emplace_back();
                    if (!val(v.arr.back())) { ok = false; break; }
                    ws();
                    if (p < end && *p == ',') { p++; continue; }
                    if (p < end && *p == ']') { p++; break; }
                    ok = false;
                    break;
                }
            }
        } else if (*p == '"') {
            v.t = JVal::STR;
            ok = str(v.str);
        } else if (lit("true")) {
            v.t = JVal::BOOL;
            v.num = 1;
        } else if (lit("false")) {
            v.t = JVal::BOOL;
        } else if (lit("null")) {
            v.t = JVal::NUL;
        } else {
            char *e = NULL;
            v.t = JVal::NUM;
            v.num = strtod(p, &e);
            if (e == p) ok = false;
            else p = e;
        }
        depth--;
        return ok;
    }
};

void copy_str(char *dst, size_t n, const std::string &s) {
    snprintf(dst, n, "%s", s.c_str());
}

void line_from(const JVal *arr, WaveRef *out, int n, const int *bank_map, int n_banks) {
    if (!arr || arr->t != JVal::ARR) return;
    int k = 0;
    for (const JVal &e : arr->arr) {
        if (k >= n) break;
        int b = (int)e.number("bank", 0);
        int bank = (b >= 0 && b < n_banks) ? bank_map[b] : 0;
        if (bank < 0) bank = 0;
        out[k].bank = bank;
        out[k].frame = std::min(63, std::max(0, (int)e.number("frame", 0)));
        out[k].gain = (float)e.number("gain", 1.0);
        k++;
    }
}

}  // namespace

// Chords' 15 waves as the module has them, and a 33-wave line spread over the three banks:
// used when a configuration does not give its own.
static const int STOCK_CHORDS_LINE[CHORDS_LINE][2] = {
    {2, 49}, {2, 54}, {2, 52}, {0, 48}, {0, 49}, {0, 50}, {0, 55}, {2, 39},
    {2, 38}, {2, 37}, {2, 36}, {2, 35}, {2, 34}, {2, 33}, {2, 32}};

static void stock_lines(Config *c) {
    for (int i = 0; i < CHORDS_LINE; i++) {
        c->chords_line[i].bank = STOCK_CHORDS_LINE[i][0];
        c->chords_line[i].frame = STOCK_CHORDS_LINE[i][1];
        c->chords_line[i].gain = 1.f;
    }
    for (int i = 0; i < BRAIDS_LINE; i++) {
        c->braids_line[i].bank = i / 11;
        c->braids_line[i].frame = (i % 11) * 6;
        c->braids_line[i].gain = 1.f;
    }
}

int parse_config(const char *json, Config *c) {
    if (!json) return 0;
    JVal root;
    Reader r{json, json + strlen(json)};
    if (!r.val(root) || root.t != JVal::OBJ) return 0;
    if (root.string("format") != "rubato-plaits-palette-configuration") return 0;
    const JVal *recipe = root.get("recipe");
    if (!recipe || recipe->t != JVal::OBJ) return 0;
    const JVal *slots = recipe->get("slots");
    if (!slots || slots->t != JVal::ARR || slots->arr.empty()) return 0;

    memset(c, 0, sizeof *c);
    copy_str(c->name, sizeof c->name, root.string("name"));
    c->n_slots = std::min((int)slots->arr.size(), MAX_SLOTS);
    for (int i = 0; i < c->n_slots; i++) {
        std::string id = slots->arr[i].string("engine");
        copy_str(c->slot_id[i], sizeof c->slot_id[i], id);
        c->slot[i] = engine_from_id(id.c_str());
        /* an empty slot is meant to be empty; an engine Mates lacks is counted */
        if (c->slot[i] == E_NONE && !id.empty()) c->unknown++;
    }

    stock_lines(c);
    const JVal *res = recipe->get("resources");
    const JVal *tables = res ? res->get("chordTables") : NULL;
    if (tables && tables->t == JVal::ARR) {
        for (const JVal &t : tables->arr) {
            if (c->n_tables >= MAX_TABLES) break;
            const JVal *chords = t.get("chords");
            if (!chords || chords->t != JVal::ARR || chords->arr.empty()) continue;
            ChordTable &ct = c->table[c->n_tables];
            copy_str(ct.name, sizeof ct.name, t.string("name"));
            for (const JVal &ch : chords->arr) {
                if (ct.n >= MAX_CHORDS) break;
                const JVal *v = ch.get("voices");
                if (!v || v->t != JVal::ARR) continue;
                for (int j = 0; j < 4; j++)
                    ct.notes[ct.n][j] = j < (int)v->arr.size() ? (float)(v->arr[j].num / 100.0) : 0.f;
                ct.arp[ct.n] = std::min(4, std::max(1, (int)ch.number("arpLength", 4)));
                ct.n++;
            }
            if (ct.n) c->n_tables++;
        }
    }
    const JVal *wb = res ? res->get("wavetableBank") : NULL;
    if (wb) {
        /* The banks the lines refer to, by position in "entries": Plaits' factory banks
         * (mutable-1..3). A custom bank is not something Mates has; it reads bank 1. */
        int bank_map[16];
        int n_banks = 0;
        const JVal *entries = wb->get("entries");
        if (entries && entries->t == JVal::ARR) {
            for (const JVal &e : entries->arr) {
                if (n_banks >= 16) break;
                std::string id = e.string("id");
                int b = 0;
                if (!strncmp(id.c_str(), "mutable-", 8)) b = atoi(id.c_str() + 8) - 1;
                bank_map[n_banks++] = (b >= 0 && b <= 2) ? b : 0;
            }
        }
        const JVal *lines = wb->get("waveLines");
        if (lines && n_banks) {
            line_from(lines->get("chords"), c->chords_line, CHORDS_LINE, bank_map, n_banks);
            line_from(lines->get("braids"), c->braids_line, BRAIDS_LINE, bank_map, n_banks);
        }
    }
    /* DX7 banks for the 6-op FM slots: {"slot": "3", "bank": {"voices": [{"packed": [128 bytes]}, ...]}} */
    const JVal *banks = res ? res->get("userDataBanks") : NULL;
    if (banks && banks->t == JVal::ARR) {
        for (const JVal &b : banks->arr) {
            const JVal *sv = b.get("slot");
            int slot = -1;
            if (sv && sv->t == JVal::STR) slot = atoi(sv->str.c_str());
            else if (sv && sv->t == JVal::NUM) slot = (int)sv->num;
            const JVal *bank = b.get("bank");
            const JVal *voices = bank ? bank->get("voices") : NULL;
            if (slot < 0 || slot >= c->n_slots || !voices || voices->t != JVal::ARR) continue;
            uint8_t *dst = c->fm_bank[slot];
            memset(dst, 0, 4096);
            int n = 0;
            for (const JVal &v : voices->arr) {
                if (n >= 32) break;
                const JVal *packed = v.get("packed");
                if (!packed || packed->t != JVal::ARR || packed->arr.size() < 128) continue;
                for (int k = 0; k < 128; k++) dst[n * 128 + k] = (uint8_t)packed->arr[(size_t)k].num;
                n++;
            }
            if (n) {
                c->has_fm_bank[slot] = 1;
                std::string bn = bank->string("name");
                if (bn.empty()) bn = bank->string("id");
                copy_str(c->fm_bank_name[slot], sizeof c->fm_bank_name[slot], bn);
            }
        }
    }
    const JVal *st = recipe->get("stereoEngines");
    if (st && st->t == JVal::ARR)
        for (const JVal &e : st->arr) {
            int id = engine_from_id(e.str.c_str());
            if (id != E_NONE) c->stereo |= (uint64_t)1 << id;
        }
    const JVal *opts = recipe->get("initialOptions");
    if (opts) {
        std::string aux = opts->string("auxOutput");
        c->aux_output = aux == "stereo" ? AUX_STEREO : aux == "suboscillator" ? AUX_SUB : AUX_REGULAR;
    }
    /* No chord table: Plaits' own. */
    if (!c->n_tables) {
        static const float orig[11][4] = {
            {0, 0.01f, 11.99f, 12}, {0, 7, 7.01f, 12}, {0, 5, 7, 12}, {0, 3, 7, 12}, {0, 3, 7, 10},
            {0, 3, 10, 14}, {0, 3, 10, 17}, {0, 2, 9, 16}, {0, 4, 11, 14}, {0, 4, 7, 11}, {0, 4, 7, 12}};
        static const int arp[11] = {1, 2, 3, 3, 4, 4, 4, 4, 4, 4, 3};
        ChordTable &ct = c->table[0];
        copy_str(ct.name, sizeof ct.name, "Original");
        ct.n = 11;
        for (int i = 0; i < 11; i++) {
            for (int j = 0; j < 4; j++) ct.notes[i][j] = orig[i][j];
            ct.arp[i] = arp[i];
        }
        c->n_tables = 1;
    }
    return 1;
}

const Config &builtin() {
    static Config *c = [] {
        static Config cfg;
        parse_config(PALETTE_DEFAULT_JSON, &cfg);
        cfg.from_file = 0;
        return &cfg;
    }();
    return *c;
}

}  // namespace palette
