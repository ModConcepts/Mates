// Mates: one Plaits voice playing a Plaits Palette build. See palette_voice.h.
#include "palette/palette_voice.h"

#include <algorithm>

#include "plaits/resources.h"
#include "stmlib/dsp/polyblep.h"

namespace palette {

using namespace stmlib;
using namespace plaits;

void Voice::Init(BufferAllocator* allocator) {
  Engine* all[] = {
      &va_vcf_, &phase_distortion_, &six_op_, &wave_terrain_, &string_machine_, &chiptune_,
      &virtual_analog_, &waveshaping_, &fm_, &grain_, &additive_, &wavetable_, &chords_,
      &speech_, &swarm_, &noise_, &particle_, &string_, &modal_, &bass_drum_, &snare_drum_,
      &hi_hat_, &csaw_, &sub_osc_, &saw_comb_, &wave_scan_, &fold_, &acid_, &supersaw_,
      &wave_para_, &helix_, &vowel_fof_, &ring_mod_, &saw_square_, &noise_bank_, &rings_};
  // As on the module, every engine shares the same RAM: only the playing one uses it, and
  // an engine is reset when it starts playing.
  for (Engine* e : all) {
    allocator->Free();
    e->Init(allocator);
  }
  config_ = NULL;
  set_config(&builtin());
  engine_id_ = E_NONE;
  previous_engine_id_ = -1;
  previous_slot_ = -1;
  stereo_ = false;
  decay_envelope_.Init();
  lpg_envelope_.Init();
  trigger_state_ = false;
  previous_note_ = 0.0f;
  limiter_[0].Init();
  limiter_[1].Init();
  lpg_[0].Init();
  lpg_[1].Init();
  sub_phase_ = 0.0f;
  sub_next_ = 0.0f;
  sub_level_ = 0.0f;
}

void Voice::set_config(const Config* c) {
  config_ = c ? c : &builtin();
  chords_.set_waves(*config_);
  wave_para_.set_config(config_);
  previous_engine_id_ = -1;   // the slot's engine starts afresh
  previous_slot_ = -1;
}

Engine* Voice::engine_for(int id) {
  switch (id) {
    case E_VA_VCF: return &va_vcf_;
    case E_PHASE_DISTORTION: return &phase_distortion_;
    case E_SIX_OP_1: case E_SIX_OP_2: case E_SIX_OP_3: return &six_op_;
    case E_WAVE_TERRAIN: return &wave_terrain_;
    case E_STRING_MACHINE: return &string_machine_;
    case E_CHIPTUNE: return &chiptune_;
    case E_VA: return &virtual_analog_;
    case E_WAVESHAPING: return &waveshaping_;
    case E_FM: return &fm_;
    case E_GRAIN: return &grain_;
    case E_ADDITIVE: return &additive_;
    case E_WAVETABLE: return &wavetable_;
    case E_CHORDS: return &chords_;
    case E_SPEECH: return &speech_;
    case E_SWARM: return &swarm_;
    case E_NOISE: return &noise_;
    case E_PARTICLE: return &particle_;
    case E_STRING: return &string_;
    case E_MODAL: return &modal_;
    case E_BASS_DRUM: return &bass_drum_;
    case E_SNARE: return &snare_drum_;
    case E_HIHAT: return &hi_hat_;
    case E_CSAW: return &csaw_;
    case E_SUB_OSC: return &sub_osc_;
    case E_SAW_COMB: return &saw_comb_;
    case E_WAVE_SCAN: return &wave_scan_;
    case E_FOLD: return &fold_;
    case E_ACID: return &acid_;
    case E_SUPERSAW: return &supersaw_;
    case E_WAVE_PARA: return &wave_para_;
    case E_HELIX: return &helix_;
    case E_VOWEL_FOF: return &vowel_fof_;
    case E_RING_MOD: return &ring_mod_;
    case E_SAW_SQUARE: return &saw_square_;
    case E_NOISE_BANK: return &noise_bank_;
    case E_RINGS_MODAL: case E_RINGS_SYMPATHETIC: case E_RINGS_STRING:
    case E_RINGS_FM: case E_RINGS_QUANTIZED: case E_RINGS_REVERB:
      rings_.set_model(id - E_RINGS_MODAL);
      return &rings_;
    default: return NULL;
  }
}

// The module's post-processing per engine (Voice::Init): whether it makes its own envelope,
// and the OUT and AUX gains (negative: through a limiter at that gain).
void Voice::post_settings(int id, bool* enveloped, float* out_gain, float* aux_gain) const {
  struct S { bool env; float out, aux; };
  static const S kStock[E_COUNT] = {
      {false, 0.0f, 0.0f},
      {false, 1.0f, 1.0f}, {false, 0.7f, 0.7f}, {true, 1.0f, 1.0f}, {true, 1.0f, 1.0f},
      {true, 1.0f, 1.0f}, {false, 0.7f, 0.7f}, {false, 0.8f, 0.8f}, {false, 0.5f, 0.5f},
      {false, 0.8f, 0.8f}, {false, 0.7f, 0.6f}, {false, 0.6f, 0.6f}, {false, 0.7f, 0.6f},
      {false, 0.8f, 0.8f}, {false, 0.6f, 0.6f}, {false, 0.8f, 0.8f}, {false, -0.7f, 0.8f},
      {false, -3.0f, 1.0f}, {false, -1.0f, -1.0f}, {false, -2.0f, 1.0f}, {true, -1.0f, 0.8f},
      {true, -1.0f, 0.8f}, {true, 0.8f, 0.8f}, {true, 0.8f, 0.8f}, {true, 0.8f, 0.8f},
      // Mates' own: levelled against Virtual Analog
      {false, 1.0f, 1.0f}, {false, 1.0f, 1.0f}, {false, -1.0f, -1.0f}, {false, 1.0f, 1.0f},
      {false, 1.0f, 1.0f}, {false, 1.0f, 1.0f}, {false, 1.0f, 1.0f}, {false, 1.0f, 1.0f},
      {false, 1.0f, 1.0f}, {false, 1.0f, 1.0f}, {false, 1.0f, 1.0f}, {false, 1.0f, 1.0f},
      {false, 1.0f, 1.0f},
      // Rings: its own decay, through a limiter like Plaits' physical models
      {true, -1.0f, -1.0f}, {true, -1.0f, -1.0f}, {true, -1.0f, -1.0f},
      {true, -1.0f, -1.0f}, {true, -1.0f, -1.0f}, {true, -1.0f, -1.0f}};
  const S& s = kStock[id > 0 && id < E_COUNT ? id : 0];
  *enveloped = s.env;
  *out_gain = s.out;
  *aux_gain = s.aux;
}

float Voice::ApplyModulations(float base_value, float modulation_amount, bool use_external,
                              float external, bool use_internal_envelope, float envelope,
                              float default_internal, float minimum, float maximum) {
  float value = base_value;
  modulation_amount *= std::max(fabsf(modulation_amount) - 0.05f, 0.05f);
  modulation_amount *= 1.05f;
  const float modulation = use_external
      ? external
      : (use_internal_envelope ? envelope : default_internal);
  value += modulation_amount * modulation;
  CONSTRAIN(value, minimum, maximum);
  return value;
}

void Voice::Render(const Patch& patch, const Modulations& modulations,
                   const VoiceSettings& settings, float* out, float* aux, size_t size) {
  const Config& c = *config_;
  // Trigger: the module delays it 1 ms for sluggish CV; MIDI needs no such wait.
  const bool previous_trigger_state = trigger_state_;
  if (!previous_trigger_state) {
    if (modulations.trigger > 0.3f) {
      trigger_state_ = true;
      if (!modulations.level_patched) lpg_envelope_.Trigger();
      decay_envelope_.Trigger();
    }
  } else if (modulations.trigger < 0.1f) {
    trigger_state_ = false;
  }

  // The slot's engine.
  int slot = std::max(settings.slot, 0);
  if (slot < RINGS_SLOT) slot = std::min(slot, std::max(c.n_slots - 1, 0));
  const int id = slot_engine(c, slot);
  engine_id_ = id;
  Engine* e = engine_for(id);
  if (!e) {
    std::fill(&out[0], &out[size], 0.0f);
    std::fill(&aux[0], &aux[size], 0.0f);
    previous_engine_id_ = id;
    previous_slot_ = slot;
    return;
  }
  if (id != previous_engine_id_ || slot != previous_slot_) {
    // A new slot starts its engine afresh; a 6-op FM slot loads its DX7 bank (the build's
    // own, or Plaits' bank A, B or C).
    const uint8_t* data = NULL;
    if (id == E_SIX_OP_1 || id == E_SIX_OP_2 || id == E_SIX_OP_3)
      data = slot < MAX_SLOTS && c.has_fm_bank[slot] ? c.fm_bank[slot] : fm_patches_table[id - E_SIX_OP_1];
    previous_slot_ = slot;
    e->LoadUserData(data);
    e->Reset();
    limiter_[0].Init();
    limiter_[1].Init();
    previous_engine_id_ = id;
  }
  const ChordTable* table = c.n_tables
      ? &c.table[std::min(std::max(settings.table, 0), c.n_tables - 1)] : NULL;
  // Mates 1.2: only the playing engine takes the table. Every engine shares one RAM, and
  // a chord bank writes its ratios into it when its table changes, so telling the others
  // wrote over the playing engine (the wavetable engine's wave pointers: a crash). An
  // engine that starts playing builds its chords afresh in Reset(), and here.
  if (e == &chords_) chords_.set_chord_table(table);
  else if (e == &string_machine_) string_machine_.set_chord_table(table);
  else if (e == &chiptune_) chiptune_.set_chord_table(table);
  else if (e == &supersaw_) supersaw_.set_chord_table(table);
  else if (e == &wave_para_) wave_para_.set_chord_table(table);
  else if (e == &helix_) helix_.set_chord_table(table);

  EngineParameters p;
  const bool rising_edge = trigger_state_ && !previous_trigger_state;
  const float note = (modulations.note + previous_note_) * 0.5f;
  previous_note_ = modulations.note;
  bool enveloped;
  float out_gain, aux_gain;
  post_settings(id, &enveloped, &out_gain, &aux_gain);

  if (modulations.trigger_patched) {
    p.trigger = (rising_edge ? TRIGGER_RISING_EDGE : TRIGGER_LOW) |
                (trigger_state_ ? TRIGGER_HIGH : TRIGGER_LOW);
  } else {
    p.trigger = TRIGGER_UNPATCHED;
  }

  const float short_decay = (200.0f * kBlockSize) / kSampleRate * SemitonesToRatio(-96.0f * patch.decay);
  decay_envelope_.Process(short_decay * 2.0f);

  float compressed_level = 1.3f * modulations.level / (0.3f + fabsf(modulations.level));
  CONSTRAIN(compressed_level, 0.0f, 1.0f);
  p.accent = modulations.level_patched ? compressed_level : 0.8f;
  const bool use_internal_envelope = modulations.trigger_patched;

  p.harmonics = patch.harmonics + modulations.harmonics;
  CONSTRAIN(p.harmonics, 0.0f, 1.0f);

  float internal_envelope_amplitude = 1.0f;
  float internal_envelope_amplitude_timbre = 1.0f;
  if (id == E_SPEECH) {
    internal_envelope_amplitude = 2.0f - p.harmonics * 6.0f;
    CONSTRAIN(internal_envelope_amplitude, 0.0f, 1.0f);
    speech_.set_prosody_amount(!modulations.trigger_patched || modulations.frequency_patched
                                   ? 0.0f : patch.frequency_modulation_amount);
    speech_.set_speed(!modulations.trigger_patched || modulations.morph_patched
                          ? 0.0f : patch.morph_modulation_amount);
  } else if (id == E_CHIPTUNE) {
    if (modulations.trigger_patched && !modulations.timbre_patched) {
      internal_envelope_amplitude_timbre = 0.0f;
      chiptune_.set_envelope_shape(patch.timbre_modulation_amount);
    } else {
      chiptune_.set_envelope_shape(ChiptuneEngine::NO_ENVELOPE);
    }
  }

  p.note = ApplyModulations(patch.note + note, patch.frequency_modulation_amount,
                            modulations.frequency_patched, modulations.frequency,
                            use_internal_envelope,
                            internal_envelope_amplitude * decay_envelope_.value() *
                                decay_envelope_.value() * 48.0f,
                            1.0f, -119.0f, 120.0f);
  p.timbre = ApplyModulations(patch.timbre, patch.timbre_modulation_amount,
                              modulations.timbre_patched, modulations.timbre,
                              use_internal_envelope,
                              internal_envelope_amplitude_timbre * decay_envelope_.value(),
                              0.0f, 0.0f, 1.0f);
  p.morph = ApplyModulations(patch.morph, patch.morph_modulation_amount,
                             modulations.morph_patched, modulations.morph,
                             use_internal_envelope,
                             internal_envelope_amplitude * decay_envelope_.value(),
                             0.0f, 0.0f, 1.0f);
  p.twist = settings.twist;
  CONSTRAIN(p.twist, 0.0f, 1.0f);
  // Stereo: OUT and AUX become left and right. An engine the build gave a stereo render
  // draws its own pair; any other plays OUT left and AUX right, unchanged.
  const bool stereo = settings.aux_mode == AUX_STEREO;
  p.stereo = stereo && (((c.stereo >> id) & 1) || id >= E_RINGS_MODAL);   // Rings is always stereo
  stereo_ = stereo;

  if (id >= E_RINGS_MODAL) rings_.set_voices(settings.voices);
  bool already_enveloped = enveloped;
  e->Render(p, out, aux, size, &already_enveloped);

  if (stereo) aux_gain = out_gain;   // a pair: both sides alike

  const bool lpg_bypass = already_enveloped || (!modulations.level_patched && !modulations.trigger_patched);
  // Mates: the suboscillator has no envelope of its own, so it always goes through the
  // low-pass gate, even behind an engine that shapes its own decay (drums, modal, Rings).
  const bool sub_gated = settings.aux_mode == AUX_SUB &&
      (modulations.level_patched || modulations.trigger_patched);
  if (!lpg_bypass || sub_gated) {
    const float hf = patch.lpg_colour;
    const float decay_tail = (20.0f * kBlockSize) / kSampleRate *
        SemitonesToRatio(-72.0f * patch.decay + 12.0f * hf) - short_decay;
    if (modulations.level_patched) {
      lpg_envelope_.ProcessLP(compressed_level, short_decay, decay_tail, hf);
    } else {
      const float attack = NoteToFrequency(p.note) * float(kBlockSize) * 2.0f;
      lpg_envelope_.ProcessPing(attack, short_decay, decay_tail, hf);
    }
  } else {
    lpg_envelope_.Init();
  }

  // The suboscillator replaces AUX: a square or sine at the note, an octave or two down.
  if (settings.aux_mode == AUX_SUB) {
    const int mode = std::min(std::max(settings.sub_mode, 0), 5);
    const float ratio = mode % 3 == 0 ? 1.0f : (mode % 3 == 1 ? 0.5f : 0.25f);
    const float f = std::min(NoteToFrequency(p.note) * ratio, 0.25f);
    const bool sine = mode >= 3;
    for (size_t i = 0; i < size; ++i) {
      float this_s = sub_next_;
      sub_next_ = 0.0f;
      sub_phase_ += f;
      if (sub_phase_ >= 1.0f) {
        sub_phase_ -= 1.0f;
        if (!sine) {
          const float t = sub_phase_ / f;
          this_s += 2.0f * ThisBlepSample(t);
          sub_next_ += 2.0f * NextBlepSample(t);
        }
      }
      if (!sine && sub_phase_ >= 0.5f && sub_phase_ - f < 0.5f) {
        const float t = (sub_phase_ - 0.5f) / f;
        this_s -= 2.0f * ThisBlepSample(t);
        sub_next_ -= 2.0f * NextBlepSample(t);
      }
      sub_next_ += sine ? Sine(sub_phase_) : (sub_phase_ < 0.5f ? 1.0f : -1.0f);
      aux[i] = this_s * 0.5f;
    }
    aux_gain = 1.0f;
  }

  const float gains[2] = { out_gain, aux_gain };
  float* buffers[2] = { out, aux };
  for (int ch = 0; ch < 2; ++ch) {
    float g = gains[ch];
    if (g < 0.0f) {
      limiter_[ch].Process(-g, buffers[ch], size);
      g = 1.0f;
    }
    g *= settings.velocity_gain;
    if (!lpg_bypass || (ch == 1 && sub_gated)) {
      lpg_[ch].Process(g * lpg_envelope_.gain(), lpg_envelope_.frequency(),
                       lpg_envelope_.hf_bleed(), buffers[ch], size);
    } else {
      float* b = buffers[ch];
      for (size_t i = 0; i < size; ++i) b[i] *= g;
    }
  }
}

}  // namespace palette
