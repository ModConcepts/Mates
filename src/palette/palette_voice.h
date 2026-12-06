// Mates: one Plaits voice that plays a Plaits Palette build.
//
// It is Plaits' own Voice (plaits/dsp/voice.cc) with three differences: the engine in each
// slot comes from the build (palette_config.h) instead of the module's fixed list; it adds
// Palette's fourth control (TWIST), its stereo output and its suboscillator; and it writes
// floats rather than the module's 16-bit DAC words. Its trigger, decay envelope, low-pass
// gate and the per-engine gains and limiters are the module's.
#ifndef MATES_PALETTE_VOICE_H
#define MATES_PALETTE_VOICE_H

#include "palette/palette_config.h"
#include "palette/palette_engines.h"
#include "palette/palette_rings.h"

#include "plaits/dsp/voice.h"

namespace palette {

struct VoiceSettings {
  int slot;                 // 0..n_slots-1
  float twist;              // 0..1, 0.5 at noon
  int aux_mode;             // AUX_REGULAR, AUX_STEREO, AUX_SUB
  int sub_mode;             // 0..5: square, -1, -2 octaves; sine, -1, -2 octaves
  int table;                // the chord table
  float velocity_gain;      // 1 unless the trigger response follows velocity
  int voices;               // how many voices play (1, 2 or 4): Rings thins its modes to suit
};

class Voice {
 public:
  void Init(stmlib::BufferAllocator* allocator);
  // The build this voice plays (the built-in one until set). Changing it starts the slot's
  // engine afresh; call it from the audio thread, between blocks.
  void set_config(const Config* c);
  // Renders size (<= plaits::kMaxBlockSize) samples into out and aux.
  // In stereo they are the left and right channels.
  void Render(const plaits::Patch& patch, const plaits::Modulations& modulations,
              const VoiceSettings& settings, float* out, float* aux, size_t size);
  inline int engine() const { return engine_id_; }
  inline bool stereo() const { return stereo_; }
  // The engine Mates plays for an EngineId (NULL for none). Also used to draw the skin's
  // waveforms (design/render_waves.cpp).
  plaits::Engine* engine_for(int id);

 private:
  void post_settings(int id, bool* enveloped, float* out_gain, float* aux_gain) const;
  float ApplyModulations(float base_value, float modulation_amount, bool use_external,
                         float external, bool use_internal_envelope, float envelope,
                         float default_internal, float minimum, float maximum);

  // stock Plaits engines
  plaits::VirtualAnalogVCFEngine va_vcf_;
  plaits::PhaseDistortionEngine phase_distortion_;
  plaits::SixOpEngine six_op_;
  plaits::WaveTerrainEngine wave_terrain_;
  plaits::StringMachineEngine string_machine_;
  plaits::ChiptuneEngine chiptune_;
  plaits::VirtualAnalogEngine virtual_analog_;
  plaits::WaveshapingEngine waveshaping_;
  plaits::FMEngine fm_;
  plaits::GrainEngine grain_;
  plaits::AdditiveEngine additive_;
  plaits::WavetableEngine wavetable_;
  plaits::ChordEngine chords_;
  plaits::SpeechEngine speech_;
  plaits::SwarmEngine swarm_;
  plaits::NoiseEngine noise_;
  plaits::ParticleEngine particle_;
  plaits::StringEngine string_;
  plaits::ModalEngine modal_;
  plaits::BassDrumEngine bass_drum_;
  plaits::SnareDrumEngine snare_drum_;
  plaits::HiHatEngine hi_hat_;
  // Mates' own, after Palette's
  CSawEngine csaw_;
  SubOscEngine sub_osc_;
  SawCombEngine saw_comb_;
  WaveScanEngine wave_scan_;
  FoldEngine fold_;
  AcidEngine acid_;
  SupersawEngine supersaw_;
  WaveParaphonicEngine wave_para_;
  HelixEngine helix_;
  VowelFofEngine vowel_fof_;
  RingModEngine ring_mod_;
  SawSquareEngine saw_square_;
  NoiseBankEngine noise_bank_;
  RingsEngine rings_;   // one Rings for its six models

  const Config* config_;
  int engine_id_;
  int previous_engine_id_;
  int previous_slot_;
  bool stereo_;

  plaits::DecayEnvelope decay_envelope_;
  plaits::LPGEnvelope lpg_envelope_;
  bool trigger_state_;
  float previous_note_;
  stmlib::Limiter limiter_[2];
  plaits::LowPassGate lpg_[2];

  // the suboscillator (AUX as a sub)
  float sub_phase_;
  float sub_next_;
  float sub_level_;
};

}  // namespace palette

#endif
