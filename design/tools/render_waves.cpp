// Draws the data for MOSC's waveform pictures: every engine Mates knows, at 3 TIMBRE x 3
// MORPH settings (HARMONICS and TWIST at noon), OUT and AUX, at A2, from the engines
// themselves. Writes design/data/mosc2_waves.f32: E_COUNT x 3 x 3 x 2 x 1536 floats.
// Built and run by design/render_waves.sh (on a computer, not part of the plugin).
#define TEST 1
#include <stdio.h>
#include <string.h>
#include "palette/palette_voice.h"

int main(int argc, char** argv) {
  const char* path = argc > 1 ? argv[1] : "mosc2_waves.f32";
  static palette::Voice voice;
  static uint8_t ram[16384];
  stmlib::BufferAllocator allocator(ram, sizeof ram);
  voice.Init(&allocator);
  const int N = 1536, skip = 4800;
  FILE* f = fopen(path, "wb");
  if (!f) return 1;
  static float out[plaits::kMaxBlockSize], aux[plaits::kMaxBlockSize];
  for (int id = 0; id < palette::E_COUNT; id++) {
    for (int ti = 0; ti < 3; ti++) {
      for (int mi = 0; mi < 3; mi++) {
        static float o[2][1536];
        plaits::Engine* e = voice.engine_for(id);
        if (!e) {
          memset(o, 0, sizeof o);
          fwrite(o, sizeof(float), 2 * N, f);
          continue;
        }
        const uint8_t* data = NULL;
        if (id >= palette::E_SIX_OP_1 && id <= palette::E_SIX_OP_3) data = plaits::fm_patches_table[id - palette::E_SIX_OP_1];
        // engines share RAM: re-init this one
        allocator.Free();
        e->Init(&allocator);
        e->LoadUserData(data);
        e->Reset();
        plaits::EngineParameters p;
        p.note = 45.0f;   // A2
        p.harmonics = 0.5f;
        p.timbre = 0.15f + 0.35f * ti;
        p.morph = 0.15f + 0.35f * mi;
        p.accent = 0.8f;
        p.twist = 0.5f;
        p.stereo = false;
        int n = 0, total = 0;
        while (n < N) {
          p.trigger = total == 0 ? (plaits::TRIGGER_RISING_EDGE | plaits::TRIGGER_HIGH) : plaits::TRIGGER_HIGH;
          bool env = false;
          e->Render(p, out, aux, plaits::kBlockSize, &env);
          for (size_t i = 0; i < plaits::kBlockSize; i++, total++) {
            if (total >= skip && n < N) {
              o[0][n] = out[i];
              o[1][n] = aux[i];
              n++;
            }
          }
        }
        fwrite(o, sizeof(float), 2 * N, f);
      }
    }
  }
  fclose(f);
  printf("wrote %s\n", path);
  return 0;
}
