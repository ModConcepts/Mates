// Mates' Rings engines: Rings (Mutable Instruments' resonator, Emilie Gillet, MIT) as six
// engines for MOSC's Rings bank, one per Rings model. Harmonics is Rings' STRUCTURE (and,
// in Quantized, the chord), Timbre its BRIGHTNESS, Morph its DAMPING and Twist its POSITION.
// Each note strums it with Rings' internal exciter. OUT is the sum of Rings' ODD and EVEN
// outputs and AUX their difference, so in stereo the two pickups spread left and right.
//
// The Rings code is Tings' copy (src/rings), which runs at 44.1 kHz in 16-sample blocks.
// Here it runs inside a Plaits voice, at Plaits' rate in 12-sample blocks, so the note is
// lowered to keep it in tune; Rings' times (decays, reverb) run about 8% faster than on the
// module.
#ifndef MATES_PALETTE_RINGS_H
#define MATES_PALETTE_RINGS_H

#include "plaits/dsp/engine/engine.h"
#include "rings/dsp/part.h"

namespace palette {

class RingsEngine : public plaits::Engine {
 public:
  RingsEngine() : model_(0), applied_model_(-1) { }
  enum { kReverbWords = 32768 };
  virtual void Init(stmlib::BufferAllocator* allocator);
  virtual void Reset();
  virtual void LoadUserData(const uint8_t* user_data) { }
  virtual void Render(const plaits::EngineParameters& p, float* out, float* aux, size_t size,
                      bool* already_enveloped);
  // The Rings model (rings::ResonatorModel, 0-5); takes effect at the next Render.
  inline void set_model(int model) { model_ = model; }
  // How many Mates voices play at once (1, 2 or 4): with more, each Rings uses fewer modes,
  // as Rings itself does when it plays polyphonically.
  inline void set_voices(int voices) {
    part_.set_mode_limit(voices >= 4 ? 12 : (voices >= 2 ? 28 : 60));
  }

 private:
  rings::Part part_;
  uint16_t reverb_[kReverbWords];
  int model_;
  int applied_model_;
};

}  // namespace palette

#endif
