// Mates' versions of Plaits Palette's non-stock engines. See palette_engines.h.
#include "palette/palette_engines.h"

#include <math.h>
#include <string.h>

#include <algorithm>

#include "braids/resources.h"
#include "palette/palette_braids_tables.h"
#include "palette/palette_config.h"
#include "plaits/dsp/oscillator/sine_oscillator.h"
#include "plaits/resources.h"
#include "stmlib/dsp/dsp.h"
#include "stmlib/dsp/units.h"
#include "stmlib/utils/random.h"

namespace palette {

using namespace stmlib;
using plaits::NoteToFrequency;
using plaits::Sine;
using plaits::TRIGGER_RISING_EDGE;

namespace {

inline float clamp01(float x) { return x < 0.0f ? 0.0f : (x > 1.0f ? 1.0f : x); }
inline float clampf(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
inline float lerp(float a, float b, float t) { return a + (b - a) * t; }

// Equal-power pan gains, scaled so the centre is 1.
inline void pan_gains(float pan, float* l, float* r) {
  const float th = (pan + 1.0f) * 0.78539816f;
  *l = cosf(th) * 1.41421356f;
  *r = sinf(th) * 1.41421356f;
}

// A triangle folder: u passes through until |u| reaches 1, then folds back, forever.
inline float tri_fold(float u) {
  float v = (u + 1.0f) * 0.25f;
  v -= floorf(v);
  return 1.0f - 4.0f * fabsf(v - 0.5f);
}

inline float frac(float x) { return x - floorf(x); }

}  // namespace

// ============================================================ CSaw (GREEN in the build)
// A sawtooth whose first part is cut away into a notch. HARMONICS: how deep the notch
// goes. TIMBRE: its width. MORPH: bends the ramp (concave, straight, convex). TWIST: tilts
// the notch's floor. AUX: a pulse of the notch's width; in stereo, a second notched saw with
// the depth mirrored and the bend offset.
struct NotchedSaw {
  float w, depth, expo, tilt;
  inline float ramp(float p) const { return 2.0f * powf(p, expo) - 1.0f; }
  inline float notch(float p) const {
    const float floor_level = -1.0f - 0.7f * depth;
    return floor_level + tilt * depth * (p / w - 0.5f);
  }
  inline float value(float p) const { return p < w ? notch(p) : ramp(p); }
  inline float wrap_jump() const { return notch(0.0f) - ramp(1.0f); }
  inline float notch_jump() const { return ramp(w) - notch(w); }
};

void CSawEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void CSawEngine::Reset() {
  phase_ = 0.0f;
  main_.Init();
  alt_.Init();
  pulse_.Init();
  dc_[0].Init(0.999f);
  dc_[1].Init(0.999f);
}

void CSawEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                        bool* already_enveloped) {
  const float f = std::min(NoteToFrequency(p.note), 0.25f);
  if (p.trigger & TRIGGER_RISING_EDGE) phase_ = 0.0f;
  NotchedSaw a, b;
  a.w = 0.02f + 0.45f * p.timbre;
  a.depth = p.harmonics;
  a.expo = exp2f(-(p.morph - 0.5f) * 3.0f);
  a.tilt = (p.twist - 0.5f) * 4.0f;
  b = a;
  b.depth = 1.0f - p.harmonics;
  b.expo = exp2f(-(clamp01(p.morph + 0.15f) - 0.5f) * 3.0f);
  const float pw = a.w;
  for (size_t i = 0; i < size; ++i) {
    main_.Step();
    alt_.Step();
    pulse_.Step();
    const float before = phase_;
    phase_ += f;
    if (phase_ >= 1.0f) {
      phase_ -= 1.0f;
      const float t = phase_ / f;
      main_.Jump(t, a.wrap_jump());
      alt_.Jump(t, b.wrap_jump());
      pulse_.Jump(t, 2.0f);
      if (phase_ >= pw) {
        const float t2 = (phase_ - pw) / f;
        main_.Jump(t2, a.notch_jump());
        alt_.Jump(t2, b.notch_jump());
        pulse_.Jump(t2, -2.0f);
      }
    } else if (before < pw && phase_ >= pw) {
      const float t = (phase_ - pw) / f;
      main_.Jump(t, a.notch_jump());
      alt_.Jump(t, b.notch_jump());
      pulse_.Jump(t, -2.0f);
    }
    main_.Add(a.value(phase_));
    alt_.Add(b.value(phase_));
    pulse_.Add(phase_ < pw ? 1.0f : -1.0f);
    out[i] = 0.55f * main_.Out();
    aux[i] = p.stereo ? 0.55f * alt_.Out() : 0.5f * pulse_.Out();
  }
  dc_[0].Process(out, size);
  dc_[1].Process(aux, size);
}

// ============================================================ Sub Osc
// A main oscillator from square to variable saw (HARMONICS) with its width on TIMBRE, and a
// square sub one octave (MORPH above noon) or two (below) down; none at noon. TWIST narrows
// the sub's pulse below noon. AUX: the sub alone.
void SubOscEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void SubOscEngine::Reset() {
  phase_ = sub_phase_ = 0.0f;
  main_.Init();
  sub_.Init();
}

void SubOscEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                          bool* already_enveloped) {
  const float f = std::min(NoteToFrequency(p.note), 0.25f);
  const float shape = p.harmonics;
  const float pw = 0.5f - 0.45f * p.timbre;            // the square closes
  const float split = 1.0f - 0.5f * p.timbre;          // the saw's ramps drive apart
  const bool two_octaves = p.morph < 0.5f;
  const float sub_level = fabsf(p.morph - 0.5f) * 2.0f;
  const float sub_ratio = two_octaves ? 0.25f : 0.5f;
  const float sub_f = f * sub_ratio;
  const float sub_pw = 0.5f - std::max(0.5f - p.twist, 0.0f) * 0.9f;
  const float sq = 1.0f - shape;
  for (size_t i = 0; i < size; ++i) {
    main_.Step();
    sub_.Step();
    const float before = phase_;
    phase_ += f;
    // the main oscillator's jumps: wrap (square +2, saw -2), the square's fall, the saw's split
    if (phase_ >= 1.0f) {
      phase_ -= 1.0f;
      main_.Jump(phase_ / f, 2.0f * sq - 2.0f * shape);
      if (phase_ >= pw) main_.Jump((phase_ - pw) / f, -2.0f * sq);
      if (split < 0.999f && phase_ >= split) main_.Jump((phase_ - split) / f, -2.0f * shape);
    } else {
      if (before < pw && phase_ >= pw) main_.Jump((phase_ - pw) / f, -2.0f * sq);
      if (split < 0.999f && before < split && phase_ >= split)
        main_.Jump((phase_ - split) / f, -2.0f * shape);
    }
    const float square = phase_ < pw ? 1.0f : -1.0f;
    const float saw = phase_ < split ? 2.0f * phase_ / split - 1.0f
                                     : 2.0f * (phase_ - split) / (1.0f - split) - 1.0f;
    main_.Add(square * sq + saw * shape);
    const float sub_before = sub_phase_;
    sub_phase_ += sub_f;
    if (sub_phase_ >= 1.0f) {
      sub_phase_ -= 1.0f;
      sub_.Jump(sub_phase_ / sub_f, 2.0f);
      if (sub_phase_ >= sub_pw) sub_.Jump((sub_phase_ - sub_pw) / sub_f, -2.0f);
    } else if (sub_before < sub_pw && sub_phase_ >= sub_pw) {
      sub_.Jump((sub_phase_ - sub_pw) / sub_f, -2.0f);
    }
    sub_.Add(sub_phase_ < sub_pw ? 1.0f : -1.0f);
    const float m = main_.Out();
    const float s = sub_.Out();
    out[i] = 0.45f * (m * (1.0f - 0.35f * sub_level) + s * sub_level);
    aux[i] = 0.45f * s;
  }
}

// ============================================================ Saw Comb
// A band-limited exciter (MORPH: saw to narrow pulse) through a comb whose pitch is TIMBRE,
// up to 64 semitones either side of the note. HARMONICS: feedback from inverted, through a
// single echo at noon, to a ringing resonance. TWIST: damps the loop below noon, brightens
// it above. AUX: a second tap a fifth below.
void SawCombEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void SawCombEngine::Reset() {
  phase_ = 0.0f;
  exciter_.Init();
  memset(delay_, 0, sizeof delay_);
  write_ = 0;
  lp_[0] = lp_[1] = 0.0f;
  delay_lp_ = 100.0f;
  dc_[0].Init(0.995f);
  dc_[1].Init(0.995f);
}

void SawCombEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                           bool* already_enveloped) {
  const float f = std::min(NoteToFrequency(p.note), 0.25f);
  const float comb_note = std::min(p.note + (p.timbre - 0.5f) * 128.0f, 128.0f);
  const float target = clampf(1.0f / NoteToFrequency(comb_note), 2.0f, kDelaySize / 1.5f - 4.0f);
  const float fb = (p.harmonics * 2.0f - 1.0f) * 0.985f;
  const float pulse = p.morph;
  const float pw = 0.5f - 0.45f * pulse;
  const float damp = p.twist < 0.5f ? lerp(0.12f, 1.0f, p.twist * 2.0f) : 1.0f;
  const float bright = p.twist > 0.5f ? (p.twist - 0.5f) * 1.6f : 0.0f;
  for (size_t i = 0; i < size; ++i) {
    // the exciter
    exciter_.Step();
    const float before = phase_;
    phase_ += f;
    if (phase_ >= 1.0f) {
      phase_ -= 1.0f;
      exciter_.Jump(phase_ / f, -2.0f * (1.0f - pulse) + 2.0f * pulse);
      if (phase_ >= pw) exciter_.Jump((phase_ - pw) / f, -2.0f * pulse);
    } else if (before < pw && phase_ >= pw) {
      exciter_.Jump((phase_ - pw) / f, -2.0f * pulse);
    }
    exciter_.Add((2.0f * phase_ - 1.0f) * (1.0f - pulse) + (phase_ < pw ? 1.0f : -1.0f) * pulse);
    const float x = exciter_.Out() * 0.6f;
    // the comb
    ONE_POLE(delay_lp_, target, 0.002f);
    float taps[2];
    const float d[2] = { delay_lp_, delay_lp_ * 1.4983f };
    for (int k = 0; k < 2; ++k) {
      float rd = (float)write_ - d[k];
      while (rd < 0.0f) rd += (float)kDelaySize;
      const int i0 = (int)rd;
      const float fr = rd - (float)i0;
      const float a = delay_[i0 & (kDelaySize - 1)];
      const float b = delay_[(i0 + 1) & (kDelaySize - 1)];
      float y = a + (b - a) * fr;
      ONE_POLE(lp_[k], y, damp);
      y = lp_[k] + (y - lp_[k]) * 0.0f;
      taps[k] = y + (y - lp_[k]) * bright;
    }
    const float y = x + fb * taps[0];
    delay_[write_] = SoftLimit(y);
    write_ = (write_ + 1) & (kDelaySize - 1);
    out[i] = 1.1f * y;
    aux[i] = 1.1f * (x + fb * taps[1]);
  }
  dc_[0].Process(out, size);
  dc_[1].Process(aux, size);
}

// ============================================================ Wave Scan
// Braids' three wavetable models in one: HARMONICS chooses the 20 banks, the 16 x 16 map or
// the wave line. TIMBRE scans (the bank, the map's X, the line); MORPH picks the bank, the
// map's Y, or the line's crush. TWIST snaps the scan to whole waves above noon and blurs it
// below. AUX: the neighbouring wave, the opposite corner, or the other end of the crush.
namespace {
inline float braids_wave(int index, float phase) {
  const uint8_t* w = braids::wt_waves + (index & 255) * 129;
  const float x = phase * 128.0f;
  const int i = (int)x;
  const float fr = x - (float)i;
  const float a = (float)w[i] - 128.0f;
  const float b = (float)w[i + 1] - 128.0f;
  return (a + (b - a) * fr) * (1.0f / 128.0f);
}

// TWIST on the scan: whole waves above noon, a blur of the neighbours below.
inline float snap(float frac_part, float twist) {
  if (twist <= 0.5f) return frac_part;
  const float k = (twist - 0.5f) * 2.0f;
  const float sharp = frac_part < 0.5f ? 0.0f : 1.0f;
  return lerp(frac_part, sharp, k);
}
}  // namespace

void WaveScanEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void WaveScanEngine::Reset() {
  phase_ = 0.0f;
  scan_lp_ = shape_lp_ = 0.0f;
  lp_[0] = lp_[1] = 0.0f;
}

void WaveScanEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                            bool* already_enveloped) {
  using namespace palette_braids;
  ONE_POLE(scan_lp_, p.timbre, 0.2f);
  ONE_POLE(shape_lp_, p.morph, 0.2f);
  const float f = std::min(NoteToFrequency(p.note), 0.24f);
  const int mode = p.harmonics < 0.333f ? 0 : (p.harmonics < 0.667f ? 1 : 2);
  const float blur = p.twist < 0.5f ? (0.5f - p.twist) * 2.0f : 0.0f;
  const float spread = p.stereo ? 0.03f : 0.0f;
  // Up to four waves and their weights, for main and for aux.
  int wv[2][4];
  float wt[2][4];
  for (int side = 0; side < 2; ++side) {
    float scan = clamp01(scan_lp_ + (side ? spread : -spread));
    for (int k = 0; k < 4; ++k) { wv[side][k] = 0; wt[side][k] = 0.0f; }
    if (mode == 0) {
      const int bank = std::min((int)(shape_lp_ * kNumWavetables), kNumWavetables - 1);
      const WavetableDefinition& d = wavetable_definitions[bank];
      float x = scan * (float)(d.num_steps - 1);
      int xi = std::min((int)x, d.num_steps - 1);
      float xf = snap(x - (float)xi, p.twist);
      wv[side][0] = d.wave_index[xi];
      wv[side][1] = d.wave_index[std::min(xi + 1, 16)];
      wv[side][2] = d.wave_index[xi > 0 ? xi - 1 : 0];
      wt[side][0] = 1.0f - xf;
      wt[side][1] = xf;
      if (!p.stereo && side == 1) {   // aux: the neighbouring wave
        wv[1][0] = wv[0][1];
        wv[1][1] = d.wave_index[std::min(xi + 2, 16)];
      }
    } else if (mode == 1) {
      float x = scan * 15.0f, y = shape_lp_ * 15.0f;
      int xi = std::min((int)x, 14), yi = std::min((int)y, 14);
      float xf = snap(x - (float)xi, p.twist), yf = snap(y - (float)yi, p.twist);
      if (!p.stereo && side == 1) {   // aux: the opposite corner of the map
        xi = 14 - xi;
        yi = 14 - yi;
      }
      wv[side][0] = braids::wt_map[xi * 16 + yi];
      wv[side][1] = braids::wt_map[(xi + 1) * 16 + yi];
      wv[side][2] = braids::wt_map[xi * 16 + yi + 1];
      wv[side][3] = braids::wt_map[(xi + 1) * 16 + yi + 1];
      wt[side][0] = (1.0f - xf) * (1.0f - yf);
      wt[side][1] = xf * (1.0f - yf);
      wt[side][2] = (1.0f - xf) * yf;
      wt[side][3] = xf * yf;
    } else {
      float x = scan * (float)(kWaveLineSize - 2);
      int xi = (int)x;
      float xf = snap(x - (float)xi, p.twist);
      wv[side][0] = wave_line[xi];
      wv[side][1] = wave_line[xi + 1];
      wt[side][0] = 1.0f - xf;
      wt[side][1] = xf;
    }
    if (blur > 0.0f && mode != 1) {   // below noon: the sum of the neighbours
      wv[side][3] = wv[side][2];
      wt[side][0] *= 1.0f - 0.5f * blur;
      wt[side][1] *= 1.0f - 0.5f * blur;
      wt[side][2] = 0.25f * blur;
      wt[side][3] = 0.25f * blur;
      wv[side][3] = wv[side][1];
    }
  }
  // The line's crush: MORPH in four zones from smooth to coarse steps of the phase.
  const float crush = mode == 2 ? shape_lp_ : 0.0f;
  const float steps = crush > 0.0f ? exp2f(7.0f - crush * 5.0f) : 0.0f;
  for (size_t i = 0; i < size; ++i) {
    float s[2] = { 0.0f, 0.0f };
    // 2x oversampling, as Braids
    for (int o = 0; o < 2; ++o) {
      phase_ += f * 0.5f;
      if (phase_ >= 1.0f) phase_ -= 1.0f;
      float ph = phase_;
      for (int side = 0; side < 2; ++side) {
        float ph_side = ph;
        if (mode == 2 && crush > 0.0f) {
          const float rough = floorf(ph * steps) / steps;
          const bool aux_side = side == 1 && !p.stereo;
          ph_side = aux_side ? lerp(rough, ph, crush) : lerp(ph, rough, crush);
        }
        float v = 0.0f;
        for (int k = 0; k < 4; ++k)
          if (wt[side][k] != 0.0f) v += wt[side][k] * braids_wave(wv[side][k], ph_side);
        s[side] += 0.5f * v;
      }
    }
    ONE_POLE(lp_[0], s[0], 0.6f);
    ONE_POLE(lp_[1], s[1], 0.6f);
    out[i] = 0.8f * lp_[0];
    aux[i] = 0.8f * lp_[1];
  }
}

// ============================================================ Fold
// Braids' two wavefolders, crossfaded: a sine folder that saturates (HARMONICS left) and a
// triangle folder that keeps folding (right). TIMBRE: how hard both are driven. MORPH: an
// offset into one half (even harmonics). TWIST: drive past the module's depth, or under it.
// AUX: the complementary crossfade; in stereo, the blend nudged right of the main's.
void FoldEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void FoldEngine::Reset() {
  phase_ = 0.0f;
  dc_[0].Init(0.998f);
  dc_[1].Init(0.998f);
}

void FoldEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                        bool* already_enveloped) {
  const float f = std::min(NoteToFrequency(p.note), 0.24f);
  if (p.trigger & TRIGGER_RISING_EDGE) phase_ = 0.0f;
  const float depth = p.twist < 0.5f ? lerp(0.4f, 1.0f, p.twist * 2.0f)
                                     : lerp(1.0f, 2.2f, (p.twist - 0.5f) * 2.0f);
  const float gain = 1.0f + p.timbre * p.timbre * 6.0f * depth;
  const float offset = (p.morph - 0.5f) * 1.2f;
  const float blend = p.harmonics;
  const float b_main = p.stereo ? clamp01(blend - 0.08f) : blend;
  const float b_aux = p.stereo ? clamp01(blend + 0.08f) : 1.0f - blend;
  for (size_t i = 0; i < size; ++i) {
    float m = 0.0f, a = 0.0f;
    for (int o = 0; o < 2; ++o) {   // 2x oversampling
      phase_ += f * 0.5f;
      if (phase_ >= 1.0f) phase_ -= 1.0f;
      const float tri = 1.0f - 4.0f * fabsf(phase_ - 0.5f);
      const float u = (tri + offset) * gain;
      const float sine_fold = Sine(0.25f * SoftLimit(u * 0.8f) * 1.6f + 1.0f);
      const float tri_fold_v = tri_fold(u);
      m += 0.5f * lerp(sine_fold, tri_fold_v, b_main);
      a += 0.5f * lerp(sine_fold, tri_fold_v, b_aux);
    }
    out[i] = 0.75f * m;
    aux[i] = 0.75f * a;
  }
  dc_[0].Process(out, size);
  dc_[1].Process(aux, size);
}

// ============================================================ Acid
// One oscillator (TWIST: narrow pulse, saw at noon, square) into a four-pole ladder
// (HARMONICS: resonance, less as the cutoff closes; MORPH: cutoff, 26 Hz to 4.2 kHz with half
// keyboard tracking; MORPH's attenuverter is the envelope amount), then an asymmetric
// clipper (TIMBRE; the accent drives it harder). AUX: the clean filter. Stereo: two ladders,
// the cutoff a little below centre on the left and above on the right.
float AcidEngine::Ladder::Process(float in, float g, float k) {
  const float x = tanhf(in - k * s[3]);
  s[0] += g * (x - s[0]);
  s[1] += g * (s[0] - s[1]);
  s[2] += g * (s[1] - s[2]);
  s[3] += g * (s[2] - s[3]);
  return s[3];
}

void AcidEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void AcidEngine::Reset() {
  phase_ = 0.0f;
  saw_.Init();
  pulse_.Init();
  ladder_[0].Init();
  ladder_[1].Init();
  cutoff_lp_ = 0.5f;
}

void AcidEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                        bool* already_enveloped) {
  const float f = std::min(NoteToFrequency(p.note), 0.25f);
  const float wave = p.twist;
  const float pw = wave < 0.5f ? 0.12f : 0.5f;
  const float pulse_amount = wave < 0.5f ? 1.0f - wave * 2.0f : (wave - 0.5f) * 2.0f;
  ONE_POLE(cutoff_lp_, p.morph, 0.3f);
  const float hz = 26.0f * exp2f(cutoff_lp_ * 7.336f) * exp2f((p.note - 60.0f) / 24.0f);
  const float drive = 1.0f + p.timbre * 7.0f + p.accent * 2.5f;
  const float norm = 1.0f / tanhf(drive * 0.5f + 0.5f);
  const float ratios[2] = { p.stereo ? 0.8f : 1.0f, 1.25f };
  float g[2], k[2];
  for (int c = 0; c < 2; ++c) {
    const float fc = std::min(hz * ratios[c] / 48000.0f, 0.42f);
    g[c] = 1.0f - expf(-6.2831853f * fc);
    k[c] = p.harmonics * 4.2f * clampf(0.35f + fc * 30.0f, 0.35f, 1.0f);
  }
  for (size_t i = 0; i < size; ++i) {
    saw_.Step();
    pulse_.Step();
    const float before = phase_;
    phase_ += f;
    if (phase_ >= 1.0f) {
      phase_ -= 1.0f;
      saw_.Jump(phase_ / f, -2.0f);
      pulse_.Jump(phase_ / f, 2.0f);
      if (phase_ >= pw) pulse_.Jump((phase_ - pw) / f, -2.0f);
    } else if (before < pw && phase_ >= pw) {
      pulse_.Jump((phase_ - pw) / f, -2.0f);
    }
    saw_.Add(2.0f * phase_ - 1.0f);
    pulse_.Add(phase_ < pw ? 1.0f : -1.0f);
    const float osc = lerp(saw_.Out(), pulse_.Out(), pulse_amount) * 0.8f;
    const float y0 = ladder_[0].Process(osc, g[0], k[0]);
    // The clipper: soft, and harder on the positive side.
    const float d0 = y0 * drive;
    const float clipped0 = (d0 > 0.0f ? tanhf(d0 * 1.2f) : tanhf(d0 * 0.8f)) * norm * 0.6f;
    if (p.stereo) {
      const float y1 = ladder_[1].Process(osc, g[1], k[1]);
      const float d1 = y1 * drive;
      out[i] = clipped0;
      aux[i] = (d1 > 0.0f ? tanhf(d1 * 1.2f) : tanhf(d1 * 0.8f)) * norm * 0.6f;
    } else {
      out[i] = clipped0;
      aux[i] = y0 * 0.8f;
    }
  }
}

// ============================================================ Supersaw Chords
// The active chord table on unevenly detuned saw stacks. HARMONICS: the chord. TIMBRE: drive
// into a soft limiter. MORPH: the detune spread. TWIST: one to three saws per chord tone.
// AUX: the root's stack, louder; in stereo, the right side of the spread.
namespace {
const float kStackDetune[SupersawEngine::kStack] = { 0.0f, -0.37f, 0.53f };
const float kStackPan[SupersawEngine::kStack] = { 0.0f, -0.8f, 0.8f };
}  // namespace

void SupersawEngine::Init(BufferAllocator* allocator) {
  chords_.Init(allocator);
  Reset();
}

void SupersawEngine::Reset() {
  chords_.Reset();
  for (int i = 0; i < kVoices * kStack; ++i) {
    phase_[i] = frac((float)i * 0.618034f);
    saw_[i].Init();
  }
  morph_lp_ = 0.0f;
}

void SupersawEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                            bool* already_enveloped) {
  ONE_POLE(morph_lp_, p.morph, 0.1f);
  chords_.set_chord(p.harmonics);
  if (p.trigger & TRIGGER_RISING_EDGE)
    for (int i = 0; i < kVoices * kStack; ++i) phase_[i] = frac((float)i * 0.618034f);
  const int stack = 1 + std::min((int)(p.twist * 3.0f), 2);
  const float f0 = NoteToFrequency(p.note);
  const float spread = morph_lp_ * morph_lp_ * 0.9f;   // semitones
  float freq[kVoices * kStack];
  for (int v = 0; v < kVoices; ++v)
    for (int s = 0; s < kStack; ++s)
      freq[v * kStack + s] = std::min(
          f0 * chords_.ratio(v) * SemitonesToRatio(kStackDetune[s] * spread * (1.0f + 0.13f * v)),
          0.24f);
  const float drive = 1.0f + p.timbre * 3.0f;
  const float level = 0.32f / sqrtf((float)stack);
  float gl[kStack], gr[kStack];
  for (int s = 0; s < kStack; ++s) pan_gains(kStackPan[s] * (stack > 1 ? 1.0f : 0.0f), &gl[s], &gr[s]);
  for (size_t i = 0; i < size; ++i) {
    float l = 0.0f, r = 0.0f, root = 0.0f;
    for (int v = 0; v < kVoices; ++v) {
      for (int s = 0; s < stack; ++s) {
        const int k = v * kStack + s;
        Blep& b = saw_[k];
        b.Step();
        phase_[k] += freq[k];
        if (phase_[k] >= 1.0f) {
          phase_[k] -= 1.0f;
          b.Jump(phase_[k] / freq[k], -2.0f);
        }
        b.Add(2.0f * phase_[k] - 1.0f);
        const float x = b.Out();
        if (p.stereo) {
          l += x * gl[s];
          r += x * gr[s];
        } else {
          l += x;
        }
        if (v == 0) root += x;
      }
    }
    if (p.stereo) {
      out[i] = SoftLimit(l * level * drive) / drive * 1.6f;
      aux[i] = SoftLimit(r * level * drive) / drive * 1.6f;
    } else {
      out[i] = SoftLimit(l * level * drive) / drive * 1.6f;
      aux[i] = SoftLimit(root * level * 2.0f * drive) / drive * 1.6f;
    }
  }
}

// ============================================================ Wave Paraphonic
// Four wavetable voices playing the active chord table, all reading the build's 33-wave line
// (Plaits' waves, chosen in Palette). TIMBRE: where on the line. MORPH: fans the voices out
// along it. TWIST: scales every interval, unison at zero, the table at noon, double at full.
// AUX: the chord's first voice; in stereo, the right of a fixed four-voice spread.
void WaveParaphonicEngine::Init(BufferAllocator* allocator) {
  config_ = &builtin();
  chords_.Init(allocator);
  Reset();
}

void WaveParaphonicEngine::Reset() {
  chords_.Reset();
  for (int v = 0; v < kVoices; ++v) {
    phase_[v] = 0.25f * (float)v;
    lp_[v] = diff_prev_[v] = diff_lp_[v] = 0.0f;
  }
  timbre_lp_ = morph_lp_ = 0.0f;
}

void WaveParaphonicEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                                  bool* already_enveloped) {
  const Config& c = *config_;
  ONE_POLE(timbre_lp_, p.timbre, 0.1f);
  ONE_POLE(morph_lp_, p.morph, 0.1f);
  chords_.set_chord(p.harmonics);
  if (p.trigger & TRIGGER_RISING_EDGE)
    for (int v = 0; v < kVoices; ++v) phase_[v] = Random::GetFloat();
  static const float kPan[kVoices] = { -0.6f, -0.2f, 0.2f, 0.6f };
  const float f0 = NoteToFrequency(p.note);
  const float scale = p.twist * 2.0f;
  std::fill(&out[0], &out[size], 0.0f);
  std::fill(&aux[0], &aux[size], 0.0f);
  for (int v = 0; v < kVoices; ++v) {
    const float f = std::min(f0 * powf(chords_.ratio(v), scale), 0.24f);
    float pos = clamp01(timbre_lp_ + morph_lp_ * 0.12f * (float)v) * (float)(BRAIDS_LINE - 1.001f);
    const int wi = (int)pos;
    const float wf = pos - (float)wi;
    const WaveRef& ra = c.braids_line[wi];
    const WaveRef& rb = c.braids_line[wi + 1];
    const int16_t* wa = &plaits::wav_integrated_waves[(ra.bank * 64 + ra.frame) * 132];
    const int16_t* wb = &plaits::wav_integrated_waves[(rb.bank * 64 + rb.frame) * 132];
    const float gain = lerp(ra.gain, rb.gain, wf);
    // Plaits stores integrated waves: read, differentiate, and smooth, as its oscillator does.
    const float cutoff = std::min(128.0f * f, 1.0f);
    const float amp = gain * (1.0f - 2.0f * f) / (f * 131072.0f) * 0.3f;
    float gl = 1.0f, gr = 1.0f;
    if (p.stereo) pan_gains(kPan[v], &gl, &gr);
    for (size_t i = 0; i < size; ++i) {
      phase_[v] += f;
      if (phase_[v] >= 1.0f) phase_[v] -= 1.0f;
      const float x = phase_[v] * 128.0f;
      const int xi = (int)x;
      const float xf = x - (float)xi;
      const float a = (float)wa[xi] + ((float)wa[xi + 1] - (float)wa[xi]) * xf;
      const float b = (float)wb[xi] + ((float)wb[xi + 1] - (float)wb[xi]) * xf;
      const float s = a + (b - a) * wf;
      ONE_POLE(diff_lp_[v], s - diff_prev_[v], cutoff);
      diff_prev_[v] = s;
      ONE_POLE(lp_[v], diff_lp_[v], cutoff);
      const float y = lp_[v] * amp;
      if (p.stereo) {
        out[i] += y * gl;
        aux[i] += y * gr;
      } else {
        out[i] += y;
        if (v == 0) aux[i] += y * 2.0f;
      }
    }
  }
}

// ============================================================ Helix
// The chord at every octave on a Shepard helix: the stack glides (TIMBRE: still at noon,
// rising or falling either side) without ever changing register. MORPH: folds the sum.
// TWIST: how much of the helix sounds, a tight chord to a cloud of octaves. AUX: the chord
// unfolded; in stereo, alternate octaves left and right, both folded.
void HelixEngine::Init(BufferAllocator* allocator) {
  chords_.Init(allocator);
  Reset();
}

void HelixEngine::Reset() {
  chords_.Reset();
  for (int i = 0; i < kNotes * kOctaves; ++i) phase_[i] = frac((float)i * 0.381966f);
  shift_ = 0.0f;
  dc_[0].Init(0.999f);
  dc_[1].Init(0.999f);
}

void HelixEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                         bool* already_enveloped) {
  chords_.set_chord(p.harmonics);
  const float glide = (p.timbre - 0.5f) * 2.0f;
  const float rate = (fabsf(glide) < 0.03f ? 0.0f : glide * fabsf(glide)) * 0.5f;   // octaves / s
  shift_ += rate * (float)size / 48000.0f;
  shift_ -= floorf(shift_);
  const float sigma = 0.45f + p.twist * p.twist * 2.6f;
  const float f0 = NoteToFrequency(p.note);
  const float centre = 0.5f * (float)kOctaves;
  float freq[kNotes * kOctaves], amp[kNotes * kOctaves];
  float total = 0.0f;
  for (int o = 0; o < kOctaves; ++o) {
    float pos = (float)o + shift_;
    if (pos >= (float)kOctaves) pos -= (float)kOctaves;
    const float z = (pos - centre) / sigma;
    const float a = expf(-z * z);
    for (int n = 0; n < kNotes; ++n) {
      const int k = o * kNotes + n;
      freq[k] = f0 * chords_.ratio(n) * exp2f(pos - centre + 0.5f);
      amp[k] = freq[k] < 0.45f ? a : 0.0f;
      total += amp[k];
    }
  }
  const float norm = 0.9f / std::max(total, 1.0f);
  const float fold = 1.0f + p.morph * p.morph * 7.0f;
  const float fold_mix = std::min(p.morph * 6.0f, 1.0f);
  for (size_t i = 0; i < size; ++i) {
    float s[2] = { 0.0f, 0.0f };
    for (int k = 0; k < kNotes * kOctaves; ++k) {
      phase_[k] += freq[k];
      if (phase_[k] >= 1.0f) phase_[k] -= 1.0f;
      if (amp[k] < 1e-4f) continue;
      s[(k / kNotes) & 1] += amp[k] * Sine(phase_[k]);
    }
    const float sum = (s[0] + s[1]) * norm;
    if (p.stereo) {
      const float l = s[0] * norm * 1.4f, r = s[1] * norm * 1.4f;
      out[i] = lerp(l, tri_fold(l * fold), fold_mix);
      aux[i] = lerp(r, tri_fold(r * fold), fold_mix);
    } else {
      out[i] = lerp(sum, tri_fold(sum * fold), fold_mix);
      aux[i] = sum;
    }
  }
  dc_[0].Process(out, size);
  dc_[1].Process(aux, size);
}

// ============================================================ Vowel FOF
// Five very narrow filters on Plaits' vowel and register grid (the formants of its naive
// speech mode). HARMONICS: the excitation, from a dark buzz to a breathy hiss. TIMBRE: the
// vowel, /a e i o u/. MORPH: the register, bass to soprano. TWIST: the formants' balance,
// flat at noon (as Braids), the voice's own balance clockwise, upper formants up counter-
// clockwise. AUX: the glottal source.
namespace {
struct Formant { uint8_t frequency, amplitude; };
// Plaits' NaiveSpeechSynth table (plaits/dsp/speech/naive_speech_synth.cc, MIT).
const Formant kVowels[5][5][5] = {
  {
    { { 74, 255 }, { 83, 114 }, { 97, 90 }, { 98, 90 }, { 100, 25 } },
    { { 75, 255 }, { 84, 128 }, { 100, 114 }, { 101, 101 }, { 103, 20 } },
    { { 76, 255 }, { 85, 128 }, { 100, 18 }, { 102, 16 }, { 104, 3 } },
    { { 79, 255 }, { 85, 161 }, { 101, 25 }, { 104, 4 }, { 110, 0 } },
    { { 79, 255 }, { 85, 128 }, { 101, 6 }, { 106, 25 }, { 110, 0 } }
  },
  {
    { { 67, 255 }, { 91, 64 }, { 98, 90 }, { 101, 64 }, { 102, 32 } },
    { { 67, 255 }, { 92, 51 }, { 99, 64 }, { 103, 51 }, { 105, 25 } },
    { { 69, 255 }, { 93, 51 }, { 100, 32 }, { 102, 25 }, { 103, 25 } },
    { { 67, 255 }, { 91, 16 }, { 100, 8 }, { 103, 4 }, { 110, 0 } },
    { { 65, 255 }, { 95, 25 }, { 101, 45 }, { 105, 2 }, { 110, 0 } }
  },
  {
    { { 59, 255 }, { 92, 8 }, { 99, 40 }, { 102, 20 }, { 104, 10 } },
    { { 61, 255 }, { 94, 45 }, { 101, 32 }, { 103, 25 }, { 105, 8 } },
    { { 60, 255 }, { 93, 16 }, { 101, 16 }, { 104, 4 }, { 105, 4 } },
    { { 65, 255 }, { 92, 25 }, { 100, 8 }, { 105, 4 }, { 110, 0 } },
    { { 60, 255 }, { 96, 64 }, { 101, 12 }, { 106, 12 }, { 110, 1 } }
  },
  {
    { { 67, 255 }, { 78, 72 }, { 98, 22 }, { 99, 25 }, { 101, 2 } },
    { { 67, 255 }, { 79, 80 }, { 99, 64 }, { 101, 64 }, { 102, 12 } },
    { { 68, 255 }, { 79, 80 }, { 100, 12 }, { 102, 20 }, { 103, 5 } },
    { { 69, 255 }, { 79, 90 }, { 101, 40 }, { 104, 10 }, { 110, 0 } },
    { { 69, 255 }, { 79, 72 }, { 101, 20 }, { 106, 20 }, { 110, 0 } }
  },
  {
    { { 65, 255 }, { 74, 25 }, { 98, 6 }, { 100, 10 }, { 101, 4 } },
    { { 65, 255 }, { 74, 25 }, { 100, 36 }, { 101, 51 }, { 103, 12 } },
    { { 66, 255 }, { 75, 25 }, { 100, 18 }, { 102, 8 }, { 104, 5 } },
    { { 63, 255 }, { 77, 64 }, { 99, 8 }, { 104, 2 }, { 110, 0 } },
    { { 63, 255 }, { 77, 40 }, { 100, 4 }, { 106, 2 }, { 110, 0 } }
  },
};
}  // namespace

void VowelFofEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void VowelFofEngine::Reset() {
  phase_ = 0.0f;
  pulse_.Init();
  for (int i = 0; i < kFormants; ++i) formant_[i].Init();
  coloration_.Init();
  tilt_lp_ = 0.0f;
}

void VowelFofEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                            bool* already_enveloped) {
  if (p.trigger & TRIGGER_RISING_EDGE) {
    for (int i = 0; i < kFormants; ++i) formant_[i].Init();
  }
  const float f = std::min(NoteToFrequency(p.note), 0.25f);
  const float v = clamp01(p.timbre) * 3.999f;
  const float r = clamp01(p.morph) * 3.999f;
  const int vi = (int)v, ri = (int)r;
  const float vf = v - (float)vi, rf = r - (float)ri;
  float gain[kFormants];
  for (int k = 0; k < kFormants; ++k) {
    float fq[2][2], am[2][2];
    for (int a = 0; a < 2; ++a)
      for (int b = 0; b < 2; ++b) {
        fq[a][b] = kVowels[vi + a][ri + b][k].frequency;
        am[a][b] = kVowels[vi + a][ri + b][k].amplitude / 255.0f;
      }
    const float note = lerp(lerp(fq[0][0], fq[0][1], rf), lerp(fq[1][0], fq[1][1], rf), vf);
    const float table_amp = lerp(lerp(am[0][0], am[0][1], rf), lerp(am[1][0], am[1][1], rf), vf);
    float g = 1.0f;   // flat at noon, as Braids
    if (p.twist > 0.5f) g = lerp(1.0f, table_amp, (p.twist - 0.5f) * 2.0f);
    else g = lerp(1.0f, 1.0f + 0.6f * (float)k, (0.5f - p.twist) * 2.0f) / (1.0f + 1.2f * (0.5f - p.twist) * 2.0f);
    gain[k] = g * 0.45f;
    const float hz_ratio = plaits::a0 * SemitonesToRatio(std::min(note, 160.0f) - 33.0f);
    formant_[k].set_f_q<FREQUENCY_DIRTY>(std::min(hz_ratio, 0.45f), 30.0f);
  }
  coloration_.set_f_q<FREQUENCY_DIRTY>(std::min(f * 4.0f + 0.02f + p.harmonics * 0.2f, 0.45f), 0.6f);
  const float noise = p.harmonics * p.harmonics;
  for (size_t i = 0; i < size; ++i) {
    // the glottal source: a band-limited saw, coloured, with breath
    pulse_.Step();
    phase_ += f;
    if (phase_ >= 1.0f) {
      phase_ -= 1.0f;
      pulse_.Jump(phase_ / f, -2.0f);
    }
    pulse_.Add(2.0f * phase_ - 1.0f);
    float src = coloration_.Process<FILTER_MODE_LOW_PASS>(pulse_.Out());
    src = lerp(src, (Random::GetFloat() * 2.0f - 1.0f) * 0.7f, noise);
    float y = 0.0f;
    for (int k = 0; k < kFormants; ++k) y += gain[k] * formant_[k].Process<FILTER_MODE_BAND_PASS>(src);
    out[i] = y * 0.85f;
    aux[i] = src * 0.6f;
  }
}

// ============================================================ Ring Mod
// A carrier (the note) ring-modulated by two sines. HARMONICS and TIMBRE: their detunes,
// through harmonic and clangorous ratios. MORPH: from the bare carrier to the full three-way
// product. TWIST: the output shaper, clean to saturated. AUX: the first modulator; in stereo,
// the carrier times the first modulator.
void RingModEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void RingModEngine::Reset() {
  phase_[0] = phase_[1] = phase_[2] = 0.0f;
}

void RingModEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                           bool* already_enveloped) {
  if (p.trigger & TRIGGER_RISING_EDGE) phase_[0] = phase_[1] = phase_[2] = 0.0f;
  const float f0 = std::min(NoteToFrequency(p.note), 0.45f);
  const float r1 = SemitonesToRatio(Interpolate(plaits::lut_fm_frequency_quantizer, p.harmonics, 128.0f));
  const float r2 = SemitonesToRatio(Interpolate(plaits::lut_fm_frequency_quantizer, p.timbre, 128.0f) * 0.5f + 0.17f);
  const float f[3] = { f0, std::min(f0 * r1, 0.45f), std::min(f0 * r2, 0.45f) };
  const float depth = p.morph;
  const float drive = 1.0f + p.twist * p.twist * 9.0f;
  const float norm = 1.0f / tanhf(drive * 0.8f);
  for (size_t i = 0; i < size; ++i) {
    float s[3];
    for (int k = 0; k < 3; ++k) {
      phase_[k] += f[k];
      if (phase_[k] >= 1.0f) phase_[k] -= 1.0f;
      s[k] = Sine(phase_[k]);
    }
    const float two = s[0] * s[1];
    const float three = two * s[2] * 1.6f;
    const float x = depth < 0.5f ? lerp(s[0], two, depth * 2.0f) : lerp(two, three, (depth - 0.5f) * 2.0f);
    out[i] = tanhf(x * drive * 0.8f) * norm * 0.8f;
    aux[i] = p.stereo ? tanhf(two * drive * 0.8f) * norm * 0.8f : s[1] * 0.8f;
  }
}

// ============================================================ Saw Square
// Braids' variable saw and variable square on one TIMBRE knob (the saw's width opens as the
// square's narrows). HARMONICS: saw to (attenuated) square. MORPH: the square's phase
// against the saw's. TWIST: the square's level, silent to full (Braids' 58% at noon).
// AUX: the complementary crossfade; in stereo, the blend nudged right of the main's.
void SawSquareEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void SawSquareEngine::Reset() {
  phase_ = 0.0f;
  saw_.Init();
  square_.Init();
}

void SawSquareEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                             bool* already_enveloped) {
  const float f = std::min(NoteToFrequency(p.note), 0.25f);
  const float offset = p.morph * 0.5f;
  if (p.trigger & TRIGGER_RISING_EDGE) phase_ = 0.0f;
  const float sw = 0.15f + 0.85f * p.timbre;          // the saw's ramp opens
  const float pw = 0.5f - 0.45f * p.timbre;           // the square narrows
  const float level = p.twist < 0.5f ? 1.16f * p.twist : 0.58f + 0.84f * (p.twist - 0.5f);
  const float blend = p.harmonics;
  const float b_main = p.stereo ? clamp01(blend - 0.08f) : blend;
  const float b_aux = p.stereo ? clamp01(blend + 0.08f) : 1.0f - blend;
  float sq_phase_prev = frac(phase_ + offset);
  for (size_t i = 0; i < size; ++i) {
    saw_.Step();
    square_.Step();
    const float before = phase_;
    phase_ += f;
    // the saw: a ramp over the first sw of the cycle, then flat at -1
    if (phase_ >= 1.0f) {
      phase_ -= 1.0f;
      if (sw >= 0.999f) saw_.Jump(phase_ / f, -2.0f);
      if (sw < 0.999f && phase_ >= sw) saw_.Jump((phase_ - sw) / f, -2.0f);
    } else if (sw < 0.999f && before < sw && phase_ >= sw) {
      saw_.Jump((phase_ - sw) / f, -2.0f);
    }
    saw_.Add(phase_ < sw ? 2.0f * phase_ / sw - 1.0f : -1.0f);
    // the square, offset by MORPH
    float q = sq_phase_prev + f;
    if (q >= 1.0f) {
      q -= 1.0f;
      square_.Jump(q / f, 2.0f);
      if (q >= pw) square_.Jump((q - pw) / f, -2.0f);
    } else if (sq_phase_prev < pw && q >= pw) {
      square_.Jump((q - pw) / f, -2.0f);
    }
    sq_phase_prev = q;
    square_.Add(q < pw ? 1.0f : -1.0f);
    const float s = saw_.Out();
    const float x = square_.Out() * level;
    out[i] = 0.5f * lerp(s, x, b_main);
    aux[i] = 0.5f * lerp(s, x, b_aux);
  }
}

// ============================================================ Noise Bank
// Braids' three noise models: HARMONICS picks filtered noise, twin peaks or clocked noise.
// TIMBRE: the resonance, or the clocked sequence's loop length. MORPH: low-pass to band-pass
// to high-pass, the second peak's interval, or the number of levels. TWIST: the overdrive.
// AUX: the notch, the difference of the peaks, or a second sequence.
void NoiseBankEngine::Init(BufferAllocator* allocator) {
  Reset();
}

void NoiseBankEngine::Reset() {
  filter_[0].Init();
  filter_[1].Init();
  clock_phase_ = 0.0f;
  step_ = 0;
  level_[0] = level_[1] = 0.0f;
  rng_ = 0x12345678u;
  seed_[0] = 0x9e3779b9u;
  seed_[1] = 0x7f4a7c15u;
  for (int s = 0; s < 2; ++s)
    for (int k = 0; k < 32; ++k) sequence_[s][k] = 0.0f;
  lp_[0] = lp_[1] = 0.0f;
}

void NoiseBankEngine::Render(const EngineParameters& p, float* out, float* aux, size_t size,
                             bool* already_enveloped) {
  const int model = p.harmonics < 0.333f ? 0 : (p.harmonics < 0.667f ? 1 : 2);
  const float f0 = NoteToFrequency(p.note);
  const float drive = SemitonesToRatio((p.twist - 0.5f) * 30.0f);
  const float out_gain = 0.7f / std::max(SoftLimit(drive), 0.3f);
  if (model == 2) {
    // clocked noise: a looping random sequence, sampled and held at the note's rate
    const int length = 1 + (int)(p.timbre * 31.0f);
    const int levels = 2 + (int)(p.morph * 14.0f);
    if (p.trigger & TRIGGER_RISING_EDGE) {
      step_ = 0;
      seed_[0] = rng_ = rng_ * 1664525u + 1013904223u;
      seed_[1] = rng_ = rng_ * 1664525u + 1013904223u;
    }
    const float rate = std::min(f0 * 2.0f, 0.5f);
    for (size_t i = 0; i < size; ++i) {
      clock_phase_ += rate;
      if (clock_phase_ >= 1.0f) {
        clock_phase_ -= 1.0f;
        step_ = (step_ + 1) % length;
        for (int s = 0; s < 2; ++s) {
          // each step's value comes from the seed and the step: the loop repeats exactly
          uint32_t h = seed_[s] ^ (uint32_t)(step_ * 2654435761u);
          h ^= h >> 15;
          h *= 0x2c1b3c6du;
          h ^= h >> 12;
          const float u = (float)(h >> 8) / 16777216.0f;
          level_[s] = floorf(u * (float)levels) / (float)(levels - 1) * 2.0f - 1.0f;
        }
      }
      out[i] = SoftLimit(level_[0] * drive) * out_gain;
      aux[i] = SoftLimit(level_[1] * drive) * out_gain;
    }
    return;
  }
  const float q = 0.6f + p.timbre * p.timbre * 60.0f;
  if (model == 0) {
    filter_[0].set_f_q<FREQUENCY_DIRTY>(std::min(f0 * 2.0f, 0.45f), q);
    const float m = p.morph;
    const float lp_amt = std::max(1.0f - m * 2.0f, 0.0f);
    const float hp_amt = std::max(m * 2.0f - 1.0f, 0.0f);
    const float bp_amt = 1.0f - lp_amt - hp_amt;
    const float norm = 1.0f / sqrtf(q);
    for (size_t i = 0; i < size; ++i) {
      const float n = Random::GetFloat() * 2.0f - 1.0f;
      float lp, hp;
      filter_[0].Process<FILTER_MODE_LOW_PASS, FILTER_MODE_HIGH_PASS>(n, &lp, &hp);
      const float bp = (n - lp - hp) * q;   // what the state-variable filter leaves
      const float y = (lp * lp_amt + bp * bp_amt * 2.0f + hp * hp_amt) * std::max(norm, 0.25f);
      out[i] = SoftLimit(y * drive) * out_gain;
      aux[i] = SoftLimit((lp + hp) * 0.5f * drive) * out_gain;
    }
  } else {
    const float interval = p.morph * 24.0f;
    filter_[0].set_f_q<FREQUENCY_DIRTY>(std::min(f0, 0.45f), q * 2.0f);
    filter_[1].set_f_q<FREQUENCY_DIRTY>(std::min(f0 * SemitonesToRatio(interval), 0.45f), q * 2.0f);
    const float g = 2.0f / sqrtf(q);
    for (size_t i = 0; i < size; ++i) {
      const float n = Random::GetFloat() * 2.0f - 1.0f;
      const float a = filter_[0].Process<FILTER_MODE_BAND_PASS>(n);
      const float b = filter_[1].Process<FILTER_MODE_BAND_PASS>(n);
      out[i] = SoftLimit((a + b) * g * drive) * out_gain;
      aux[i] = SoftLimit((a - b) * g * drive) * out_gain;
    }
  }
}

}  // namespace palette
