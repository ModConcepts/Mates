/* RIPLE: a 4-pole filter after Mutable Instruments Ripples, for Tings.
 *
 * Ripples is an analog module (no firmware), so this is a model of its behaviour, written for
 * Tings, not a port: four one-pole low-pass stages in a cascade with resonance feedback
 * around all four, tapped the way Ripples' outputs are:
 *   LP4: the fourth stage (24 dB/oct), LP2: the second stage (12 dB/oct),
 *   BP2: twice the difference of the first two stages, HP2: what is left of the input after
 *   the first two stages (as on Ripples v2).
 * The stages are solved exactly each sample (zero-delay feedback, Zavalishin's topology
 * preserving transform), so the filter stays in tune and stable to self-oscillation. Drive
 * saturates the input and the feedback path softly, which is where an OTA filter's growl
 * and its loss of bass at high resonance come from.
 */
#ifndef TINGS_RIPPLE_H
#define TINGS_RIPPLE_H

#include <math.h>

namespace tings {

enum { RIPLE_BP2 = 0, RIPLE_LP2 = 1, RIPLE_LP4 = 2, RIPLE_HP2 = 3 };

/* A cheap, smooth saturation: tanh's shape near zero, bounded at +/-1. */
inline float riple_sat(float x) {
    if (x > 3.f) return 1.f;
    if (x < -3.f) return -1.f;
    float x2 = x * x;
    return x * (27.f + x2) / (27.f + 9.f * x2);
}

class Riple {
public:
    void init(float sample_rate) {
        fs_ = sample_rate;
        for (int i = 0; i < 4; i++) s_[i] = 0.f;
        g_ = g_target_ = tanf(3.14159265f * 1000.f / fs_);
        k_ = k_target_ = 0.f;
    }

    /* Set the cutoff (Hz) and resonance (0..1, self-oscillation near 1) for the next block of
     * n samples; the coefficients move linearly across the block. */
    void set(float cutoff, float resonance, int n) {
        float fc = cutoff < 16.f ? 16.f : cutoff > 0.42f * fs_ ? 0.42f * fs_ : cutoff;
        g_target_ = tanf(3.14159265f * fc / fs_);
        float r = resonance < 0.f ? 0.f : resonance > 1.f ? 1.f : resonance;
        k_target_ = 4.25f * r;
        dg_ = (g_target_ - g_) / (float)n;
        dk_ = (k_target_ - k_) / (float)n;
    }

    /* One sample. drive: input gain (1 = unity). mode: RIPLE_*. */
    inline float process(float x, float drive, int mode) {
        g_ += dg_;
        k_ += dk_;
        const float g = g_, k = k_;
        const float G = g / (1.f + g);          /* one-pole TPT gain */
        /* Each stage: y = G * v + S, with S = s / (1 + g) its state contribution. */
        float S1 = s_[0] / (1.f + g), S2 = s_[1] / (1.f + g), S3 = s_[2] / (1.f + g), S4 = s_[3] / (1.f + g);
        float Sig = G * G * G * S1 + G * G * S2 + G * S3 + S4;
        float G4 = G * G * G * G;
        /* Drive pushes the input into saturation without making it louder; the passband
         * loss that comes with resonance is partly made up. */
        float in = riple_sat(x * drive) / drive * (1.f + 0.65f * k);
        /* u = in - k * y4, solved for y4 = G4 * u + Sig; the feedback is softly saturated. */
        float u = (in - k * riple_sat(Sig)) / (1.f + k * G4);
        float y1 = stage(0, u, G);
        float y2 = stage(1, y1, G);
        float y3 = stage(2, y2, G);
        float y4 = stage(3, y3, G);
        float y;
        switch (mode) {
        case RIPLE_BP2: y = 2.f * (y1 - y2); break;
        case RIPLE_LP2: y = y2; break;
        case RIPLE_HP2: y = u - 2.f * y1 + y2; break;
        default: y = y4; break;
        }
        /* A soft ceiling, so resonant peaks and self-oscillation stay near full scale. */
        return 1.25f * riple_sat(y * 0.8f);
    }

private:
    inline float stage(int i, float v, float G) {
        float w = (v - s_[i]) * G;
        float y = w + s_[i];
        float ns = y + w;
        s_[i] = (ns > -1e-20f && ns < 1e-20f) ? 0.f : ns;
        return y;
    }

    float fs_ = 44100.f;
    float s_[4];
    float g_, g_target_, dg_ = 0.f;
    float k_, k_target_, dk_ = 0.f;
};

}  // namespace tings

#endif
