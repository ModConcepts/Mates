/* MRBLES: Mutable Instruments Marbles' random engine, playing Tings.
 *
 * The generators are Marbles' own (src/marbles, MIT, by Emilie Gillet; see VENDORED.md),
 * used unchanged: the t generator makes the triggers, the X generator the pitch, both with
 * deja vu, and the quantiser snaps the pitch to a scale. This file only connects them to
 * Tings, the way marbles.cc connects them to the module's jacks:
 *   - one trigger output, t1, plays Tings' notes; the master clock marks the steps;
 *   - one CV output, X1 (clocked by t1, as on the module), is the pitch, in 1 V per octave
 *     above the root, which is the last MIDI note played;
 *   - the clock is either Marbles' own, or eighth notes from the MPC's transport, which the
 *     rate knob then divides or multiplies, as with Marbles' external clock input.
 * kScales and kLoopLength are copied from Marbles' settings.cc and marbles.cc (MIT). */
#ifndef TINGS_MARBLES_H
#define TINGS_MARBLES_H

#include "marbles/random/random_generator.h"
#include "marbles/random/random_stream.h"
#include "marbles/random/t_generator.h"
#include "marbles/random/x_y_generator.h"
#include "stmlib/dsp/hysteresis_quantizer.h"
#include "stmlib/utils/gate_flags.h"

namespace tings {
namespace mrb {

/* Marbles' six preset scales, from settings.cc: major, minor, pentatonic, pelog,
 * raag Bhairav that, raag Shri. */
const marbles::Scale kScales[6] = {
  // C major
  {
    1.0f,
    12,
    {
      { 0.0000f, 255 },  // C
      { 0.0833f, 16 },   // C#
      { 0.1667f, 96 },   // D
      { 0.2500f, 24 },   // D#
      { 0.3333f, 128 },  // E
      { 0.4167f, 64 },   // F
      { 0.5000f, 8 },    // F#
      { 0.5833f, 192 },  // G
      { 0.6667f, 16 },   // G#
      { 0.7500f, 96 },   // A
      { 0.8333f, 24 },   // A#
      { 0.9167f, 128 },  // B
    }
  },
  
  // C minor
  {
    1.0f,
    12,
    {
      { 0.0000f, 255 },  // C
      { 0.0833f, 16 },   // C#
      { 0.1667f, 96 },   // D
      { 0.2500f, 128 },  // Eb
      { 0.3333f, 8 },    // E
      { 0.4167f, 64 },   // F
      { 0.5000f, 4 },    // F#
      { 0.5833f, 192 },  // G
      { 0.6667f, 96 },   // G#
      { 0.7500f, 16 },   // A
      { 0.8333f, 128 },  // Bb
      { 0.9167f, 16 },   // B
    }
  },
  
  // Pentatonic
  {
    1.0f,
    12,
    {
      { 0.0000f, 255 },  // C
      { 0.0833f, 4 },    // C#
      { 0.1667f, 96 },   // D
      { 0.2500f, 4 },    // Eb
      { 0.3333f, 4 },    // E
      { 0.4167f, 140 },  // F
      { 0.5000f, 4 },    // F#
      { 0.5833f, 192 },  // G
      { 0.6667f, 4 },    // G#
      { 0.7500f, 96 },   // A
      { 0.8333f, 4 },    // Bb
      { 0.9167f, 4 },    // B
    }
  },
  
  // Pelog
  {
    1.0f,
    7,
    {
      { 0.0000f, 255 },  // C
      { 0.1275f, 128 },  // Db+
      { 0.2625f, 32 },  // Eb-
      { 0.4600f, 8 },    // F#-
      { 0.5883f, 192 },  // G
      { 0.7067f, 64 },  // Ab
      { 0.8817f, 16 },    // Bb+
    }
  },
  
  // Raag Bhairav That
  {
    1.0f,
    12,
    {
      { 0.0000f, 255 }, // ** Sa
      { 0.0752f, 128 }, // ** Komal Re
      { 0.1699f, 4 },   //    Re
      { 0.2630f, 4 },   //    Komal Ga
      { 0.3219f, 128 }, // ** Ga
      { 0.4150f, 64 },  // ** Ma
      { 0.4918f, 4 },   //    Tivre Ma
      { 0.5850f, 192 }, // ** Pa
      { 0.6601f, 64 },  // ** Komal Dha
      { 0.7549f, 4 },   //    Dha
      { 0.8479f, 4 },   //    Komal Ni
      { 0.9069f, 64 },  // ** Ni
    }
  },
  
  // Raag Shri
  {
    1.0f,
    12,
    {
      { 0.0000f, 255 }, // ** Sa
      { 0.0752f, 4 },   //    Komal Re
      { 0.1699f, 128 }, // ** Re
      { 0.2630f, 64 },  // ** Komal Ga
      { 0.3219f, 4 },   //    Ga
      { 0.4150f, 128 }, // ** Ma
      { 0.4918f, 4 },   //    Tivre Ma
      { 0.5850f, 192 }, // ** Pa
      { 0.6601f, 4 },   //    Komal Dha
      { 0.7549f, 64 },  // ** Dha
      { 0.8479f, 128 }, // ** Komal Ni
      { 0.9069f, 4 },   //    Ni
    }
  },
};


/* Deja vu loop lengths across the LENGTH knob, from marbles.cc. */
const int kLoopLength[] = {
  1,
  2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2,
  3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3,
  4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4,
  5, 5, 5, 5,
  6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
  7, 7,
  8, 8, 8, 8, 8, 8, 8, 8, 8,
  10, 10, 10,
  12, 12, 12, 12, 12, 12, 12,
  14, 14,
  16
};
const int kNumLoopLengths = sizeof(kLoopLength) / sizeof(int);

/* The page's trigger modes, in button order, as Marbles models. With one trigger output
 * Marbles' complementary and independent coin tosses are the same thing: one button. */
const marbles::TGeneratorModel kTModel[6] = {
    marbles::T_GENERATOR_MODEL_COMPLEMENTARY_BERNOULLI, marbles::T_GENERATOR_MODEL_CLUSTERS,
    marbles::T_GENERATOR_MODEL_DRUMS, marbles::T_GENERATOR_MODEL_DIVIDER,
    marbles::T_GENERATOR_MODEL_THREE_STATES, marbles::T_GENERATOR_MODEL_MARKOV};

/* The deja vu knob as marbles.cc reads it: a dead band at noon, where the loop locks. */
inline float deja_vu_curve(float d) {
    if (d < 0.47f) return d * 1.06382978723f;
    if (d > 0.53f) return 0.5f + (d - 0.53f) * 1.06382978723f;
    return 0.5f;
}

struct Settings {
    int clock_mpc;      /* 1: eighth notes from the MPC transport (when it runs) */
    int t_model;        /* 0..5, page order */
    int t_range;        /* 0 /4, 1 x1, 2 x4 */
    float rate;         /* 0..1 knob */
    float t_bias, jitter, gate;
    float spread, x_bias, steps;
    int x_range;        /* octaves, 1-10: 0 V up to +n V, past 5 reaching below 0 V (10 is Marbles' +/-5 V) */
    int scale;          /* 0..5 */
    float deja_vu, length;
    int dv_t, dv_x;     /* deja vu on for the t / X section */
};

enum { kMaxBlock = 32 };

class Engine {
public:
    void init(float sr) {
        rng_.Init(1);
        stream_.Init(&rng_);
        t_.Init(&stream_, sr);
        xy_.Init(&stream_, sr);
        for (int i = 0; i < 6; i++) xy_.LoadScale(i, kScales[i]);
        length_q_.Init(kNumLoopLengths, 0.25f, false);
        prev_clock_ = stmlib::GATE_FLAG_LOW;
        last_master_ = 1.f;
        length_ = 1;
    }

    /* Run n samples (n <= kMaxBlock). ppq0: song position at the first sample, in quarter
     * notes, or < 0 without a running transport; ppq_step: quarter notes per sample.
     * gate[k][i]: trigger outputs t1, t2, t3; volts[k][i]: CV outputs X1, X2, X3 (X1 steps
     * on t1, X2 on t2, X3 on t3, as on the module); step[i]: a new step starts here.
     * As on the module, t2 is the master clock (high for the first half of each step). */
    template <int N>
    void process(const Settings &s, double ppq0, double ppq_step, int n,
                 bool (&gate)[3][N], float (&volts)[3][N], bool *step) {
        float dv = deja_vu_curve(s.deja_vu);
        length_ = length_q_.Lookup(kLoopLength, s.length);
        t_.set_model(kTModel[s.t_model < 0 ? 0 : s.t_model > 5 ? 5 : s.t_model]);
        t_.set_range(marbles::TGeneratorRange(s.t_range));
        t_.set_rate(s.rate * 120.f - 60.f);  /* the rate pot's -60..+60 semitones */
        t_.set_bias(s.t_bias);
        t_.set_jitter(s.jitter);
        t_.set_deja_vu(s.dv_t ? dv : 0.f);
        t_.set_length(length_);
        t_.set_pulse_width_mean(s.gate);
        t_.set_pulse_width_std(0.f);

        bool external = s.clock_mpc && ppq0 >= 0.0;
        for (int i = 0; i < n; i++) {
            bool high = false;
            if (external) {
                double eighths = (ppq0 + ppq_step * i) * 2.0;
                high = (eighths - floor(eighths)) < 0.5;
            }
            clock_[i] = stmlib::ExtractGateFlags(prev_clock_, high);
            prev_clock_ = clock_[i];
        }
        marbles::Ramps ramps;
        ramps.master = ramp_[0];
        ramps.external = ramp_[1];
        ramps.slave[0] = ramp_[2];
        ramps.slave[1] = ramp_[3];
        t_.Process(external, clock_, ramps, gates_, (size_t)n);

        marbles::GroupSettings x, y;
        x.control_mode = marbles::CONTROL_MODE_IDENTICAL;
        x.voltage_range = marbles::VOLTAGE_RANGE_FULL;
        x.range_octaves = (float)s.x_range;
        x.register_mode = false;
        x.register_value = 0.f;
        x.spread = s.spread;
        x.bias = s.x_bias;
        x.steps = s.steps;
        x.deja_vu = s.dv_x ? dv : 0.f;
        x.scale_index = s.scale;
        x.length = length_;
        x.ratio.p = 1;
        x.ratio.q = 1;
        y = x;
        y.voltage_range = marbles::VOLTAGE_RANGE_FULL;
        y.range_octaves = 0.f;
        y.spread = 0.5f;
        y.bias = 0.5f;
        y.steps = 0.5f;
        y.deja_vu = 0.f;
        y.length = 1;
        xy_.Process(marbles::CLOCK_SOURCE_INTERNAL_T1_T2_T3, x, y, clock_, ramps, volts_, (size_t)n);

        for (int i = 0; i < n; i++) {
            float m = ramps.master[i];
            gate[0][i] = gates_[2 * i];         /* t1 */
            gate[1][i] = m < 0.5f;              /* t2: marbles.cc, ramps.master < 0.5 */
            gate[2][i] = gates_[2 * i + 1];     /* t3 */
            for (int k = 0; k < 3; k++) volts[k][i] = volts_[4 * i + k];   /* X1-X3 */
            step[i] = m < last_master_;         /* the master ramp wrapped: a new step */
            last_master_ = m;
        }
    }

    int length() const { return length_; }

private:
    marbles::RandomGenerator rng_;
    marbles::RandomStream stream_;
    marbles::TGenerator t_;
    marbles::XYGenerator xy_;
    stmlib::HysteresisQuantizer2 length_q_;
    stmlib::GateFlags clock_[kMaxBlock];
    stmlib::GateFlags prev_clock_;
    float ramp_[4][kMaxBlock];
    bool gates_[2 * kMaxBlock];
    float volts_[4 * kMaxBlock];
    float last_master_;
    int length_;
};

}  // namespace mrb
}  // namespace tings

#endif
