/* Ripples, modelled from its circuit (Mutable Instruments Ripples v2, PCB v9.0, Emilie Gillet, cc-by-sa).
 *
 * The netlist read from the published board file gives this signal path:
 *
 *   input gain stage: inverting op-amp, 151 k feedback with two BZT585B3V3 zeners across it
 *                     (soft clipping near 3 V); FILTER_IN = -h(gain * in)
 *   four poles:       V2164 VCA cells into 220 pF integrators, 33.2 k in and 33.2 k round each
 *                     stage: dL_k/dt = -wc (L_k-1 + L_k), so every stage inverts.
 *   resonance:        an LM13700 cell (no linearising diodes) takes FILTER_IN (AC coupled)
 *                     minus LP4, both through 33.2 k / 1.5 k dividers, and adds
 *                     Iabc tanh(vd / 2Vt) to the first stage's input current. Because the input
 *                     goes through it too, the passband keeps its level at any resonance; the
 *                     tanh is where the resonance saturates and self-oscillation settles.
 *   outputs:          BP2 = -100k/33.2k (L1 + L2), BP4 = -100k/16.2k (L2 + 2 L3 + L4),
 *                     HP2 = -51k/33.2k (FILTER_IN + 2 L1 + L2),
 *                     LP  = LP2 or LP4, AC coupled into a second LM13700 VCA (100 k / 1.5 k,
 *                     Iabc 179 uA unpatched) and a 68 k transimpedance stage.
 *                     Each output op-amp has 22 pF across its feedback resistor, and +/-11 V rails.
 *
 * In volts throughout, 1.0 in = 5 V at the input jack. Each output is scaled back so a full-scale
 * signal through the passband comes out at about full scale whatever the drive.
 *
 * HQ runs the circuit at 4x the host rate (125-tap polyphase FIR up and down, 31 samples of
 * latency) and solves the resonance loop each sample (four Newton steps on the one unknown,
 * LP4). ECO runs it at 2x (31-tap filters, 15 samples of latency) with two Newton steps.
 */
#ifndef MATES_RIPPLES_CIRCUIT_H
#define MATES_RIPPLES_CIRCUIT_H

#include <math.h>

namespace mates {

enum { RPC_BP2 = 0, RPC_LP2 = 1, RPC_LP4 = 2, RPC_HP2 = 3, RPC_BP4 = 4 };

/* tanh to about 2e-7 with a clamp; smooth enough for Newton. */
inline float rpc_tanh(float x) {
    if (x > 9.f) return 1.f;
    if (x < -9.f) return -1.f;
    float x2 = x * x;
    float p = x * (135135.f + x2 * (17325.f + x2 * (378.f + x2)));
    float q = 135135.f + x2 * (62370.f + x2 * (3150.f + x2 * 28.f));
    float y = p / q;
    return y > 1.f ? 1.f : y < -1.f ? -1.f : y;
}

/* The input gain stage's zener clamp, as a table: h(u) for u >= 0, the output (V) of the
 * inverting stage when its ideal output would be u (V). Solved once from the diode equations. */
class ZenerClamp {
public:
    enum { N = 1024 };
    void init() {
        const double vt = 0.025852, rf = 151e3;
        double h = 0.0;
        for (int i = 0; i <= N; i++) {
            double u = UMAX * i / N;
            /* h / rf + iz(h) = u / rf ; iz through the D6 (forward) + D5 (breakdown) pair */
            for (int it = 0; it < 100; it++) {
                double iz, diz;
                pair(h, vt, &iz, &diz);
                double f = h / rf + iz - u / rf, df = 1.0 / rf + diz;
                double step = f / df;
                if (step > 0.2) step = 0.2;
                if (step < -0.2) step = -0.2;
                h -= step;
                if (fabs(step) < 1e-12) break;
            }
            tab_[i] = (float)h;
        }
    }
    inline float operator()(float u) const {
        float a = u < 0.f ? -u : u;
        float p = a * ((float)N / UMAX);
        int i = (int)p;
        float y;
        if (i >= N) y = tab_[N] + (a - UMAX) * 1e-4f;
        else { float f = p - (float)i; y = tab_[i] + (tab_[i + 1] - tab_[i]) * f; }
        return u < 0.f ? -y : y;
    }

private:
    static constexpr float UMAX = 40.f;
    /* current through the zener pair at voltage v across it, and its derivative */
    static void pair(double v, double vt, double *i, double *di) {
        /* the two diodes in series carry the same current: find D6's share of v */
        double lo = 0.0, hi = v;
        for (int it = 0; it < 80; it++) {
            double m = 0.5 * (lo + hi);
            double i6 = dz(m, vt, nullptr), i5 = -dz(m - v, vt, nullptr);
            if (i6 > i5) hi = m; else lo = m;
        }
        double m = 0.5 * (lo + hi), g6, g5;
        *i = dz(m, vt, &g6);
        dz(m - v, vt, &g5);
        *di = g6 * g5 / (g6 + g5 + 1e-30);
    }
    /* BZT585B3V3: forward Is 1e-11, n 1.6; breakdown 5 mA at 3.3 V, knee nz 8 (as the reference) */
    static double dz(double v, double vt, double *g) {
        double e = v / (1.6 * vt);
        if (e > 80) e = 80;
        double ex = exp(e), i = 1e-11 * (ex - 1), gg = 1e-11 * ex / (1.6 * vt) + 1e-12;
        double r = (-v - 3.3) / (8.0 * vt);
        if (r > 80) r = 80;
        double er = 5e-3 * exp(r);
        i -= er;
        gg += er / (8.0 * vt);
        if (g) *g = gg;
        return i;
    }
    float tab_[N + 1];
};

class RipplesCircuit {
public:
    void init(float fs) {
        fs_ = fs;
        clamp_.init();
        for (int i = 0; i < 4; i++) s_[i] = 0.f;
        hp_in_ = hp_lp_ = 0.f;
        y4_ = 0.f;
        p_bp_ = p_hp_ = p_lp_ = 0.f;
        hq_ = true;
        set_rate();
        g_ = g_t_ = 0.1f;
        c_ = c_t_ = 0.f;
        gain_ = gain_t_ = 0.3f;
        dg_ = dc_ = dgain_ = 0.f;
    }

    void set_quality(bool hq) {
        if (hq == hq_) return;
        hq_ = hq;
        set_rate();
        /* keep the cutoff where it was, at the new rate */
        g_ = g_t_ = tanf(atanf(g_t_) * (hq ? 0.5f : 2.f));
        dg_ = 0.f;
    }
    bool hq() const { return hq_; }
    /* host samples of delay through the filter */
    int latency() const { return hq_ ? 31 : 15; }

    /* cutoff (Hz), resonance 0..1 (the panel knob), drive 0..1, for the next n host samples */
    void set(float hz, float res, float drive, int n) {
        float fc = hz < 16.f ? 16.f : hz > 22000.f ? 22000.f : hz;
        float lim = 0.45f * fsr_;
        if (fc > lim) fc = lim;
        g_t_ = tanf(3.14159265f * fc / fsr_);
        /* resonance pot (10 k from +10 V to 0 V) loaded by 51 k into the V-I converter's
         * virtual ground; Ic = alpha Ve / 51 k is the OTA's Iabc; c = 33.2 k Iabc */
        float r = res < 0.f ? 0.f : res > 1.f ? 1.f : res;
        float x = 1.f - r;                               /* fraction of the track from +10 V */
        float a = x * 10e3f + 1e-3f, b = (1.f - x) * 10e3f + 1e-3f;
        float vw = (10.f / a) / (1.f / a + 1.f / b + 1.f / 51e3f);
        c_t_ = 33.2e3f * 0.9934f * vw / 51e3f;
        float d = drive < 0.f ? 0.f : drive > 1.f ? 1.f : drive;
        gain_t_ = 0.3f * powf(10.f, d);
        int ns = n * os_;
        dg_ = (g_t_ - g_) / (float)ns;
        dc_ = (c_t_ - c_) / (float)ns;
        dgain_ = (gain_t_ - gain_) / (float)ns;
    }

    /* volts at the output jack per unit of the normalised output (for tests) */
    float scale(int mode) const {
        return 5.f * out_gain(mode) * clamp_(gain_t_ * 5.f) * 0.2f;
    }

    /* One host sample. mode: RPC_*. Returns the output, about unity gain in the passband. */
    inline float process(float in, int mode) {
        /* polyphase interpolation, the circuit at os_ x fs, polyphase decimation */
        const int os = os_, taps = taps_, L = taps * os;
        up_[upi_] = in;
        float y = 0.f;
        for (int ph = 0; ph < os; ph++) {
            float v = 0.f;
            const float *h = fir_ + ph;
            int k = upi_;
            for (int t = 0; t < taps; t++) {
                v += h[t * os] * up_[k];
                k = k == 0 ? taps - 1 : k - 1;
            }
            float o = core(v * (float)os, mode);
            dn_[dni_] = o;
            dn_[dni_ + L] = o;
            dni_ = dni_ + 1 == L ? 0 : dni_ + 1;
            if (ph == 0) {   /* decimate: the last L samples, oldest first, start at dni_ */
                const float *buf = dn_ + dni_;
                float acc = 0.f;
                for (int t = 0; t < L; t++) acc += fir2_[t] * buf[t];
                y = acc;
            }
        }
        upi_ = upi_ + 1 == taps ? 0 : upi_ + 1;
        return y;
    }

private:
    enum { MAXL = 128 };

    /* each output's gain per volt of -FILTER_IN in the passband (BP: at the centre) */
    static float out_gain(int mode) {
        return mode == RPC_BP2 ? -1.506024f : mode == RPC_BP4 ? 1.543210f : mode == RPC_HP2 ? 1.536145f : 3.478524f;
    }

    void set_rate() {
        /* HQ: 4x, 125-tap filters (32 per phase); ECO: 2x, 31-tap filters (16 per phase) */
        os_ = hq_ ? 4 : 2;
        taps_ = hq_ ? 32 : 16;
        fsr_ = fs_ * (float)os_;
        make_fir();
        for (int i = 0; i < MAXL; i++) up_[i] = 0.f;
        for (int i = 0; i < 2 * MAXL; i++) dn_[i] = 0.f;
        upi_ = dni_ = 0;
        /* the AC couplings: C16 into the OTA (34.7 k, 4.7 uF), C17 into the LP VCA (101.5 k, 4.7 uF) */
        k_hp_in_ = tanf(3.14159265f * 0.9758f / fsr_);
        k_hp_lp_ = tanf(3.14159265f * 0.3336f / fsr_);
        /* the output op-amps' 22 pF poles */
        pole(&a_bp_, 72.34e3f);
        pole(&a_hp_, 141.84e3f);
        pole(&a_lp_, 106.39e3f);
    }
    void pole(float *a, float hz) {
        if (hz >= 0.45f * fsr_) { *a = 1.f; return; }
        float g = tanf(3.14159265f * hz / fsr_);
        *a = g / (1.f + g);
    }

    void make_fir() {
        /* Kaiser-windowed sinc, cutoff 0.5 fs (host), P taps in a taps_ * os_ frame. The P - 1
         * taps of delay, twice, at os_ x make the latency (P - 1) / os_ host samples. */
        const int L = taps_ * os_, P = hq_ ? 125 : 31;
        const double beta = hq_ ? 7.9 : 6.0;
        double sum = 0;
        for (int i = 0; i < L; i++) {
            double s = 0;
            if (i < P) {
                double t = (i - (P - 1) / 2.0) / os_;
                s = fabs(t) < 1e-9 ? 1.0 : sin(3.14159265358979 * t) / (3.14159265358979 * t);
                s *= kaiser(i, P, beta);
            }
            fir_[i] = (float)s;
            sum += s;
        }
        for (int i = 0; i < L; i++) fir_[i] = (float)(fir_[i] / sum);
        for (int i = 0; i < L; i++) fir2_[i] = fir_[L - 1 - i];
    }
    static double kaiser(int n, int L, double beta) {
        double r = 2.0 * n / (L - 1) - 1.0;
        return bessel0(beta * sqrt(1 - r * r)) / bessel0(beta);
    }
    static double bessel0(double x) {
        double s = 1, t = 1;
        for (int k = 1; k < 30; k++) { t *= (x / (2 * k)) * (x / (2 * k)); s += t; }
        return s;
    }

    /* The circuit at the running rate. */
    inline float core(float in, int mode) {
        g_ += dg_; c_ += dc_; gain_ += dgain_;
        const float g = g_, G = g / (1.f + g), c = c_;
        /* input stage: FILTER_IN = -h(gain * 5 V * in) */
        const float vf = -clamp_(gain_ * 5.f * in);
        /* AC coupling into the OTA (TPT high-pass) */
        float hv = (vf - hp_in_) * k_hp_in_ / (1.f + k_hp_in_);
        float lpv = hv + hp_in_;
        hp_in_ = lpv + hv;
        const float vac = vf - lpv;
        /* the resonance loop: y0 = vf + c tanh(a (vac - y4)), y4 = G^4 y0 + S */
        const float a = 0.836073f;                       /* (1.5 / 34.7) / (2 Vt) per volt */
        const float i1 = 1.f / (1.f + g);
        const float S1 = s_[0] * i1, S2 = s_[1] * i1, S3 = s_[2] * i1, S4 = s_[3] * i1;
        const float G2 = G * G, G4 = G2 * G2;
        const float Sig = G2 * G * S1 + G2 * S2 + G * S3 + S4;
        float y = y4_;
        const int iters = hq_ ? 4 : 2;
        for (int it = 0; it < iters; it++) {
            float t = rpc_tanh(a * (vac - y));
            float F = y - G4 * (vf + c * t) - Sig;
            float dF = 1.f + G4 * c * a * (1.f - t * t);
            y -= F / dF;
        }
        const float y0 = vf + c * rpc_tanh(a * (vac - y));
        const float y1 = stage(0, y0, G), y2 = stage(1, y1, G), y3 = stage(2, y2, G), y4 = stage(3, y3, G);
        y4_ = y4;
        /* the stages invert: L1 = -y1, L2 = y2, L3 = -y3, L4 = y4 */
        float v;
        switch (mode) {
        case RPC_BP2: v = op(3.012048f * (y1 - y2), &p_bp_, a_bp_); break;
        case RPC_BP4: v = op(-6.172840f * (y2 - 2.f * y3 + y4), &p_bp_, a_bp_); break;
        case RPC_HP2: v = op(-1.536145f * (vf - 2.f * y1 + y2), &p_hp_, a_hp_); break;
        default: {
            float lp = mode == RPC_LP2 ? y2 : y4;
            float hh = (lp - hp_lp_) * k_hp_lp_ / (1.f + k_hp_lp_);
            float l2 = hh + hp_lp_;
            hp_lp_ = l2 + hh;
            float vp = 0.0147783f * (lp - l2);
            v = op(-68e3f * 178.97e-6f * rpc_tanh(vp * 19.3409f), &p_lp_, a_lp_);   /* 1 / (2 Vt) */
        }
        }
        /* scale back: a full-scale input gives h(5 gain) volts at FILTER_IN */
        const float m = clamp_(gain_ * 5.f) * 0.2f;
        return v / (5.f * out_gain(mode) * m);
    }

    /* output op-amp: its 22 pF pole, then its rails */
    inline float op(float v, float *s, float a) {
        float w = (v - *s) * a;
        float y = w + *s;
        *s = y + w;
        return y > 11.f ? 11.f : y < -11.f ? -11.f : y;
    }

    inline float stage(int i, float v, float G) {
        float w = (v - s_[i]) * G;
        float y = w + s_[i];
        float ns = y + w;
        s_[i] = (ns > -1e-20f && ns < 1e-20f) ? 0.f : ns;
        return y;
    }

    ZenerClamp clamp_;
    float fs_ = 44100.f, fsr_ = 44100.f;
    int os_ = 4, taps_ = 32;
    bool hq_ = true;
    float s_[4];
    float y4_;
    float hp_in_, hp_lp_, k_hp_in_, k_hp_lp_;
    float p_bp_, p_hp_, p_lp_, a_bp_, a_hp_, a_lp_;
    float g_, g_t_, dg_, c_, c_t_, dc_, gain_, gain_t_, dgain_;
    float fir_[MAXL], fir2_[MAXL];
    float up_[MAXL], dn_[2 * MAXL];
    int upi_ = 0, dni_ = 0;
};

}  // namespace mates

#endif
