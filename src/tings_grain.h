/* GRAIN: Mutable Instruments Beads' granular processor, without its reverb.
 *
 * This is beads::Processor (beads/dsp/processor.{h,cc}, Emilie Gillet, MIT) cut down
 * for Tings: the four quality modes, the grain trigger generator, the delay mode at
 * SIZE fully clockwise, the dry/wet law and the dirty tape wow and flutter are Beads'
 * own, line for line. What is left out is what Tings already has after GRAIN: the
 * limiter before the reverb, the reverb itself and the output limiter, so one Beads
 * reverb (the REVERB knob on RES and on GRAIN) serves both.
 *
 * Changes from the module, for a plugin running at a fixed host rate:
 *  - Beads re-clocks its codec per quality (48 / 32 / 24 kHz). Here the host rate is
 *    fixed, so the digital and vintage qualities run at the host rate and the two tape
 *    qualities run at half of it through Beads' own 2:1 resampler (the module's
 *    non-ENABLE_HARDWARE_24K path).
 *  - The four buffers Beads keeps in its RAM banks are allocated on the heap.
 *  - Beads' input gain control (gain_control.cc) is left out: Tings' own level goes in, and
 *    the output is lifted by 4/3 so that fully dry is unity gain (Beads mixes dry at 0.75). */
#ifndef TINGS_GRAIN_H
#define TINGS_GRAIN_H

#include <algorithm>
#include <new>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "stmlib/stmlib.h"
#include "stmlib/dsp/dsp.h"
#include "stmlib/dsp/parameter_interpolator.h"
#include "stmlib/utils/gate_flags.h"
#include "beads/dsp/granular_processor.h"
#include "beads/dsp/trigger_generator.h"
#include "beads/dsp/delay_controller.h"
#include "beads/dsp/fx/wow_and_flutter.h"
#include "beads/dsp/mu_law.h"

namespace tings {

/* (512 + 256) * 1000 bytes, as on the module: 4 s of 16-bit stereo at 48 kHz. */
constexpr size_t GRAIN_BUFFER_BITS = 768 * 1000 * 8;
constexpr size_t GRAIN_BANK_A = 512 * 1024, GRAIN_BANK_B = 256 * 1024;

class Grain {
 public:
  enum Media { DIRTY_TAPE, CLEAN_TAPE, VINTAGE_DIGITAL, DIGITAL };
  /* Seed: what fires grains. NOTE: grains while a note is held. CLOCK: the MPC's
   * eighth notes into Beads' clocked (seed locked + gate input) mode. LATCHED: the
   * seed button latched, grains all the time. */
  enum Seed { SEED_NOTE, SEED_CLOCK, SEED_LATCHED };

  bool Allocate() {
    bank_a_ = (uint8_t *)calloc(GRAIN_BANK_A, 1);
    bank_b_ = (uint8_t *)calloc(GRAIN_BANK_B, 1);
    return bank_a_ && bank_b_;
  }
  void Free() {
    free(bank_a_);
    free(bank_b_);
    bank_a_ = bank_b_ = NULL;
  }

  void Init(float sr) {
    sr_ = sr;
    memset(bank_a_, 0, GRAIN_BANK_A);
    memset(bank_b_, 0, GRAIN_BANK_B);
    uint8_t *buffers[3] = {bank_a_, bank_a_ + 256 * 1024, bank_b_};
    digital_.Init(sr, buffers);
    vintage_.Init(sr, buffers);
    clean_tape_.Init(sr * 0.5f, buffers);
    dirty_tape_.Init(sr * 0.5f, buffers);
    wow_and_flutter_.Init(sr);
    wow_and_flutter_.set_lp(0.6f);
    dry_ = wet_ = 0.0f;
    delay_mode_transition_ = -kTransition;
    fresh_ = true;
    media_ = -1;
    Configure(CLEAN_TAPE);
  }

  void Configure(int media) {
    if (media == media_) return;
    media_ = media;
    int max_delay = 0;
    switch (media_) {
      case DIGITAL: digital_.Reset(); max_delay = digital_.max_delay_times_ratio(); break;
      case VINTAGE_DIGITAL: vintage_.Reset(); max_delay = vintage_.max_delay_times_ratio(); break;
      case CLEAN_TAPE: clean_tape_.Reset(); max_delay = clean_tape_.max_delay_times_ratio(); break;
      default: dirty_tape_.Reset(); max_delay = dirty_tape_.max_delay_times_ratio(); break;
    }
    trigger_generator_.Init(sr_);
    delay_controller_.Init(sr_, max_delay * 2);  /* stereo, mono_ false */
  }

  int media() const { return media_; }
  /* How long the buffer holds, in seconds, at this quality. */
  float buffer_seconds() const {
    static const float bits[4] = {8.f, 12.f, 12.f, 16.f};
    static const float ratio[4] = {2.f, 2.f, 1.f, 1.f};
    return (float)GRAIN_BUFFER_BITS / (bits[media_] * 2.f) * ratio[media_] / sr_;
  }

  /* One block. gate: the seed gate for SEED_NOTE / SEED_CLOCK, one per frame. */
  void Process(int seed, const bool *gate, bool freeze, float density,
               const beads::Parameters &prm, float feedback, float dry_wet,
               beads::FloatFrame *io, size_t size) {
    if (fresh_) {
      /* The first block after Init: start in the mode SIZE asks for, instead of Beads'
       * 1.5 s cross-fade from grain mode (a new instance with SIZE fully clockwise is a
       * delay from its first note). */
      delay_mode_transition_ = prm.size.base > 0.99f ? kTransition : -kTransition;
      fresh_ = false;
    }
    const float delay_mode = delay_mode_transition_ > 0.0f;
    const float threshold = delay_mode ? 0.98f : 0.99f;
    const float direction = prm.size.base > threshold ? 1.0f : -1.0f;
    delay_mode_transition_ += direction * float(size) / sr_;
    CONSTRAIN(delay_mode_transition_, -kTransition, kTransition);

    beads::SeedButtonState button = seed == SEED_NOTE ? beads::SEED_BUTTON_STATE_OFF
                                                      : beads::SEED_BUTTON_STATE_LOCKED;
    stmlib::GateFlags flags[kMaxBlock];
    for (size_t i = 0; i < size; ++i)
      flags[i] = gate_prev_ = stmlib::ExtractGateFlags(gate_prev_, seed != SEED_LATCHED && gate[i]);
    const stmlib::GateFlags *seed_input = seed == SEED_LATCHED ? NULL : flags;
    bool frz[kMaxBlock];
    for (size_t i = 0; i < size; ++i) frz[i] = freeze;

    beads::TriggerGenerator::Output triggers_buffer[kMaxBlock];
    beads::DelayController::Output taps_buffer[kMaxBlock];
    beads::TriggerGenerator::Output *triggers = triggers_buffer;
    beads::DelayController::Output *taps = taps_buffer;
    beads::RandomizedParameter no_cv_time = prm.time, no_cv_shape = prm.shape;
    if (delay_mode) {
      triggers = NULL;
      delay_controller_.Render(button, seed_input, frz, density, 0.f, 0.f, no_cv_time, no_cv_shape, taps, size);
    } else {
      taps = NULL;
      trigger_generator_.Render(button, seed_input, density, 0.f, 0.f, triggers, size);
    }

    beads::FloatFrame in[kMaxBlock], dry[kMaxBlock];
    std::copy(&io[0], &io[size], &in[0]);
    switch (media_) {
      case DIGITAL:
        digital_.Process(triggers, taps, frz, prm, feedback, false, in, io, size);
        std::copy(&in[0], &in[size], &dry[0]);
        break;
      case VINTAGE_DIGITAL:
        vintage_.Process(triggers, taps, frz, prm, feedback, false, in, io, size);
        for (size_t i = 0; i < size; ++i) {
          dry[i].l = static_cast<int32_t>(in[i].l * 4096.0f) / 4096.0f;
          dry[i].r = static_cast<int32_t>(in[i].r * 4096.0f) / 4096.0f;
        }
        break;
      case CLEAN_TAPE:
        clean_tape_.Process(triggers, taps, frz, prm, feedback, false, in, io, size);
        std::copy(&in[0], &in[size], &dry[0]);
        break;
      default:
        dirty_tape_.Process(triggers, taps, frz, prm, feedback, false, in, io, size);
        for (size_t i = 0; i < size; ++i) {
          dry[i].l = beads::MuLaw2Lin(beads::Lin2MuLaw(stmlib::Clip16(static_cast<int32_t>(in[i].l * 32768.0f))));
          dry[i].r = beads::MuLaw2Lin(beads::Lin2MuLaw(stmlib::Clip16(static_cast<int32_t>(in[i].r * 32768.0f))));
        }
        break;
    }

    const float wet_fade = stmlib::SmoothStep(std::min(1.0f, fabsf(delay_mode_transition_) / kFade));
    const float dry_gain = (1.0f - dry_wet) * (1.0f + dry_wet) * 0.75f;
    const float wet_gain = dry_wet * (2.0f - dry_wet) * 1.5f * wet_fade;
    stmlib::ParameterInterpolator dry_mod(&dry_, dry_gain, size);
    stmlib::ParameterInterpolator wet_mod(&wet_, wet_gain, size);
    /* Beads' 0.75 dry post-gain is undone (x 4/3), so GRAIN at fully dry is unity gain
     * in Tings, and dense grains sit near the dry level. */
    for (size_t i = 0; i < size; ++i)
      io[i] = (dry_mod.Next() * dry[i] + wet_mod.Next() * io[i]) * (4.0f / 3.0f);
    if (media_ == DIRTY_TAPE) wow_and_flutter_.Process(io, size);
  }

  static constexpr size_t kMaxBlock = 16;

 private:
  static constexpr float kTransition = 1.5f;  /* seconds, Beads' kDelayModeTransitionTime */
  static constexpr float kFade = 0.75f;       /* Beads' kDelayModeFadeTime */

  beads::GranularProcessor<beads::RESOLUTION_16_BIT, GRAIN_BUFFER_BITS / (16 * 2), 1> digital_;
  beads::GranularProcessor<beads::RESOLUTION_12_BIT, GRAIN_BUFFER_BITS / (12 * 2), 1> vintage_;
  beads::GranularProcessor<beads::RESOLUTION_12_BIT, GRAIN_BUFFER_BITS / (12 * 2), 2> clean_tape_;
  beads::GranularProcessor<beads::RESOLUTION_8_BIT, GRAIN_BUFFER_BITS / (8 * 2), 2> dirty_tape_;
  beads::TriggerGenerator trigger_generator_;
  beads::DelayController delay_controller_;
  beads::WowAndFlutter wow_and_flutter_;
  uint8_t *bank_a_ = NULL, *bank_b_ = NULL;
  float sr_ = 44100.f;
  int media_ = -1;
  float delay_mode_transition_ = 0.f;
  bool fresh_ = true;
  float dry_ = 0.f, wet_ = 0.f;
  stmlib::GateFlags gate_prev_ = stmlib::GATE_FLAG_LOW;
};

}  // namespace tings

#endif
