// Mates' Rings engines. See palette_rings.h.
#include "palette/palette_rings.h"

#include <math.h>
#include <string.h>

#include <algorithm>

namespace palette {

// 12 * log2(47872.34 / 44100): Rings' tables assume 44.1 kHz.
static const float kRingsTuning = 1.4223f;
// Levels the six models against each other and against Plaits' engines.
static const float kGain[6] = { 1.6f, 0.75f, 2.2f, 0.8f, 3.0f, 4.8f };

void RingsEngine::Init(stmlib::BufferAllocator* allocator) {
  Reset();   // (the model is set by the voice, set_model)
}

void RingsEngine::Reset() {
  memset(reverb_, 0, sizeof reverb_);
  part_.Init(reverb_);
  part_.set_polyphony(1);
  applied_model_ = -1;
}

void RingsEngine::Render(const plaits::EngineParameters& p, float* out, float* aux, size_t size,
                         bool* already_enveloped) {
  if (model_ != applied_model_) {
    part_.set_model((rings::ResonatorModel)std::min(std::max(model_, 0), 5));
    applied_model_ = model_;
  }
  const bool strum = (p.trigger & plaits::TRIGGER_RISING_EDGE) != 0;
  float in[rings::kMaxBlockSize];
  std::fill(&in[0], &in[rings::kMaxBlockSize], 0.0f);
  if (strum) in[0] = 0.08f + 0.22f * p.accent;   // as Tings: a click into the resonator

  rings::Patch patch;
  patch.structure = std::min(std::max(p.harmonics, 0.0f), 0.9995f);
  patch.brightness = std::min(std::max(p.timbre, 0.0f), 1.0f);
  patch.damping = std::min(std::max(p.morph, 0.0f), 1.0f);
  patch.position = std::min(std::max(p.twist, 0.0f), 1.0f);

  rings::PerformanceState perf;
  memset(&perf, 0, sizeof perf);
  perf.strum = strum;
  perf.internal_exciter = true;
  perf.internal_strum = false;
  perf.internal_note = false;
  perf.tonic = 0.0f;
  perf.note = p.note - kRingsTuning;
  perf.fm = 0.0f;
  perf.chord = std::min(std::max((int)lroundf(p.harmonics * 10.0f), 0), 10);   // Quantized: STRUCTURE picks the chord

  float odd[rings::kMaxBlockSize], even[rings::kMaxBlockSize];
  for (size_t done = 0; done < size;) {
    const size_t n = std::min(size - done, (size_t)rings::kMaxBlockSize);
    part_.Process(perf, patch, in, odd, even, n);
    perf.strum = false;
    in[0] = 0.0f;
    // Rings' two outputs (odd and even harmonics, or two pickups) as a pair: their sum and
    // their difference. A model whose even output is quiet (Modal with Position at noon)
    // then still sounds on both sides.
    const float g = kGain[applied_model_];
    for (size_t i = 0; i < n; ++i) {
      out[done + i] = g * (odd[i] + 0.7f * even[i]);
      aux[done + i] = g * (odd[i] - 0.7f * even[i]);
    }
    done += n;
  }
  *already_enveloped = true;   // Rings' own decay is the envelope
}

}  // namespace palette
