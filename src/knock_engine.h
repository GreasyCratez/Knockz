// knock_engine.h - Knockz DSP: a level-independent transient shaper in the manner of the SPL Transient Designer
// (Differential Envelope Technology), plus a BENT page.
//
// SPDX-License-Identifier: MIT
//
// Header-only and free of the plugin framework so tests/dsp_test.cpp can drive it directly. All DSP is original. The
// maker's manual gives the ranges (ATTACK +-15 dB, SUSTAIN +-24 dB) and the principle; every time constant and curve
// below is our reading and is listed in docs/DESIGN.md.
//
// The principle (the manual's): no threshold. Two pairs of envelope followers watch the same signal and only their
// DIFFERENCE, in dB, drives the VCA, so a hit at -30 dBFS is shaped exactly like one at 0 dBFS.
//   ATTACK pair   A1 follows the signal (instant attack), A2 has a slower attack; both release alike. At the start of
//                 a hit A1 runs ahead of A2: dA = A1/A2 in dB. Gain = ATTACK x min(1, dA / 8 dB).
//   SUSTAIN pair  S1 follows with a short release, S2 with a long one; both attack instantly. While a sound dies away
//                 S2 stays above S1: dS = S2/S1 in dB. Gain = SUSTAIN x min(1, dS / 12 dB).
//   A held, steady note has dA = dS = 0, so it passes untouched: only changes in level are shaped.
//
// Signal path, per channel (one detector for both sides when LINK is on):
//   Both pairs follow one PEAK envelope (instant attack, 12 ms hold, 15 ms release), so a steady tone is a flat line.
//   in -> FOCUS (ours: the detector listens through a low-pass to the left, a high-pass to the right; the audio is
//         never filtered) -> rectify -> the two follower pairs (SPEED, ours, scales every time) -> gain computer at a
//         control rate of 16 samples (log / exp there only); attack gain smoothed 0.3 ms, sustain gain 1 ms (0.1 ms
//         on its way back to 0 dB, so a new hit is not touched by the last one's tail); interpolated per sample
//   wet = in x gain;  ON off = gain 0 dB
//   out = in x (1 - MIX) + wet x MIX   (MIX ours; the 500-series TDx has one)
//      -> x OUTPUT GAIN -> LIMIT (ours: a soft clip above -3 dBFS, transparent below) -> POWER (10 ms fade; off = the
//         input bit for bit)
// BENT (gated by Bend; Bend Off and Bend on with every bend at zero are bit-identical to stock):
//   STAB    the VCA's control line given a spring: the attack boost overshoots and bounces
//   CHOKE   a shorted sustain cap: tails are cut much harder than SUSTAIN can, a gate that chops
//   FLUTTER a cold joint on the follower: the control voltage drops out in random little stutters
//   RIPPLE  the rectifier's smoothing cap pulled: the VCA follows the waveform itself (grainy, buzzy AM)
//   THUMP   control-voltage bleed into the audio: every detected hit adds a low thump
//   STARVE  the VCA on a starved rail: it squashes as the gain rises
//   RECT    the rectifier swapped: Full (stock) / Half (one half-wave: lopsided, flammy) / Hold (a sample-and-hold
//           peak: stepped, chopped)
//
// Realtime: no allocation, no locks; per sample only adds, multiplies, compares and one division (RIPPLE).

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace knk {

constexpr float kPi = 3.14159265358979f;
constexpr int kCR = 16;                   // control-rate step (samples)

// --- parameter laws (shared by the plugin's value text and the tests) -----------------------------------------------
inline float speedMul(float v) { return std::pow(4.0f, std::clamp(v, -100.0f, 100.0f) / 100.0f); }   // x0.25 .. x4
inline float dbToLin(float db) { return std::pow(10.0f, db * 0.05f); }
// FOCUS: -100 .. 0 = the detector's low-pass from 2 kHz down to 60 Hz (blended in), 0 .. +100 = its high-pass from 40 Hz
// up to 4 kHz.
inline float focusHz(float f)
{
    const float t = std::min(1.0f, std::fabs(f) / 100.0f);
    return f < 0.0f ? 2000.0f * std::pow(60.0f / 2000.0f, t) : 40.0f * std::pow(4000.0f / 40.0f, t);
}

// our time constants at SPEED x1 (ms)
constexpr float kHoldMs = 12.0f;          // the peak envelope's hold (longer than half a period of 45 Hz)
constexpr float kPeakRelMs = 15.0f;       // the peak envelope's release after the hold
constexpr float kDeadDb = 0.3f;           // differences below this are left alone
constexpr float kSlowAtkMs = 12.0f;       // A2 attack
constexpr float kAtkRelMs = 60.0f;        // A1 / A2 release
constexpr float kSusFastRelMs = 40.0f;    // S1 release
constexpr float kSusSlowRelMs = 350.0f;   // S2 release
constexpr float kAtkSpanDb = 8.0f;        // dA that reaches the full ATTACK amount
constexpr float kSusSpanDb = 12.0f;       // dS that reaches the full SUSTAIN amount

struct Settings
{
    float outputDb = 0.0f;
    float attackDb = 0.0f, sustainDb = 0.0f;
    bool on = true, link = true, power = true;
    float mix = 100.0f;                   // %
    float speed = 0.0f;                   // -100..100
    float focus = 0.0f;                   // -100..100
    bool limit = true;
    bool bend = false;
    float bStab = 0, bChoke = 0, bFlutter = 0, bRipple = 0, bThump = 0, bStarve = 0;   // 0..100
    int bRect = 0;                        // 0 full, 1 half, 2 hold
};

inline float coefMs(float ms, float fs) { return 1.0f - std::exp(-1.0f / std::max(1e-6f, ms * 0.001f * fs)); }

// soft clip: identity up to t, then a smooth knee towards 1.0
inline float softClip(float x)
{
    constexpr float t = 0.708f;   // -3 dBFS
    const float a = std::fabs(x);
    if (a <= t) return x;
    const float e = (a - t) / (1.0f - t);
    const float y = t + (1.0f - t) * e / (1.0f + e);
    return x < 0.0f ? -y : y;
}

struct Detector
{
    float lp = 0.0f;                      // FOCUS one-pole state
    float p = 0; int hold = 0;            // the held peak envelope both pairs follow
    float a1 = 0, a2 = 0, s1 = 0, s2 = 0; // the follower pairs
    float gA = 0, gS = 0;                 // smoothed attack / sustain gains (dB)
    float holdMax = 0, held = 0; int holdN = 0;   // BENT Hold rectifier
    float gDb = 0.0f;                     // smoothed gain (dB)
    float gFrom = 1.0f, gTo = 1.0f, gStep = 0.0f;   // per-sample interpolation over a control step
    // BENT state
    float sprP = 0, sprV = 0;             // STAB spring
    int cut = 0;                          // FLUTTER drop-out steps left
    float lastDrive = 0;                  // THUMP edge detector
    void reset() { *this = Detector(); }
};

class Engine
{
public:
    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        reset();
    }

    void reset()
    {
        det_[0].reset(); det_[1].reset();
        lp_[0] = lp_[1] = 0.0f;
        thKick_[0] = thKick_[1] = 0.0f;
        outG_ = dbToLin(s_.outputDb);
        pwr_ = s_.power ? 1.0f : 0.0f;
        th1_[0] = th1_[1] = th2_[0] = th2_[1] = 0.0f;
        rng_ = 0x2545F491u;
        primed_ = false;
    }

    void set(const Settings& s)
    {
        s_ = s;
        s_.attackDb = std::clamp(s_.attackDb, -15.0f, 15.0f);
        s_.sustainDb = std::clamp(s_.sustainDb, -24.0f, 24.0f);
        s_.mix = std::clamp(s_.mix, 0.0f, 100.0f);
        s_.bRect = std::clamp(s_.bRect, 0, 2);
        const float sp = speedMul(s_.speed);
        holdN_ = (int)(kHoldMs * 0.001f * fs_);
        rPeak_ = coefMs(kPeakRelMs, fs_);
        aSlow_ = coefMs(kSlowAtkMs * sp, fs_);
        rAtk_ = coefMs(kAtkRelMs * sp, fs_);
        rSusF_ = coefMs(kSusFastRelMs * sp, fs_);
        rSusS_ = coefMs(kSusSlowRelMs * sp, fs_);
        focusAmt_ = std::min(1.0f, std::fabs(s_.focus) / 100.0f);
        focusHp_ = s_.focus > 0.0f;
        focusC_ = 1.0f - std::exp(-2.0f * kPi * focusHz(s_.focus) / fs_);
        smoothA_ = coefMs(0.3f, fs_ / kCR);              // attack gain: 0.3 ms at the control rate
        smoothS_ = coefMs(1.0f, fs_ / kCR);              // sustain gain: 1 ms, and 0.1 ms on its way back to 0 dB
        smoothFast_ = coefMs(0.1f, fs_ / kCR);
        outTarget_ = dbToLin(std::clamp(s_.outputDb, -20.0f, 10.0f));
        outCoef_ = coefMs(10.0f, fs_);
        pwrStep_ = 1.0f / (0.010f * fs_);
        // THUMP resonator: 52 Hz, ~150 ms
        const float w = 2.0f * kPi * 52.0f / fs_;
        thR_ = std::exp(-1.0f / (0.150f * fs_));
        thC_ = 2.0f * thR_ * std::cos(w);
        thIn_ = std::sin(w);
        if (!primed_) { outG_ = outTarget_; pwr_ = s_.power ? 1.0f : 0.0f; primed_ = true; }
    }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const bool bend = s_.bend;
        for (int i0 = 0; i0 < n; i0 += kCR)
        {
            const int m = std::min(kCR, n - i0);
            // fully bypassed and staying so: the input bit for bit
            if (!s_.power && pwr_ <= 0.0f)
            {
                for (int i = i0; i < i0 + m; ++i) { outL[i] = inL[i]; outR[i] = inR[i]; }
                continue;
            }
            const int nDet = s_.link ? 1 : 2;
            // ---- per-sample detection over this step --------------------------------------------------------------
            for (int j = 0; j < m; ++j)
            {
                const int i = i0 + j;
                float r[2];
                for (int c = 0; c < 2; ++c)
                {
                    float x = c == 0 ? inL[i] : inR[i];
                    if (focusAmt_ > 0.0f)
                    {
                        lp_[c] += focusC_ * (x - lp_[c]);
                        const float f = focusHp_ ? x - lp_[c] : lp_[c];
                        x += focusAmt_ * (f - x);
                    }
                    float a = std::fabs(x);
                    if (bend && s_.bRect == 1) a = x > 0.0f ? x * 1.41f : 0.0f;
                    r[c] = a;
                }
                for (int k = 0; k < nDet; ++k)
                {
                    Detector& d = det_[k];
                    float a = s_.link ? std::max(r[0], r[1]) : r[k];
                    if (bend && s_.bRect == 2)
                    {
                        d.holdMax = std::max(d.holdMax, a);
                        if (++d.holdN >= 96) { d.held = d.holdMax; d.holdMax = 0.0f; d.holdN = 0; }
                        a = d.held;
                    }
                    rect_[k][j] = a;
                    // the peak envelope: instant attack, held for one low-frequency period, then a short release,
                    // so a steady tone gives a flat line (no ripple for the pairs to mistake for a change in level)
                    if (a >= d.p) { d.p = a; d.hold = holdN_; }
                    else if (d.hold > 0) --d.hold;
                    else d.p += rPeak_ * (a - d.p);
                    const float e = d.p;
                    if (e > d.a1) d.a1 = e; else d.a1 += rAtk_ * (e - d.a1);
                    d.a2 += (e > d.a2 ? aSlow_ : rAtk_) * (e - d.a2);
                    if (e > d.s1) d.s1 = e; else d.s1 += rSusF_ * (e - d.s1);
                    if (e > d.s2) d.s2 = e; else d.s2 += rSusS_ * (e - d.s2);
                }
            }
            // ---- control step: the gain computer ------------------------------------------------------------------
            for (int k = 0; k < nDet; ++k) controlStep(k, m, bend);
            // ---- audio over this step -----------------------------------------------------------------------------
            const float mix = s_.mix * 0.01f;
            for (int j = 0; j < m; ++j)
            {
                const int i = i0 + j;
                outG_ += outCoef_ * (outTarget_ - outG_);
                if (s_.power) pwr_ = std::min(1.0f, pwr_ + pwrStep_); else pwr_ = std::max(0.0f, pwr_ - pwrStep_);
                if (bend && s_.bThump > 0.0f)
                {
                    for (int k = 0; k < nDet; ++k)
                    {
                        // the resonator rings from the step's kick (set in controlStep)
                        const float y = thC_ * th1_[k] - thR_ * thR_ * th2_[k] + thKick_[k] * thIn_;
                        thKick_[k] = 0.0f;
                        th2_[k] = th1_[k]; th1_[k] = y;
                    }
                }
                float xs[2] = { inL[i], inR[i] };
                float ys[2];
                for (int c = 0; c < 2; ++c)
                {
                    const int k = s_.link ? 0 : c;
                    Detector& d = det_[k];
                    float g = d.gFrom + d.gStep * (float)(j + 1);
                    if (bend && s_.bRipple > 0.0f)
                    {
                        const float ratio = std::min(1.0f, rect_[k][j] / (d.a1 + 1e-9f));
                        g *= 1.0f - s_.bRipple * 0.0075f * (1.0f - ratio);
                    }
                    float w = xs[c] * g;
                    if (bend && s_.bStarve > 0.0f)
                    {
                        const float drive = 1.0f + 0.06f * s_.bStarve;
                        const float z = w * drive;
                        const float sq = z / (1.0f + std::fabs(z)) / drive;
                        w += s_.bStarve * 0.01f * (sq - w);
                    }
                    if (bend && s_.bThump > 0.0f) w += th1_[k] * s_.bThump * 0.012f;
                    float y = xs[c] * (1.0f - mix) + w * mix;
                    y *= outG_;
                    if (s_.limit) y = softClip(y);
                    ys[c] = y;
                }
                outL[i] = pwr_ >= 1.0f ? ys[0] : xs[0] + pwr_ * (ys[0] - xs[0]);
                outR[i] = pwr_ >= 1.0f ? ys[1] : xs[1] + pwr_ * (ys[1] - xs[1]);
            }
            for (int k = 0; k < nDet; ++k) det_[k].gFrom = det_[k].gTo;
        }
    }

    // read-outs for the tests
    float gainDb(int k) const { return det_[k].gDb; }

private:
    float rnd()   // own random generator (BENT only)
    {
        rng_ ^= rng_ << 13; rng_ ^= rng_ >> 17; rng_ ^= rng_ << 5;
        return (float)(rng_ & 0xFFFFFF) / 16777216.0f;
    }

    void controlStep(int k, int m, bool bend)
    {
        Detector& d = det_[k];
        constexpr float eps = 1e-9f;
        const float lA1 = 20.0f * std::log10(d.a1 + eps), lA2 = 20.0f * std::log10(d.a2 + eps);
        const float lS1 = 20.0f * std::log10(d.s1 + eps), lS2 = 20.0f * std::log10(d.s2 + eps);
        // below the noise floor the ratios mean nothing: fade the shaping out between -84 and -64 dBFS
        const float gate = std::clamp((lS2 + 84.0f) / 20.0f, 0.0f, 1.0f);
        const float dA = std::max(0.0f, lA1 - lA2 - kDeadDb);
        const float dS = std::max(0.0f, lS2 - lS1 - kDeadDb);
        const float driveA = std::min(1.0f, dA / kAtkSpanDb);
        float gA = s_.attackDb * driveA;
        float gS = s_.sustainDb * std::min(1.0f, dS / kSusSpanDb);
        if (bend)
        {
            if (s_.bStab > 0.0f)
            {
                // a spring on the attack line: 18 Hz, damping 0.15; STAB blends it in and exaggerates the overshoot
                const float w = 2.0f * kPi * 18.0f, dt = (float)kCR / fs_;
                const float acc = w * w * (gA - d.sprP) - 2.0f * 0.15f * w * d.sprV;
                d.sprV += acc * dt; d.sprP += d.sprV * dt;
                d.sprP = std::clamp(d.sprP, -60.0f, 60.0f);
                gA += s_.bStab * 0.02f * (d.sprP - gA);
            }
            if (s_.bChoke > 0.0f) gS -= s_.bChoke * 0.40f * std::min(1.0f, dS / 4.0f);
            if (s_.bFlutter > 0.0f)
            {
                if (d.cut > 0) --d.cut;
                else if (rnd() < s_.bFlutter * 0.00012f) d.cut = 6 + (int)(rnd() * 54.0f);
            }
            if (s_.bThump > 0.0f) thKick_[k] += std::max(0.0f, driveA - d.lastDrive) * std::min(1.0f, d.s2) * 2.0f;
            d.lastDrive = driveA;
        }
        const float tA = s_.on ? gA * gate : 0.0f;
        const float tS = s_.on ? gS * gate : 0.0f;
        d.gA += smoothA_ * (tA - d.gA);
        // the sustain gain lets go fast (a new hit resets the sustain pair at once), and moves in at 1 ms
        d.gS += (std::fabs(tS) < std::fabs(d.gS) ? smoothFast_ : smoothS_) * (tS - d.gS);
        if (tA == 0.0f && std::fabs(d.gA) < 1e-4f) d.gA = 0.0f;   // land exactly on unity
        if (tS == 0.0f && std::fabs(d.gS) < 1e-4f) d.gS = 0.0f;
        float g = std::clamp(d.gA + d.gS, -48.0f, 30.0f);
        if (bend && s_.bFlutter > 0.0f && d.cut > 0) g = -30.0f * s_.bFlutter * 0.01f;
        if (bend && s_.bFlutter > 0.0f) d.gDb += smoothS_ * (g - d.gDb);   // the drop-outs fade in and out
        else d.gDb = g;
        d.gTo = d.gDb == 0.0f ? 1.0f : dbToLin(d.gDb);
        d.gStep = (d.gTo - d.gFrom) / (float)m;
    }

    Settings s_;
    float fs_ = 48000.0f;
    Detector det_[2];
    float lp_[2] = { 0.0f, 0.0f };        // FOCUS low-pass state per side
    float rect_[2][kCR] = {};             // this step's rectified detector input (RIPPLE)
    int holdN_ = 480;
    float rPeak_ = 0, aSlow_ = 0, rAtk_ = 0, rSusF_ = 0, rSusS_ = 0;
    float focusAmt_ = 0, focusC_ = 0; bool focusHp_ = false;
    float smoothA_ = 0.1f, smoothS_ = 0.1f, smoothFast_ = 0.5f;
    float outG_ = 1.0f, outTarget_ = 1.0f, outCoef_ = 0.001f;
    float pwr_ = 1.0f, pwrStep_ = 0.002f;
    float thR_ = 0, thC_ = 0, thIn_ = 0, th1_[2] = { 0, 0 }, th2_[2] = { 0, 0 }, thKick_[2] = { 0, 0 };
    uint32_t rng_ = 0x2545F491u;
    bool primed_ = false;
};

}  // namespace knk
