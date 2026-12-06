// Mates' versions of the Plaits Palette engines that are not stock Plaits.
//
// Palette (Rubato Audio) adds Braids-derived, Rubato and community engines to Plaits. Their
// code is not part of Mates: these are Mates' own engines, written from Palette's field
// guide (what each knob does, what OUT and AUX carry, how TRIG acts), on Plaits' Engine
// interface, at Plaits' rate and block size. They follow the guide's descriptions; they are
// not sample-for-sample copies of Palette's.
//
// Every engine reads HARMONICS, TIMBRE, MORPH and TWIST (EngineParameters::twist, 0.5 at
// noon) and, when the build gives it stereo, renders left into OUT and right into AUX.
#ifndef MATES_PALETTE_ENGINES_H
#define MATES_PALETTE_ENGINES_H

#include "plaits/dsp/chords/chord_bank.h"
#include "plaits/dsp/engine/engine.h"

#include "stmlib/dsp/filter.h"

namespace palette {

using plaits::EngineParameters;
using plaits::kMaxBlockSize;

// A naive waveform made alias-free at its jumps (polyBLEP). Each Render() writes one
// sample late: the correction for a jump needs the sample after it.
struct Blep {
  float this_s, next_s;
  void Init() { this_s = next_s = 0.0f; }
  // A jump of height h, t (0..1) of a sample after the sample boundary.
  inline void Jump(float t, float h) {
    this_s += h * (0.5f * t * t);
    const float u = 1.0f - t;
    next_s -= h * (0.5f * u * u);
  }
  inline float Step() {   // call once per sample, before Jump()s and Add()
    this_s = next_s;
    next_s = 0.0f;
    return 0.0f;
  }
  inline void Add(float v) { next_s += v; }
  inline float Out() const { return this_s; }
};

class CSawEngine : public plaits::Engine {
 public:
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  float phase_;
  Blep main_, alt_, pulse_;
  stmlib::DCBlocker dc_[2];
};

class SubOscEngine : public plaits::Engine {
 public:
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  float phase_, sub_phase_;
  Blep main_, sub_;
};

class SawCombEngine : public plaits::Engine {
 public:
  enum { kDelaySize = 8192 };
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  float phase_;
  Blep exciter_;
  float delay_[kDelaySize];
  int write_;
  float lp_[2];
  float delay_lp_;
  stmlib::DCBlocker dc_[2];
};

class WaveScanEngine : public plaits::Engine {
 public:
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  float phase_;
  float scan_lp_, shape_lp_;
  float lp_[2];
};

class FoldEngine : public plaits::Engine {
 public:
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  float phase_;
  stmlib::DCBlocker dc_[2];
};

class AcidEngine : public plaits::Engine {
 public:
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  struct Ladder {
    float s[4];
    void Init() { s[0] = s[1] = s[2] = s[3] = 0.0f; }
    float Process(float in, float g, float k);
  };
  float phase_;
  Blep saw_, pulse_;
  Ladder ladder_[2];
  float cutoff_lp_;
};

class SupersawEngine : public plaits::Engine {
 public:
  enum { kStack = 3, kVoices = 4 };
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
  inline void set_chord_table(const ChordTable* t) { chords_.set_table(t); }
 private:
  plaits::ChordBank chords_;
  float phase_[kVoices * kStack];
  Blep saw_[kVoices * kStack];
  float morph_lp_;
};

class WaveParaphonicEngine : public plaits::Engine {
 public:
  enum { kVoices = 4 };
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
  inline void set_chord_table(const ChordTable* t) { chords_.set_table(t); }
  inline void set_config(const Config* c) { config_ = c; }
 private:
  const Config* config_;
  plaits::ChordBank chords_;
  float phase_[kVoices];
  float lp_[kVoices];
  float diff_prev_[kVoices];
  float diff_lp_[kVoices];
  float timbre_lp_, morph_lp_;
};

class HelixEngine : public plaits::Engine {
 public:
  enum { kNotes = 4, kOctaves = 7 };
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
  inline void set_chord_table(const ChordTable* t) { chords_.set_table(t); }
 private:
  plaits::ChordBank chords_;
  float phase_[kNotes * kOctaves];
  float shift_;
  stmlib::DCBlocker dc_[2];
};

class VowelFofEngine : public plaits::Engine {
 public:
  enum { kFormants = 5 };
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  float phase_;
  Blep pulse_;
  stmlib::Svf formant_[kFormants];
  stmlib::Svf coloration_;
  float tilt_lp_;
};

class RingModEngine : public plaits::Engine {
 public:
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  float phase_[3];
};

class SawSquareEngine : public plaits::Engine {
 public:
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  float phase_;
  Blep saw_, square_;
};

class NoiseBankEngine : public plaits::Engine {
 public:
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
 private:
  stmlib::Svf filter_[2];
  float clock_phase_;
  int step_;
  float level_[2];
  uint32_t seed_[2];
  uint32_t rng_;
  float sequence_[2][32];
  float lp_[2];
};

}  // namespace palette

#endif
