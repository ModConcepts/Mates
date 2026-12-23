// Mates.cpp - the MPC plugin: Akai's MPC Plugin SDK around the shared core.
//
// Mutable Instruments Plaits' macro oscillator playing a Plaits Palette build, from pads and
// MIDI notes (MOSC), in Tings' frame: four Maths-style function generators routed by ROUTE
// to any knob, FLTR, GRAIN, Beads' reverb and TURING.
//
// The DSP is in mates_core.h; the Palette build is read by src/palette/palette_config.cc. This file declares the parameters from the generated table
// (param_data.h, written by ../gen_params.py), feeds them to the core, passes on notes and
// the host clock, and writes the display-only parameters that the skin draws with
// (design/build_skin.py).
//
// Identity is permanent: the uid, the parameter ids (the keys in param_data.h) and the
// parameter order are what saved projects refer to. Append new parameters at the end of
// the table in gen_params.py, never reorder.

// stmlib: use the portable Clip16 and Sqrt. The other path is ARM32 assembly.
#define TEST 1

#include "mpc_plugin.h"
#include "dsp/mpe.h"
#include "midi_port.h"   // 1.5: MIDI out to MPC tracks (TURING notes, LFO, FG and Turing X as CCs)

#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <ctime>

// The SDK build compiles the .cpp files directly in src/ and nothing else, so the vendored
// Mutable Instruments sources are compiled here, as part of this file. Their warnings are
// not ours.
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-parameter"
#pragma GCC diagnostic ignored "-Wunused-local-typedefs"
#pragma GCC diagnostic ignored "-Wunused-variable"
#pragma GCC diagnostic ignored "-Wunused-function"
#pragma GCC diagnostic ignored "-Wsign-compare"
#endif
#include "mates_core.h"
#include "palette/palette_library.h"

#include <dlfcn.h>
// (Plaits', the Palette code's and Braids' tables are compiled in their own .cpp files.)
#include "stmlib/dsp/units.cc"
#include "stmlib/utils/random.cc"
#include "marbles/random/t_generator.cc"
#include "marbles/random/x_y_generator.cc"
#include "marbles/random/output_channel.cc"
#include "marbles/random/quantizer.cc"
#include "marbles/random/lag_processor.cc"
#include "marbles/random/discrete_distribution_quantizer.cc"
#include "marbles/ramp/ramp_extractor.cc"
#include "marbles/resources.cc"
#include "beads/dsp/trigger_generator.cc"
#include "beads/dsp/delay_controller.cc"
#include "beads/dsp/delay_clock.cc"
#include "beads/dsp/mu_law.cc"
#include "beads/resources.cc"
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic pop
#endif

class Mates : public mpc::Plugin
{
public:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Mates";
        i.vendor = "ModConcepts";
        i.uniqueId = MPC_FOURCC('M', 't', 's', 'M');   // == "uid" in plugin.json
        i.version = 2000;
        i.isInstrument = true;
        i.numInputs = 0;
        i.numOutputs = 2;
        i.tailSamples = 0;    // unknown: the delay and reverb ring on
        return i;
    }

#if defined(__arm__) && !defined(__aarch64__)
    static constexpr bool kGen1 = true;    // the 32-bit build, for Gen1 MPCs
#else
    static constexpr bool kGen1 = false;
#endif

    Mates() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        for (int i = 0; i < P_COUNT; ++i)
        {
            const tings_pdef_t& d = PDEF[i];
            if (d.law == LAW_OPT)
            {
                std::vector<std::string> options;
                for (int k = 0; k < POPT_MAX && POPT[i][k] != nullptr; ++k) options.push_back(POPT[i][k]);
                int def = (int)d.def;
                if (kGen1 && i == P_RPL_ON) def = 2;   // Gen1: the filter starts in Eco
                addParam(choiceParam(d.key, PNAME[i], options, def));
            }
            else if (d.law == LAW_INT)
                addParam(intParam(d.key, PNAME[i], (int)d.min, (int)d.max, (int)d.def, i == P_COARSE ? "st" : ""));
            else
            {
                // Rates, times, slopes and depths are stored as the knob position;
                // formatValue() names them. Display values are written by the plugin.
                Param p = floatParam(d.key, PNAME[i], d.min, d.max, d.def);
                if (tings::is_display_param(i)) p.automatable = false;
                addParam(p);
            }
        }
        if (numParams() != P_COUNT) mpc::log("Mates: parameter count mismatch");
        // 1.4: MPE, last of all (its parameters are appended after Mates' own; Mates' later
        // parameters go in the room left in gen_params.py's EXPR_DISPLAY, before these).
        // Destinations are Mates' own (Press To / Slide To, below parameter 256, where the
        // MPC's screen can set them), so the SDK's Press and Slide are plain on/off switches.
        enableMpe(mpc::MpeOptions());
        midi_.open("Mates MIDI", "MIDI Out");

        for (int k = 0; k < PRESET_COUNT; ++k)
        {
            std::vector<float> v(PRESET_VALUE[k], PRESET_VALUE[k] + P_COUNT);
            if (kGen1)
            {
                // Gen1 (32-bit, a slower CPU): every preset plays one voice with the filter
                // in Eco. Both can still be raised on the MOSC and FLTR pages.
                v[P_POLY] = 0.0f;                       // "1"
                if (v[P_RPL_ON] == 1.0f) v[P_RPL_ON] = 2.0f;   // HQ -> Eco
            }
            addProgram(PRESET_NAME[k], v);
        }

        // The voices and the reverb memory, on the heap. They start on the Palette build
        // Mates was made with; the library looks for others on the MPC's drives on its own
        // thread and hands one over when it is wanted (see process()).
        core_ = tings::create();
        lib_.Start(pluginFolder());
        // The pictures start in step with the defaults, so a fresh instance and a
        // reloaded one save the same state.
        if (core_ != nullptr) writeDisplays(true, false);
    }

    ~Mates() override { midiAllOff(); tings::destroy(core_); }

    // Called on resume and after a project, preset or program load: silence, no held
    // notes, modulators at rest, every value at its loaded setting.
    void reset() override
    {
        if (core_ == nullptr) return;
        migrateRouting();
        midiAllOff();
        for (int i = 0; i < P_COUNT; ++i)
            if (!tings::is_display_param(i)) tings::store_param(core_, i, get(i));
        tings::reset(core_);
        polySeen_ = getInt(P_POLY);
        polyWait_ = kPolyWait;
        for (int s = 0; s < 4; ++s) eorHold_[s] = eocHold_[s] = 0;
        dispWait_ = 0;
        mpeSeen_ = -1;
        writeDisplays(true, false);
    }

    // ---- SIGNS RANDOM: a momentary button that deals the 8 lanes 8 different destinations,
    // musical ones only (not Off, Pitch, Model, Level, Fine, the filter's Mix or the VCA's Depth).
    uint32_t rng_ = 0x6d617465u;
    float rnd() { rng_ ^= rng_ << 13; rng_ ^= rng_ >> 17; rng_ ^= rng_ << 5; return (float)(rng_ >> 8) / 16777216.0f; }
    void signsRandom()
    {
        if (getInt(P_SIGNS_RANDOM) == 0) return;
        // 1.2 (as Friends 1.3.7): RANDOM deals only the first N lanes; the rest keep theirs
        // and stay out of the pool, so no two lanes share a destination
        const int nl = std::max(1, std::min(8, getInt(P_SIGNS_RAND_N)));
        std::vector<int> pool;
        for (int o = 1; o < ROUTE_TARGET_N; ++o)
        {
            const int d = ROUTE_TARGET[o];
            bool kept = false;
            for (int l = nl; l < 8; ++l)
                kept = kept || getInt(P_LANE1_DEST + l) == o;
            if (!kept && d != P_COARSE && d != P_MODEL && d != P_LEVEL && d != P_FINE && d != P_RPL_MIX && d != P_RPB_DEPTH)
                pool.push_back(o);
        }
        for (int l = 0; l < nl && !pool.empty(); ++l)
        {
            const size_t k = (size_t)(rnd() * (float)pool.size()) % pool.size();
            set(P_LANE1_DEST + l, (float)pool[k]);
            notifyHostParameterChanged(P_LANE1_DEST + l);
            pool.erase(pool.begin() + (long)k);
        }
        set(P_SIGNS_RANDOM, 0.0f);
        notifyHostParameterChanged(P_SIGNS_RANDOM);
    }

    // ---- Model past the build's last slot: a 24-slot build has no fourth bank, so Model values
    // 24-31 used to play its last slot over a third of the knob. Jump the gap instead: up to
    // Rings' first model, or down to the build's last slot.
    int modelSeen_ = 0;
    void skipEmptySlots()
    {
        const int n = core_ != nullptr ? core_->cfg->n_slots : 0;
        const int v = getInt(P_MODEL);
        if (n > 0 && v >= n && v < palette::RINGS_SLOT)
        {
            const int to = v > modelSeen_ ? palette::RINGS_SLOT : n - 1;
            set(P_MODEL, (float)to);
            notifyHostParameterChanged(P_MODEL);
            modelSeen_ = to;
            return;
        }
        modelSeen_ = v;
    }

    // ---- SIGNS LANE / LANE AMT: Lane picks a lane, Lane Amt edits that lane's amount (so the
    // eight amounts fit on one Q-Link bank). A change on either side is copied to the other.
    int laneSeen_ = -1;
    float laneAmtSeen_ = 0.0f;
    void syncLane()
    {
        const int sel = std::max(0, std::min(7, getInt(P_LANE_SEL) - 1));
        const float proxy = get(P_LANE_AMT), real = get(P_LANE1_AMT + sel);
        if (sel != laneSeen_ || (real != laneAmtSeen_ && proxy == laneAmtSeen_))
        {
            laneSeen_ = sel;
            laneAmtSeen_ = real;
            if (proxy != real) { set(P_LANE_AMT, real); notifyHostParameterChanged(P_LANE_AMT); }
        }
        else if (proxy != laneAmtSeen_)
        {
            laneAmtSeen_ = proxy;
            set(P_LANE1_AMT + sel, proxy);
            notifyHostParameterChanged(P_LANE1_AMT + sel);
        }
    }

    // The Builds panel's buttons. Called from any thread: only pass the request on.
    void parameterChanged(int index, float v) override
    {
        if (index != P_S5_DEST) return;   // the Builds panel: 1-8 a row, 9 Reload
        const int k = (int)std::lround(v);
        if (k >= 1 && k <= 8) lib_.RequestLoad(k - 1);
        else if (k == 9) lib_.RequestScan();
    }

    // The project remembers its build by name and file, and asks for it again when it loads.
    void saveExtraState(std::vector<uint8_t>& out) override
    {
        if (core_ == nullptr) return;
        const palette::Config* c = core_->cfg;
        std::string file = c->from_file ? std::string(c->path) : std::string();
        const size_t slash = file.rfind('/');
        if (slash != std::string::npos) file = file.substr(slash + 1);
        // "TX1": saved with the Turing X page, so FG5's old keys hold Turing X slots (see loadExtraState)
        // "FL2": saved with FG B as the VCA and without FLTR's FM (1.0.1)
        // "TR2": TURING's Range in single octaves, 1-10 (1.0.1; before it was 2, 5 or 10)
        // "CK2": FG Clock as nine buttons (1.2; before it was a knob, x16 to /16)
        // "LF1": LFO Shape and Spread in rpl_fm and pal_slots (1.5; before, a display and an old FM depth)
        const std::string blob = std::string("MPAL1") + '\0' + c->name + '\0' + file + '\0' + "TX1" + '\0' + "FL2" + '\0' + "TR2" + '\0' + "CK2" + '\0' + "LF1" + '\0';
        out.insert(out.end(), blob.begin(), blob.end());
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        // A project saved before the Turing X page holds FG5's old values in the keys that now carry ROUTE's
        // Turing X slots: start those slots from their defaults instead.
        bool tx = false;
        for (size_t i = 0; i + 4 <= size; ++i)
            if (std::memcmp(data + i, "TX1", 4) == 0) { tx = true; break; }
        if (!tx)
            for (int k = 0; k < 4; ++k)
                for (int i : {tings::XSLOT_SRC[k], tings::XSLOT_DEST[k], tings::XSLOT_DEPTH[k]})
                {
                    set(i, PDEF[i].def);
                    notifyHostParameterChanged(i);
                }
        bool fl2 = false;
        for (size_t i = 0; i + 4 <= size; ++i)
            if (std::memcmp(data + i, "FL2", 4) == 0) { fl2 = true; break; }
        if (!fl2) migrateFilter();
        // Before 1.5 the keys that carry LFO Shape and Spread held other things: start the LFO as it
        // was (sines, an eighth of a cycle apart)
        bool lf1 = false;
        for (size_t i = 0; i + 4 <= size; ++i)
            if (std::memcmp(data + i, "LF1", 4) == 0) { lf1 = true; break; }
        if (!lf1)
        {
            set(P_RPL_FM, 0.f);
            notifyHostParameterChanged(P_RPL_FM);
            set(P_PAL_SLOTS, 1.f);
            notifyHostParameterChanged(P_PAL_SLOTS);
        }
        bool tr2 = false;
        for (size_t i = 0; i + 4 <= size; ++i)
            if (std::memcmp(data + i, "TR2", 4) == 0) { tr2 = true; break; }
        const bool ours = size >= 6 && std::memcmp(data, "MPAL1", 6) == 0;   // only a project Mates saved
        if (ours && !tr2)
        {
            // TURING's Range was 2 / 5 / 10 Oct (0, 1, 2); it is now 1-10 Oct (0-9)
            static const float kOld[3] = {1.f, 4.f, 9.f};
            set(P_MRB_RANGE, kOld[std::min(std::max(getInt(P_MRB_RANGE), 0), 2)]);
            notifyHostParameterChanged(P_MRB_RANGE);
        }
        bool ck2 = false;
        for (size_t i = 0; i + 4 <= size; ++i)
            if (std::memcmp(data + i, "CK2", 4) == 0) { ck2 = true; break; }
        if (ours && !ck2)
        {
            // FG Clock was a knob (Off, x16 ... x1 ... /16); it is now nine buttons. Move each
            // to the nearest one by ratio (Off stays Free).
            static const float kRatio[tings::CLOCK_STEPS] = {0.f, 1.f / 8, 1.f / 4, 1.f / 3, 1.f, 2.f, 3.f, 4.f, 8.f};
            for (int g = 0; g < 4; ++g)
            {
                const int i = tings::src_base(g) + tings::F_RATE;
                int on = 0, num = 1, den = 1;
                tings::clock_of_v1(get(i), &on, &num, &den);
                int best = 0;
                if (on)
                {
                    const float r = std::log2((float)num / (float)den);
                    float bd = 1e9f;
                    for (int k = 1; k < tings::CLOCK_STEPS; ++k)
                    {
                        const float dd = std::fabs(std::log2(kRatio[k]) - r);
                        if (dd < bd) { bd = dd; best = k; }
                    }
                }
                set(i, (float)best / (float)(tings::CLOCK_STEPS - 1));
                notifyHostParameterChanged(i);
            }
        }
        if (size < 6 || std::memcmp(data, "MPAL1", 6) != 0) return;
        const char* p = reinterpret_cast<const char*>(data) + 6;
        const char* end = reinterpret_cast<const char*>(data) + size;
        const char* z = static_cast<const char*>(std::memchr(p, 0, (size_t)(end - p)));
        if (z == nullptr) return;
        const std::string name(p, z);
        const char* f = z + 1;
        const char* z2 = f < end ? static_cast<const char*>(std::memchr(f, 0, (size_t)(end - f))) : nullptr;
        const std::string file = z2 != nullptr ? std::string(f, z2) : std::string();
        lib_.RequestFind(name, file);
    }

    // A project saved before 1.0.1: FG B routed to the filter (FREQ, RES, DRIVE, FM, MIX) and
    // FLTR's FM brought FG B into the cutoff. FG B is the VCA now, so if FG A is free its
    // routing moves there (with FG B's rise, fall, slope and loop), and the VCA starts open.
    void migrateFilter()
    {
        auto put = [this](int i, float v) { set(i, v); notifyHostParameterChanged(i); };
        const float fgb = get(P_RPB_DEPTH), fm = get(P_RPL_FM), fga = get(P_RPA_DEPTH);
        if (std::fabs(fga) < 1e-4f && (std::fabs(fgb) > 1e-4f || std::fabs(fm) > 1e-4f))
        {
            for (int k = 0; k < 3; ++k) put(P_RPA_ATTACK + k, get(P_RPB_ATTACK + k));
            put(P_RPA_LOOP, get(P_RPB_LOOP));
            if (std::fabs(fgb) > 1e-4f) { put(P_RPA_DEST, get(P_RPB_DEST)); put(P_RPA_DEPTH, fgb); }
            else { put(P_RPA_DEST, 0.f); put(P_RPA_DEPTH, fm); }
        }
        put(P_RPB_DEPTH, 0.f);
        put(P_RPL_FM, 0.f);
        put(P_RPL_VIEW, 1.f);   // the VCA's shape: Hold
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        if (index < 0 || index >= P_COUNT) return false;   // the SDK's MPE parameters name themselves
        if (formatPalette(index, out)) return true;
        char buf[32];
        if (index == P_COARSE)
        {
            const int n = (int)std::lround(v);
            std::snprintf(buf, sizeof(buf), n > 0 ? "+%d st" : "%d st", n);
            out = buf;
            return true;
        }
        if (index == P_MODEL)
        {
            formatSlot((int)std::lround(v), out);
            return true;
        }
        if (index == P_CHORD_TABLE)
        {
            const palette::Config& pc = core_ != nullptr ? *core_->cfg : palette::builtin();
            const int k = (int)std::lround(v);
            if (k >= 0 && k < pc.n_tables) out = pc.table[k].name;
            else out = pc.n_tables ? pc.table[pc.n_tables - 1].name : "Original";
            return true;
        }
        if (index == P_MRB_RATE)
        {
            formatRate(v, out);
            return true;
        }
        const int partner = tings::display_partner(index);
        if (!tings::format_display(index, v, partner >= 0 ? get(partner) : 0.0f, buf, (int)sizeof(buf))) return false;
        out = buf;
        return true;
    }

    void process(mpc::ProcessContext& ctx) override
    {
        const int frames = ctx.numFrames;
        if (core_ != nullptr)
        {
            // The Builds panel: its buttons are commands, cleared once seen; a build the
            // library has ready goes to the core, which fades over to it.
            if (getInt(P_S5_DEST) != 0) { set(P_S5_DEST, 0.0f); notifyHostParameterChanged(P_S5_DEST); }
            rng_ += 0x9e3779b9u;   // so each press deals differently, whenever it comes
            signsRandom();
            syncLane();
            skipEmptySlots();
            int row = -1;
            if (const palette::Config* c = lib_.TakeReady(&row))
            {
                tings::offer_config(core_, c);
                pendingRow_ = row;
                if (c == core_->cfg) lib_.SetPlaying(c, row);
            }
        }
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        if (core_ == nullptr || outL == nullptr || outR == nullptr) return;
        // The exciter input. Usually the same memory as the outputs; the core reads each
        // frame before it writes it. An instrument may also be run with no input at all.
        const float* inL = (ctx.inputs != nullptr && ctx.numInputs > 0) ? ctx.inputs[0] : nullptr;
        const float* inR = (ctx.inputs != nullptr && ctx.numInputs > 1) ? ctx.inputs[1] : nullptr;

        pushParams(frames);
        syncMpe();

        // Song position and tempo for the synced generators, when the host gives both.
        const mpc::Transport& tr = ctx.transport;
        if (tr.valid && tr.ppqValid && tr.tempoValid && tr.bpm > 0.0) tings::set_clock(core_, tr.ppqPos, tr.bpm);
        else tings::set_clock(core_, -1.0, 0.0);

        // Render up to each MIDI event, then apply it, so notes land on their own sample.
        int pos = 0, k = 0;
        while (pos < frames)
        {
            while (k < ctx.numMidiEvents && ctx.midi[k].sampleOffset <= pos) sendMidiToCore(ctx.midi[k++]);
            const int end = (k < ctx.numMidiEvents && ctx.midi[k].sampleOffset < frames) ? ctx.midi[k].sampleOffset : frames;
            tings::process(core_, inL != nullptr ? inL + pos : nullptr, inR != nullptr ? inR + pos : nullptr,
                           outL + pos, outR + pos, end - pos);
            pos = end;
        }
        while (k < ctx.numMidiEvents) sendMidiToCore(ctx.midi[k++]);
        midiOut(frames);

        // The header's output meter: the block's peak, falling ~20 dB a second.
        {
            float pk = 0.0f;
            for (int i = 0; i < frames; ++i)
                pk = std::max(pk, std::max(std::fabs(outL[i]), std::fabs(outR[i])));
            outPeak_ = std::max(pk, outPeak_ * std::pow(0.1f, (float)frames / 44100.0f));
            if (pk >= 0.98f) clipHold_ = 22050;
            else if (clipHold_ > 0) clipHold_ -= frames;
        }

        // EOR / EOC lights: latch every event so a short cycle still shows on screen.
        for (int s = 0; s < 4; ++s)
        {
            tings::Mod& m = core_->mod[s];
            if (m.eor) { eorHold_[s] = kLedHold; m.eor = 0; }
            else if (eorHold_[s] > 0) eorHold_[s] -= frames;
            if (m.eoc) { eocHold_[s] = kLedHold; m.eoc = 0; }
            else if (eocHold_[s] > 0) eocHold_[s] -= frames;
        }
        if (core_->cfg_swaps != swapsSeen_)
        {
            swapsSeen_ = core_->cfg_swaps;
            lib_.SetPlaying(core_->cfg, pendingRow_);
            dispWait_ = 0;
        }
        if ((dispWait_ -= frames) <= 0)
        {
            dispWait_ = kDisplayEvery;
            writeDisplays(false, true);   // 1.2: Live View is always on (its parameter is no longer used)
        }
    }

private:
    // 20 ms. On every prepare the MPC sets parameter 0 to one end of its range and straight
    // back. Parameter 0 is Polyphony, and changing it re-voices the resonator, so a new
    // value is only passed on once it has stayed put this long.
    static const int kPolyWait = 882;
    // The skin's display values are refreshed at most every 100 ms (10 per second), and
    // only the ones that changed are sent, so the MPC's screen is never flooded.
    static const int kDisplayEvery = 4410;
    // An EOR / EOC light stays on 150 ms after its event.
    static const int kLedHold = 6615;

    void sendMidiToCore(const mpc::MidiEvent& e)
    {
        if (midiEcho(e)) return;   // our own port, handed back by the MPC
        tings::midi(core_, e.data, e.size);
    }

    // ---- 1.5 MIDI out (as Friends MIDI Test). The MPC ignores a plugin's VST MIDI out, so Mates
    // opens its own port, "Mates MIDI", which MPC tracks (MIDI, CV, plugin) can take as input:
    //   TURING t1, t2, t3 notes (Note mode) on channels 1, 2, 3
    //   LFO lanes 1-8 as CC 20-27, FG 1-4 as CC 28-31, Turing X1-X3 as CC 32-34, all on channel 1
    MidiPort midi_;
    int mNote_[3] = {-1, -1, -1};
    int mCc_[15] = {-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1};
    int mCcWait_ = 0;
    // If this track's MIDI input is All, the MPC hands the port's notes straight back as key presses;
    // in TURING's Note mode each would become the next root, and the melody would climb to the top.
    // Drop a note that matches one sent on its channel in the last 0.3 s, and our own CCs.
    long long mClock_ = 0, mOnAt_[3][128] = {}, mOffAt_[3][128] = {};
    bool midiEcho(const mpc::MidiEvent& e) const
    {
        if (!midi_.ok() || e.size < 2) return false;
        const int st = e.data[0] & 0xF0, ch = e.data[0] & 0x0F;
        if (st == 0xB0) return ch == 0 && e.data[1] >= 20 && e.data[1] <= 34;
        if ((st != 0x90 && st != 0x80) || ch > 2 || e.size < 3) return false;
        const bool on = st == 0x90 && e.data[2] > 0;
        const long long at = on ? mOnAt_[ch][e.data[1] & 127] : mOffAt_[ch][e.data[1] & 127];
        return at > 0 && mClock_ - at < (long long)(44100 * 0.3);
    }
    void midiOut(int frames)
    {
        mClock_ += frames;
        if (!midi_.ok()) { core_->mout_n = 0; return; }
        for (int i = 0; i < core_->mout_n; ++i)
        {
            const int on = core_->mout[i][0], ch = core_->mout[i][1], n = core_->mout[i][2] & 127;
            if (ch > 2) continue;
            if (on)
            {
                if (mNote_[ch] >= 0) { midi_.noteOff(ch, mNote_[ch]); mOffAt_[ch][mNote_[ch]] = mClock_; }
                midi_.noteOn(ch, n, 100);
                mOnAt_[ch][n] = mClock_;
                mNote_[ch] = n;
            }
            else if (mNote_[ch] == n)
            {
                midi_.noteOff(ch, n);
                mOffAt_[ch][n] = mClock_;
                mNote_[ch] = -1;
            }
        }
        core_->mout_n = 0;
        if ((mCcWait_ -= frames) > 0) return;
        mCcWait_ = (int)(44100 * 0.004f);   // at most 250 updates a second each, and only on a change
        for (int k = 0; k < 15; ++k)
        {
            float v;
            if (k < 8) v = tings::lfo_wave((float)std::fmod(tings::lfo_lane_phase(core_, k), 1.0), core_->p[P_RPL_FM]) * 0.5f + 0.5f;
            else if (k < 12) v = (float)core_->mod[k - 8].ad_y;
            else v = core_->mrb_x[k - 12] * 0.5f + 0.5f;
            const int c = std::max(0, std::min(127, (int)std::lround(v * 127.0f)));
            if (c != mCc_[k]) { midi_.cc(0, 20 + k, c); mCc_[k] = c; }
        }
    }
    void midiAllOff()
    {
        for (int ch = 0; ch < 3; ++ch)
            if (mNote_[ch] >= 0) { midi_.noteOff(ch, mNote_[ch]); mOffAt_[ch][mNote_[ch]] = mClock_; mNote_[ch] = -1; }
    }

    void pushParams(int frames)
    {
        const int poly = getInt(P_POLY);
        if (poly == polySeen_) polyWait_ = kPolyWait;
        else if ((polyWait_ -= frames) <= 0) { polySeen_ = poly; polyWait_ = kPolyWait; }
        tings::store_param(core_, P_POLY, (float)polySeen_);
        for (int i = 0; i < P_COUNT; ++i)
            if (i != P_POLY && !tings::is_display_param(i)) tings::store_param(core_, i, get(i));
    }

    void setDisplay(int index, float v, bool force)
    {
        if (!force && std::fabs(get(index) - v) < 1e-6f) return;
        set(index, v);
        notifyHostParameterChanged(index);
    }

    // The knob-driven pictures always follow; the moving ones only with Live View on.
    void writeDisplays(bool force, bool live)
    {
        setDisplay(P_MOSC_WAVE, tings::display_mosc_wave(core_), force);
        setDisplay(P_MOSC_ENGINE, tings::display_mosc_engine(core_), force);
        setDisplay(P_MOSC_LPG, tings::display_mosc_lpg(core_), force);
        writePaletteDisplays(force);
        for (int s = 0; s < 4; ++s)
        {
            setDisplay(P_FG1_SHAPE + s, tings::display_fg_shape(core_, s), force);
            setDisplay(P_FG1_PHASE + s, live ? tings::display_fg_phase(core_, s) : 0.0f, force);
            const int leds = live ? ((eorHold_[s] > 0 ? 1 : 0) | (eocHold_[s] > 0 ? 2 : 0)) : 0;
            setDisplay(P_FG1_LEDS + s, leds / 3.0f, force);
        }
        for (int d = 0; d < tings::NDEST; ++d)
        {
            setDisplay(tings::range_param(d), tings::display_range(core_, d), force);
            setDisplay(tings::out_param(d), live ? tings::display_out(core_, d) : 0.0f, force);
        }
        writeMrblesDisplays(force, live);
        setDisplay(P_RPL_SWEEP, tings::display_rpl_sweep(core_), force);
        setDisplay(P_RPA_SHAPE, tings::display_shape(core_, P_RPA_ATTACK, P_RPA_DECAY, P_RPA_SLOPE), force);
        setDisplay(P_RPB_SHAPE, tings::display_shape(core_, P_RPB_ATTACK, P_RPB_DECAY, P_RPB_SLOPE), force);
        setDisplay(P_GRN_CLOUD, tings::display_grn_cloud(core_), force);
        setDisplay(P_GRN_STRIP, tings::display_grn_strip(core_), force);
        writeLiveDisplays(force, live);
    }

    // ---- 1.4: the live displays.
    // Rings: round every knob a modulator can move, a light at the value it plays now (the knob
    // shows where it is set). Frame 0 (no light) while nothing moves it. RING_N frames: 0 off,
    // 1..RING_N-1 the knob's travel. Layout shared with design/build_skin.py (RING_N).
    static constexpr int kRingN = 49;
    // MPE / expression: each voice's pressure, slide and bend (0 while the voice is silent),
    // the output meter (OUT_N frames), and MPE's state for the header (0 off, 1 on).
    static constexpr int kMeterN = 25;
    static constexpr int kVoiceN = 33;
    void writeLiveDisplays(bool force, bool live)
    {
        const tings::Voice* lastV = (core_->x_last >= 0 && core_->x_last < 4) ? &core_->voice[core_->x_last] : nullptr;
        const bool lastOn = lastV != nullptr && (lastV->held || lastV->alive);
        for (int r = 0; r < RING_COUNT; ++r)
        {
            const int i = RING_PARAM[r];
            const tings_pdef_t& d = PDEF[i];
            float v = core_->p[i];          // the value the engine plays: knob + ROUTE's modulation
            float xm = 0.0f;                // + the last voice's expression, for the MOSC knobs it moves
            if (lastOn)
            {
                if (i == P_TIMBRE) xm = tings::voice_expr(core_, lastV, tings::XD_TIMBRE);
                else if (i == P_MORPH) xm = tings::voice_expr(core_, lastV, tings::XD_MORPH);
                else if (i == P_HARMONICS) xm = tings::voice_expr(core_, lastV, tings::XD_HARMONICS);
                else if (i == P_TWIST) xm = tings::voice_expr(core_, lastV, tings::XD_TWIST);
                else if (i == P_COLOUR) xm = tings::voice_expr(core_, lastV, tings::XD_COLOUR);
                else if (i == P_DECAY) xm = tings::voice_expr(core_, lastV, tings::XD_DECAY);
                else if (i == P_RPL_FREQ) xm = core_->x_cut / 9.9658f;
            }
            v += xm * (d.max - d.min);
            const float knob = get(i);
            int frame = 0;
            if (live && std::fabs(v - knob) > 0.004f * (d.max - d.min))
            {
                const float n = (std::min(std::max(v, d.min), d.max) - d.min) / (d.max - d.min);
                frame = 1 + (int)std::lround(n * (kRingN - 2));
            }
            setDisplay(P_RING_HARMONICS + r, (float)frame / (float)(kRingN - 1), force);
        }
        for (int vi = 0; vi < 4; ++vi)
        {
            const tings::Voice& v = core_->voice[vi];
            const bool on = live && vi < tings::poly_voices(core_) && (v.held || v.alive);
            const int pf = on ? 1 + (int)std::lround(std::min(std::max(v.x_press, 0.0f), 1.0f) * (kVoiceN - 2)) : 0;
            const int sf = on ? 1 + (int)std::lround(std::min(std::max(v.x_slide, 0.0f), 1.0f) * (kVoiceN - 2)) : 0;
            const float br = std::max(1.0f, core_->mpe_bend_range);
            const float bn = std::min(std::max(v.x_bend / br, -1.0f), 1.0f);
            const int bf = on ? 1 + (int)std::lround((bn + 1.0f) * 0.5f * (kVoiceN - 2)) : 0;
            setDisplay(P_V1_PRESS + vi, (float)pf / (float)(kVoiceN - 1), force);
            setDisplay(P_V1_SLIDE + vi, (float)sf / (float)(kVoiceN - 1), force);
            setDisplay(P_V1_BEND + vi, (float)bf / (float)(kVoiceN - 1), force);
        }
        // The meter: 24 segments over -48..0 dBFS (2 dB each), the last one red while clipping.
        int mf = 0;
        if (live && outPeak_ > 0.004f)
        {
            const float db = 20.0f * std::log10(outPeak_);
            mf = std::min(kMeterN - 2, std::max(1, (int)std::lround((db + 48.0f) / 2.0f)));
            if (clipHold_ > 0) mf = kMeterN - 1;
        }
        setDisplay(P_OUT_LEVEL, (float)mf / (float)(kMeterN - 1), force);
        setDisplay(P_MPE_STATE, mpe().enabled ? 1.0f : 0.0f, force);
        // SIGNS: the scrolling scope, and each lane's value now on its destination card.
        setDisplay(P_SIGNS_WAVE, tings::display_signs_wave(core_), force);
        setDisplay(P_SIGNS_SCOPE, live ? tings::display_signs_scope(core_) : 0.0f, force);
        for (int l = 0; l < 8; ++l)
            setDisplay(P_SG_LANE1 + l, live ? tings::display_sg_lane(core_, l) : 0.0f, force);
    }

    // MPE: the core takes the SDK's MPE settings each block, and Mates' own MPE switch (spare10,
    // on its page, below parameter 256) stays in step with the SDK's MPE On (set by the MPC
    // when the plugin goes on a track, or on the MPE settings page): whichever moved last wins.
    int mpeSeen_ = -1;
    void syncMpe()
    {
        const mpc::MpeParams& mp = mpeParams();
        const int mine = getInt(P_SPARE10) != 0 ? 1 : 0;
        const int sdk = mpe().enabled ? 1 : 0;
        if (mpeSeen_ < 0)
        {
            // a new instance, or one just loaded (reset()): the MPE settings (the MPC's, or the
            // project's, kept through presets by MPE's Param Lock) win over a preset's switch
            mpeSeen_ = sdk;
            if (mine != sdk) { set(P_SPARE10, (float)sdk); notifyHostParameterChanged(P_SPARE10); }
        }
        else if (mine != mpeSeen_ && mp.on >= 0)
        {
            // the switch on Mates' page moved: pass it on (MPE On's lock follows it, as the MPC's own do)
            set(mp.on, (float)mine);
            notifyHostParameterChanged(mp.on);
            if (mp.lock >= 0) { set(mp.lock, (float)mine); notifyHostParameterChanged(mp.lock); }
            mpeSeen_ = mine;
        }
        else if (sdk != mpeSeen_ || sdk != mine)
        {
            set(P_SPARE10, (float)sdk);
            notifyHostParameterChanged(P_SPARE10);
            mpeSeen_ = sdk;
        }
        const mpc::MpeSettings m = mpe();
        core_->mpe_on = m.enabled ? 1 : 0;
        core_->mpe_master = m.masterChannel();
        core_->mpe_bend_range = (float)m.bendRange;
    }

    // MRBLES: a ring of 16 step columns (empty, a held pitch, or a struck pitch on one of
    // 25 rows), the current step, the deja vu loop behind it, and the pitch distribution.
    // Layouts shared with design/build_skin.py (MRB_*).
    void writeMrblesDisplays(bool force, bool live)
    {
        const bool on = getInt(P_MRB_ON) > 0;
        const int octaves = tings::mrb_octaves(core_);
        const float vmin = tings::mrb_vlow(octaves);
        const float vmax = vmin + (float)octaves;
        for (int k = 0; k < 16; ++k)
        {
            int frame = 0;
            if (on && core_->mrb_hit[k])
            {
                int row = (int)std::lround((core_->mrb_pitch[k] - vmin) / (vmax - vmin) * 24.0f);
                row = row < 0 ? 0 : row > 24 ? 24 : row;
                frame = (core_->mrb_hit[k] == 1 ? 26 : 1) + row;
            }
            setDisplay(P_MRB_COL1 + k, frame / 50.0f, force);
        }
        const int pos = core_->mrb_pos;
        setDisplay(P_MRB_HEAD, on && pos >= 0 ? (1 + pos) / 16.0f : 0.0f, force);
        const bool looping = (getInt(P_MRB_DV_T) > 0 || getInt(P_MRB_DV_X) > 0) && get(P_MRB_DEJAVU) > 0.02f;
        const int len = core_->mrb->length();
        setDisplay(P_MRB_LOOP, on && looping && pos >= 0 ? (1 + pos * 16 + (len - 1)) / 256.0f : 0.0f, force);
        // t2/X2 and t3/X3: a column per step for each (frame 0 empty, 1..25 a struck pitch)
        for (int l = 0; l < 2; ++l)
            for (int k = 0; k < 16; ++k)
            {
                int frame = 0;
                if (on && core_->mrb_lhit[l][k])
                {
                    int row = (int)std::lround((core_->mrb_lpitch[l][k] - vmin) / (vmax - vmin) * 24.0f);
                    frame = 1 + (row < 0 ? 0 : row > 24 ? 24 : row);
                }
                setDisplay((l ? P_MRB_L3_1 : P_MRB_L2_1) + k, frame / 25.0f, force);
            }
        for (int l = 0; l < 3; ++l)
            setDisplay(P_MRB_X1 + l, on && live ? (core_->mrb_x[l] + 1.0f) * 0.5f : 0.0f, force);   // ROUTE's meters, with Live View
        const int si = (int)std::lround(get(P_MRB_SPREAD) * 7.0f), bi = (int)std::lround(get(P_MRB_XBIAS) * 7.0f);
        setDisplay(P_MRB_DIST, (si * 8 + bi) / 63.0f, force);
    }

    // ---- the Palette build and the Builds panel
    // What the screen shows of the build and the list. The pictures follow values; the words
    // are this plugin's text for them (formatPalette), so when only the words change, the
    // value flips between two equal-looking frames to make the MPC ask for them again.
    void writePaletteDisplays(bool force)
    {
        const palette::Config& pc = *core_->cfg;
        const int gen = lib_.Generation() + core_->cfg_swaps;
        if (gen != palGen_) { palGen_ = gen; palFlip_ ^= 1; force = true; }
        const float flip = (float)palFlip_;
        for (int k = 0; k < palette::MAX_SLOTS; ++k)
            setDisplay(P_SLOT1_ENG + k, tings::display_slot_engine(core_, k), force);
        setDisplay(P_PAL_NSLOTS, (pc.n_slots / 8) / 4.0f, force);
        setDisplay(P_PAL_TABLES, pc.n_tables / 16.0f + flip * 0.001f, force);
        setDisplay(P_PAL_SOURCE, (pc.unknown ? 0.5f : 0.0f) + flip * 0.25f, force);
        const int playing = lib_.PlayingRow();
        setDisplay(P_PAL_PLAYING, (playing >= 0 && playing < palette::MAX_LISTED ? playing : 8) / 8.0f, force);
        setDisplay(P_PAL_COUNT, lib_.Count() / 8.0f + flip * 0.001f, force);
        const int state = core_->cfg_next != nullptr ? 1 : (lib_.HasMissing() ? 2 : 0);
        setDisplay(P_PAL_STATE, state / 2.0f, force);
        setDisplay(P_PAL_NAME, flip, force);
        setDisplay(P_PAL_WHERE, flip, force);
        for (int r = 0; r < palette::MAX_LISTED; ++r)
        {
            const int st = lib_.RowStatus(r);   // 0 none, 1 all engines, 2 some silent
            setDisplay(P_PAL_ROW1 + r, st == 0 ? 0.0f : ((st == 1 ? 1 : 3) + palFlip_) / 4.0f, force);
            setDisplay(P_PAL_DET1 + r, flip, force);
        }
    }

    static std::string upper(std::string t)
    {
        for (char& ch : t) ch = (char)std::toupper((unsigned char)ch);
        return t;
    }

    static std::string fileOf(const std::string& path)
    {
        const size_t slash = path.rfind('/');
        return slash == std::string::npos ? path : path.substr(slash + 1);
    }

    // The words of the Palette Build box and the Builds panel (the MPC's screen thread).
    bool formatPalette(int index, std::string& out)
    {
        if (core_ == nullptr) return false;
        const palette::Config& pc = *core_->cfg;
        char buf[160];
        if (index == P_PAL_NAME) { out = pc.name[0] ? pc.name : "Untitled build"; return true; }
        if (index == P_PAL_WHERE)
        {
            const std::string missing = lib_.Missing();
            if (!missing.empty())
                out = "THIS PROJECT'S BUILD \"" + missing + "\" IS NOT ON THE MPC'S DRIVES";
            else
            {
                const palette::BuildEntry e = lib_.EntryFor(&pc);
                out = e.path.empty() ? e.where : e.where + "  \xC2\xB7  PLAITS PALETTE / " + e.file;
            }
            return true;
        }
        if (index == P_PAL_NSLOTS) { std::snprintf(buf, sizeof buf, "%d", pc.n_slots); out = buf; return true; }
        if (index == P_PAL_TABLES) { std::snprintf(buf, sizeof buf, "%d", pc.n_tables); out = buf; return true; }
        if (index == P_PAL_SOURCE)
        {
            if (pc.unknown) std::snprintf(buf, sizeof buf, "%d SLOT%s SILENT", pc.unknown, pc.unknown == 1 ? "" : "S");
            else std::snprintf(buf, sizeof buf, "ALL ENGINES IN MATES");
            out = buf;
            return true;
        }
        if (index == P_PAL_COUNT)
        {
            const int n = lib_.Count();
            std::snprintf(buf, sizeof buf, "%d FOUND", n);
            out = buf;
            return true;
        }
        if (index >= P_PAL_ROW1 && index <= P_PAL_ROW8)
        {
            const std::vector<palette::BuildEntry> list = lib_.List();
            const size_t r = (size_t)(index - P_PAL_ROW1);
            if (r >= list.size()) { out.clear(); return true; }
            out = list[r].name;
            // Two builds by one name (a copy, or a build saved under a new file name): say which.
            for (size_t j = 0; j < list.size(); ++j)
                if (j != r && list[j].name == list[r].name)
                {
                    std::string f = list[r].file;
                    const std::string ext = ".plaits-palette.json";
                    if (f.size() > ext.size()) f = f.substr(0, f.size() - ext.size());
                    out += list[r].path.empty() ? "  (built in)" : "  (" + f + ")";
                    break;
                }
            return true;
        }
        if (index >= P_PAL_DET1 && index <= P_PAL_DET8)
        {
            const std::vector<palette::BuildEntry> list = lib_.List();
            const size_t r = (size_t)(index - P_PAL_DET1);
            if (r >= list.size()) { out.clear(); return true; }
            const palette::BuildEntry& e = list[r];
            std::string when;
            if (e.mtime > 0)
            {
                time_t t = (time_t)e.mtime;
                struct tm tmv;
                localtime_r(&t, &tmv);
                char d[32];
                std::strftime(d, sizeof d, "%d %b %H:%M", &tmv);
                when = "  \xC2\xB7  SAVED " + upper(d);
            }
            std::string engines;
            if (e.unknown) { std::snprintf(buf, sizeof buf, "  \xC2\xB7  %d SILENT", e.unknown); engines = buf; }
            std::snprintf(buf, sizeof buf, "%s  \xC2\xB7  %d SLOTS  \xC2\xB7  %d TABLE%s", e.where.c_str(), e.n_slots,
                          e.n_tables, e.n_tables == 1 ? "" : "S");
            out = std::string(buf) + engines + when;
            return true;
        }
        return false;
    }

    // Mates' own folder on the MPC ("<drive>/VST2 Plugins/ModConcepts - VST - Mates"),
    // from where this library was loaded: .../VST/mates-arm64.so.
    static std::string pluginFolder()
    {
        Dl_info info;
        if (!dladdr(reinterpret_cast<void*>(&Mates::pluginFolder), &info) || info.dli_fname == nullptr)
            return std::string();
        std::string so = info.dli_fname;
        size_t slash = so.rfind('/');
        if (slash == std::string::npos) return std::string();
        std::string dir = so.substr(0, slash);
        slash = dir.rfind('/');
        return slash == std::string::npos ? std::string() : dir.substr(0, slash);
    }

    // A slot by its bank and place, as the module shows them (G1-G8, R1-R8, A1-A8, B1-B8),
    // and the engine the build put there.
    void formatSlot(int slot, std::string& out)
    {
        const palette::Config& pc = core_ != nullptr ? *core_->cfg : palette::builtin();
        static const char kBank[4] = {'G', 'R', 'A', 'B'};
        char buf[64];
        if (slot < 0) slot = 0;
        if (slot >= palette::RINGS_SLOT)
        {
            // Mates' Rings bank: M1-M6
            const int k = std::min(slot - palette::RINGS_SLOT, palette::RINGS_COUNT - 1);
            std::snprintf(buf, sizeof(buf), "M%d %s", k + 1, palette::ENGINE_INFO[palette::E_RINGS_MODAL + k].name);
            out = buf;
            return;
        }
        if (pc.n_slots > 0 && slot >= pc.n_slots) slot = pc.n_slots - 1;
        const int id = pc.n_slots ? pc.slot[slot] : 0;
        const char* name = id ? palette::ENGINE_INFO[id].name : (pc.n_slots ? pc.slot_id[slot] : "Empty");
        if (id >= palette::E_SIX_OP_1 && id <= palette::E_SIX_OP_3 && pc.has_fm_bank[slot] && pc.fm_bank_name[slot][0])
            std::snprintf(buf, sizeof(buf), "%c%d 6-Op FM %s", kBank[(slot / 8) & 3], slot % 8 + 1, pc.fm_bank_name[slot]);
        else
            std::snprintf(buf, sizeof(buf), "%c%d %s", kBank[(slot / 8) & 3], slot % 8 + 1, name);
        out = buf;
    }

    // The rate knob: with the MPC clock, Marbles' divider of the eighth-note clock; free,
    // the speed of Marbles' own clock.
    void formatRate(float v, std::string& out)
    {
        static const int kP[9] = {1, 1, 1, 2, 1, 3, 2, 3, 4}, kQ[9] = {4, 3, 2, 3, 1, 2, 1, 1, 1};
        char buf[32];
        const int range = getInt(P_MRB_TRANGE);
        const float semis = v * 120.0f - 60.0f;
        if (getInt(P_MRB_CLOCK) == 0)
        {
            float x = 1.05f * semis / 96.0f + 0.5f;
            x = x < 0.0f ? 0.0f : x > 1.0f ? 1.0f : x;
            const int i = (int)std::lround(x * 8.0f);
            int p = kP[i], q = kQ[i];
            if (range == 0) q *= 4;
            if (range == 2) p *= 4;
            for (int g = 4; g > 1; --g) while (p % g == 0 && q % g == 0) { p /= g; q /= g; }
            if (q == 1) std::snprintf(buf, sizeof(buf), "x%d (1/8)", p);
            else if (p == 1) std::snprintf(buf, sizeof(buf), "/%d (1/8)", q);
            else std::snprintf(buf, sizeof(buf), "%d/%d (1/8)", p, q);
        }
        else
        {
            const float base = range == 2 ? 8.0f : range == 0 ? 0.5f : 2.0f;
            const float hz = base * std::pow(2.0f, semis / 12.0f);
            if (hz < 1.0f) std::snprintf(buf, sizeof(buf), "%.0f BPM", hz * 60.0f);
            else std::snprintf(buf, sizeof(buf), "%.1f Hz", hz);
        }
        out = buf;
    }

    // Projects saved before the routing matrix gave each generator one destination and
    // one depth, with the mix chosen per generator. Load those into the matrix once,
    // then clear the old depth so the old routing is not applied a second time.
    void migrateRouting()
    {
        for (int s = 0; s < 4; ++s)
            for (int d = 0; d < 5; ++d)
                if (std::fabs(get(tings::route_param(s, d))) > 1e-4f) return;
        for (int s = 0; s < 4; ++s)
        {
            const int depthIndex = P_S1_DEPTH + s * 2;
            const float depth = get(depthIndex);
            if (std::fabs(depth) < 1e-4f) continue;
            const int dest = getInt(P_S1_DEST + s * 2);
            if (dest < 0 || dest > 4) continue;
            set(tings::route_param(s, dest), depth);
            set(tings::mix_param(dest), get(P_FREQUENCY_LOGIC + s));
            set(depthIndex, 0.0f);
            notifyHostParameterChanged(tings::route_param(s, dest));
            notifyHostParameterChanged(tings::mix_param(dest));
            notifyHostParameterChanged(depthIndex);
        }
    }

    tings::Core* core_ = nullptr;
    palette::Library lib_;
    int pendingRow_ = 0;     // the row of the build the core is fading over to
    int swapsSeen_ = 0;
    int palGen_ = -1;
    int palFlip_ = 0;
    int polySeen_ = 0;
    int polyWait_ = kPolyWait;
    int dispWait_ = 0;
    int eorHold_[4] = {};
    int eocHold_[4] = {};
    float outPeak_ = 0.0f;
    int clipHold_ = 0;
};

MPC_PLUGIN_ENTRY(Mates)
