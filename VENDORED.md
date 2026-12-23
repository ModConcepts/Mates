# Vendored code

`src/plaits` and `src/stmlib` are a cut of Emilie Gillet's Plaits macro oscillator and the pieces of stmlib it needs; `src/braids/resources.{h,cc}` are Braids' tables (for Wave Scan's waves). The rest of the eurorack tree (drivers, the hardware UI, the other modules) is not included.

| tree | commit |
| --- | --- |
| [pichenettes/eurorack](https://github.com/pichenettes/eurorack) | `f4cfa7697095a28d292bff758beb51deb49b5a86` |
| [pichenettes/stmlib](https://github.com/pichenettes/stmlib) | `d18def816c51d1da0c108236928b2bbd25c17481` |

Both are MIT. The copyright notice stays at the top of each file.

## Plaits: changes from that commit

Mates plays Plaits Palette builds (see below), which add a fourth control (TWIST), a stereo output and runtime chord tables. These changes, each marked `Mates:` in the source, are the only ones:

- `plaits/dsp/engine/engine.h`: `EngineParameters` gains `twist` (0.5 at noon) and `stereo`.
- TWIST on eleven engines, each the stock sound at noon: `virtual_analog_engine.cc` (square / saw balance), `phase_distortion_engine.cc` (modulator ratio), `chord_engine.cc` (voice-group balance), `modal_voice.{h,cc}` (exciter resonance), `string_voice.{h,cc}` (excitation length), `string_machine_engine.cc` (ensemble), `wave_terrain_engine.cc` (Y offset), `virtual_analog_vcf_engine.cc` (drive), `grain_engine.cc` (carrier bleed), `waveshaping_engine.cc` (folder symmetry), `particle_engine.cc` (diffusion).
- Stereo renders for the engines Palette gives stereo: Virtual Analog (square and saw panned apart), Chords (alternate voices left and right), Modal Resonator (`resonator.{h,cc}`: even modes left, odd right; `modal_engine.cc` allocates a second scratch block for it) and Inharmonic String (the three strings at fixed places).
- `chords/chord_bank.{h,cc}`: `set_table()` plays a Palette chord table (up to 32 chords; the arpeggiator's note count is the table's); `chord_engine.h`, `string_machine_engine.h` and `chiptune_engine.h` pass it on. `chord_engine.cc` reads its 15 waves from the build's wave line.

Plaits' `Voice` (`plaits/dsp/voice.{h,cc}`) is kept for reference but not compiled: `src/palette/palette_voice.cc` is a copy of its trigger, envelope, low-pass gate and per-engine gains around the build's slots. The lookup tables stay at the module's rate; the plugin renders in the module's 12-sample blocks at its corrected 47872.34 Hz and resamples to 44100.

`src/stmlib/utils/random.cc` is the one-line definition of `Random::rng_state_` (seed `0x21`), the same file Tings vendors. `src/stmlib/dsp/limiter.h`, `polyblep.h`, `rsqrt.h` and `utils/buffer_allocator.h` are the stmlib headers Plaits needs beyond Tings', copied unchanged from the stmlib commit above.

The trees sit directly in `src/` because Akai's MPC Plugin SDK build gives a project one include path, `src/`, and the sources include each other as `plaits/...` and `stmlib/...`. That build compiles only the `.cpp` files directly in `src/`, so each vendored `.cc` is included from its own file (`src/plaits_*.cpp`, `src/braids_tables.cpp`). Every target compiles this code with `TEST` defined, which selects stmlib's portable C paths instead of ARM32 assembly.

## Rings (src/rings)

Tings' copy of Rings (Emilie Gillet, MIT; see Tings' VENDORED.md for its changes: 44.1 kHz, 16-sample blocks), played by `src/palette/palette_rings.cc` as Mates' Rings bank. One change for Mates, marked `Mates:`: `rings/dsp/part.{h,cc}` gain `set_mode_limit()`, which caps the modal model's modes when several Mates voices each run a Rings. Each `.cc` is compiled from its own `src/rings_*.cpp`.

## Plaits Palette (src/palette)

Not vendored. [Plaits Palette](https://rubato.audio/plaits-palette/) by Rubato Audio builds custom Plaits firmware; Mates uses none of its code. `src/palette/palette_config.cc` reads the configuration files Palette saves (`.plaits-palette.json`); `src/palette/palette_engines.cc` holds Mates' own versions of the Palette engines that are not stock Plaits, written from Palette's field guide (what each knob does and what OUT and AUX carry), under Mates' own licence. Two tables in them come from Mutable Instruments' code (MIT, Emilie Gillet): Braids' wavetable definitions and wave line (`palette_braids_tables.h`, from `braids/digital_oscillator.cc`) and Plaits' naive speech formants (in `palette_engines.cc`, from `plaits/dsp/speech/naive_speech_synth.cc`). `design/data/builtin.plaits-palette.json` is stock Plaits as Palette saves it. Your own builds go in `palette/`, which git leaves out.

## Beads reverb (src/beads)

`src/beads/dsp/frame.h`, `src/beads/dsp/limiter.h`, `src/beads/dsp/fx/fx_engine.h` and `src/beads/dsp/fx/reverb.h` are copied unchanged from Mutable Instruments' eurorack repository (https://github.com/pichenettes/eurorack, beads/, commit f4cfa76, 2026-10-12). Copyright 2014 Emilie Gillet, MIT licence (the notice is at the top of each file). They are header-only and are compiled through `mates_core.h`; they use the vendored stmlib. Mates plays the reverb with Beads' own REVERB-knob mapping in its clean quality (see `run_block` in `mates_core.h`).

## Beads granular processor (src/beads, src/tings_grain.h)

The rest of `src/beads` is copied unchanged from the same commit of Mutable Instruments' eurorack repository (https://github.com/pichenettes/eurorack, beads/, commit f4cfa76), copyright Emilie Gillet, MIT licence (the notice is at the top of each file): `dsp/granular_processor.h` and what it uses (`granular_player.h`, `delay_granular_player.h`, `grain.h`, `delay_grain.h`, `grain_envelope.h`, `delay_line.h`, `multitap_delay.h`, `tap.h`, `randomized_parameter.h`, `sample_rate_conversion_filters.h`, `sine_oscillator.h`, `voice_stealing_envelope.h`, `fx/wow_and_flutter.h`), the grain triggers and delay mode (`trigger_generator.{h,cc}`, `delay_controller.{h,cc}`, `delay_clock.{h,cc}`), `mu_law.{h,cc}` and `resources.{h,cc}`. The `.cc` files are compiled by being included from `Mates.cpp`. One change for Mates (1.4), marked `Mates:`: `delay_controller.cc` keeps a delay slice at least one sample long, which stops a division by zero (a crash) before the delay clock has measured an interval.

`src/tings_grain.h` is Beads' `dsp/processor.{h,cc}` cut down for Tings, under the same MIT licence and credit. It keeps the four quality modes, the grain trigger generator, the delay mode, the dry/wet law and the dirty-tape wow and flutter line for line, and leaves out the limiter before the reverb, the reverb and the output limiter, which Tings already has after GRAIN. Because the host rate is fixed, the digital and vintage qualities run at the host rate and the tape qualities at half of it through Beads' own 2:1 resampler (the module's non-`ENABLE_HARDWARE_24K` path). Beads' input gain control is not used; the output is lifted by 4/3 so that fully dry is unity gain. Beads' pot laws for PITCH and the four amount knobs (`cv_reader.h`) are reproduced in `mates_core.h`.

The granular processor needs three stmlib headers that Plaits and Marbles did not: `src/stmlib/dsp/sample_rate_converter.h`, `src/stmlib/dsp/hysteresis_filter.h` and `src/stmlib/utils/dsp.h`, copied unchanged from https://github.com/pichenettes/stmlib (commit d18def8), MIT.

## Marbles (src/marbles) and stmlib additions

`src/marbles/random/`, `src/marbles/ramp/` and `src/marbles/resources.{h,cc}` are copied unchanged from Mutable Instruments' eurorack repository (https://github.com/pichenettes/eurorack, marbles/, commit f4cfa76), copyright Emilie Gillet, MIT licence (the notice is at the top of each file). They are compiled by being included from `Mates.cpp`. `src/tings_marbles.h` connects them to Tings the way `marbles/marbles.cc` connects them to the module, and copies Marbles' preset scales (`settings.cc`) and deja vu loop lengths (`marbles.cc`).

Marbles needs three stmlib headers that Plaits did not: `src/stmlib/dsp/hysteresis_quantizer.h`, `src/stmlib/utils/gate_flags.h` and `src/stmlib/utils/ring_buffer.h`, copied unchanged from https://github.com/pichenettes/stmlib (commit d18def8), MIT. The rest of `src/stmlib` is identical to that commit.

Tings uses Beads' limiter the way Beads does: before the reverb and on the output, with Beads' settings (`reset` in `mates_core.h`).

## RIPLE (src/tings_ripple.h)

Not vendored: Mutable Instruments Ripples is an analog module with no firmware. `tings_ripple.h` is a model written for Tings (a 4-pole zero-delay-feedback cascade with saturating feedback, tapped as Ripples' BP2 / LP2 / LP4 outputs and v2's HP2), under Tings' own licence.
