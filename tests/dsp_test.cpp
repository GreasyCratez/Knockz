// dsp_test.cpp - Knockz engine tests (no plugin framework). Run by tools/run_tests.py; exit code 0 = all passed.
//
// SPDX-License-Identifier: MIT

#include "knock_engine.h"
#include "knock_map.h"
#include "knock_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

using namespace knp;

static int gFails = 0;
#define CHECK(cond, ...) do { if (!(cond)) { ++gFails; std::printf("FAIL %s:%d  ", __FILE__, __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;

static std::vector<float> defaults()
{
    std::vector<float> v(kDef, kDef + kNumParams);
    return v;
}

// A drum-like hit every 0.5 s: a click into a decaying 180 Hz tone and some noise (exponential, 90 ms decay).
static void hits(std::vector<float>& L, std::vector<float>& R, int n, float amp, float decay = 0.09f, unsigned seed = 1)
{
    L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
    std::mt19937 rng(seed);
    std::uniform_real_distribution<float> u(-1.0f, 1.0f);
    const int period = (int)(0.5f * FS);
    for (int i = 0; i < n; ++i)
    {
        const int t = i % period;
        const float ts = (float)t / FS;
        const float env = std::exp(-ts / decay);
        const float x = amp * env * (0.7f * std::sin(2.0f * knk::kPi * 180.0f * ts) + 0.3f * u(rng));
        L[(size_t)i] = x; R[(size_t)i] = x;
    }
}

static void render(knk::Engine& e, const std::vector<float>& L, const std::vector<float>& R, std::vector<float>& oL, std::vector<float>& oR,
                   int block = 128)
{
    const int n = (int)L.size();
    oL.assign((size_t)n, 0.0f); oR.assign((size_t)n, 0.0f);
    for (int i = 0; i < n; i += block)
    {
        const int m = std::min(block, n - i);
        e.process(&L[(size_t)i], &R[(size_t)i], &oL[(size_t)i], &oR[(size_t)i], m);
    }
}

static knk::Engine make(const std::vector<float>& v)
{
    knk::Engine e;
    e.prepare(FS);
    e.set(toSettings(v.data()));
    return e;
}

// RMS in dB over [a, b) seconds of hit number k (hits every 0.5 s)
static float segDb(const std::vector<float>& x, int k, float a, float b)
{
    const int s0 = (int)((0.5f * k + a) * FS), s1 = (int)((0.5f * k + b) * FS);
    double acc = 0.0;
    for (int i = s0; i < s1; ++i) acc += (double)x[(size_t)i] * x[(size_t)i];
    return 10.0f * (float)std::log10(acc / std::max(1, s1 - s0) + 1e-30);
}

static float peakAbs(const std::vector<float>& x)
{
    float p = 0.0f;
    for (float s : x) p = std::max(p, std::fabs(s));
    return p;
}

static bool finite(const std::vector<float>& x)
{
    for (float s : x) if (!std::isfinite(s)) return false;
    return true;
}

static void testUnity()
{
    std::vector<float> L, R, oL, oR;
    hits(L, R, (int)(2.0f * FS), 0.5f);
    auto v = defaults();
    knk::Engine e = make(v);
    render(e, L, R, oL, oR);
    int diff = 0;
    for (size_t i = 0; i < L.size(); ++i) diff += oL[i] != L[i] || oR[i] != R[i];
    CHECK(diff == 0, "defaults (0 dB / 0 dB) are not bit-exact: %d samples differ", diff);
    // Power off: the input bit for bit, whatever the knobs say
    v[kPower] = 0; v[kAttack] = 15; v[kSustain] = -24; v[kOutput] = 7; v[kMix] = 30; v[kBend] = 1; v[kBStarve] = 100;
    knk::Engine e2 = make(v);
    render(e2, L, R, oL, oR);
    diff = 0;
    for (size_t i = 0; i < L.size(); ++i) diff += oL[i] != L[i] || oR[i] != R[i];
    CHECK(diff == 0, "Power off is not bit-exact: %d samples differ", diff);
    // Mix 0: the input times the output gain
    v = defaults(); v[kMix] = 0; v[kAttack] = 15; v[kSustain] = 20; v[kLimit] = 0;
    knk::Engine e3 = make(v);
    render(e3, L, R, oL, oR);
    float err = 0.0f;
    for (size_t i = 0; i < L.size(); ++i) err = std::max(err, std::fabs(oL[i] - L[i]));
    CHECK(err < 1e-6f, "Mix 0 leaks the processed signal: %g", (double)err);
    std::printf("unity / bypass / mix 0: ok\n");
}

static void testAttackSustain()
{
    std::vector<float> L, R, oL, oR, rL, rR;
    hits(L, R, (int)(3.0f * FS), 0.3f);
    auto v = defaults(); v[kLimit] = 0;
    knk::Engine ref = make(v);
    render(ref, L, R, rL, rR);
    const int k = 4;   // a hit well after start-up
    auto show = [&](const char* what, float s, float onset, float body, float tail) {
        std::printf("  %-14s %+6.1f dB: onset %+6.2f  body %+6.2f  tail %+6.2f dB\n", what, (double)s, (double)onset, (double)body, (double)tail);
    };
    for (float atk : { 15.0f, -15.0f })
    {
        v = defaults(); v[kLimit] = 0; v[kAttack] = atk;
        knk::Engine e = make(v);
        render(e, L, R, oL, oR);
        const float onset = segDb(oL, k, 0.0005f, 0.004f) - segDb(rL, k, 0.0005f, 0.004f);
        const float body = segDb(oL, k, 0.06f, 0.10f) - segDb(rL, k, 0.06f, 0.10f);
        const float tail = segDb(oL, k, 0.20f, 0.30f) - segDb(rL, k, 0.20f, 0.30f);
        show("attack", atk, onset, body, tail);
        if (atk > 0) CHECK(onset > 8.0f, "Attack +15 lifts the onset by only %.2f dB", (double)onset);
        else CHECK(onset < -8.0f, "Attack -15 lowers the onset by only %.2f dB", (double)onset);
        CHECK(std::fabs(tail) < 1.5f, "Attack %.0f moves the tail by %.2f dB", (double)atk, (double)tail);
    }
    for (float sus : { 24.0f, -24.0f })
    {
        v = defaults(); v[kLimit] = 0; v[kSustain] = sus;
        knk::Engine e = make(v);
        render(e, L, R, oL, oR);
        const float onset = segDb(oL, k, 0.0005f, 0.004f) - segDb(rL, k, 0.0005f, 0.004f);
        const float body = segDb(oL, k, 0.06f, 0.10f) - segDb(rL, k, 0.06f, 0.10f);
        const float tail = segDb(oL, k, 0.20f, 0.30f) - segDb(rL, k, 0.20f, 0.30f);
        show("sustain", sus, onset, body, tail);
        if (sus > 0) CHECK(tail > 12.0f, "Sustain +24 lifts the tail by only %.2f dB", (double)tail);
        else CHECK(tail < -12.0f, "Sustain -24 lowers the tail by only %.2f dB", (double)tail);
        CHECK(std::fabs(onset) < 1.5f, "Sustain %.0f moves the onset by %.2f dB", (double)sus, (double)onset);
    }
}

// The same hits 30 dB down must be shaped the same (the manual's level independence)
static void testLevelIndependence()
{
    std::vector<float> L, R, oL, oR, qL, qR, qoL, qoR;
    hits(L, R, (int)(3.0f * FS), 0.5f);
    hits(qL, qR, (int)(3.0f * FS), 0.5f * 0.0316228f);
    auto v = defaults(); v[kLimit] = 0; v[kAttack] = 12; v[kSustain] = -12;
    knk::Engine e = make(v), q = make(v);
    render(e, L, R, oL, oR);
    render(q, qL, qR, qoL, qoR);
    float worst = 0.0f;
    for (float a = 0.0f; a < 0.4f; a += 0.02f)
    {
        const float g1 = segDb(oL, 4, a, a + 0.02f) - segDb(L, 4, a, a + 0.02f);
        const float g2 = segDb(qoL, 4, a, a + 0.02f) - segDb(qL, 4, a, a + 0.02f);
        worst = std::max(worst, std::fabs(g1 - g2));
    }
    std::printf("level independence (0 dB vs -30 dB): worst gain difference %.3f dB\n", (double)worst);
    CHECK(worst < 0.5f, "shaping depends on level: %.2f dB apart", (double)worst);
}

// A steady tone passes untouched once the followers have settled (only changes in level are shaped)
static void testSteady()
{
    const int n = (int)(2.0f * FS);
    std::vector<float> L((size_t)n), R((size_t)n), oL, oR;
    for (int i = 0; i < n; ++i) L[(size_t)i] = R[(size_t)i] = 0.3f * std::sin(2.0f * knk::kPi * 440.0f * (float)i / FS);
    for (float atk : { 15.0f, -15.0f })
        for (float sus : { 24.0f, -24.0f })
        {
            auto v = defaults(); v[kLimit] = 0; v[kAttack] = atk; v[kSustain] = sus;
            knk::Engine e = make(v);
            render(e, L, R, oL, oR);
            double a = 0, b = 0;
            for (int i = n / 2; i < n; ++i) { a += (double)oL[(size_t)i] * oL[(size_t)i]; b += (double)L[(size_t)i] * L[(size_t)i]; }
            const float d = 10.0f * (float)std::log10(a / b);
            CHECK(std::fabs(d) < 0.5f, "a steady tone is changed by %.2f dB (attack %.0f, sustain %.0f)", (double)d, (double)atk, (double)sus);
        }
    std::printf("steady tone: ok\n");
}

// Link: one detector for both sides. Unlinked, a silent left side stays silent and is not shaped by the right.
static void testLink()
{
    std::vector<float> L, R, oL, oR, tmp;
    hits(tmp, R, (int)(2.0f * FS), 0.5f);
    hits(L, tmp, (int)(2.0f * FS), 0.5f, 0.09f, 7);
    for (int i = 0; i < (int)L.size(); ++i) L[(size_t)i] *= 0.05f;     // a quiet left side
    auto v = defaults(); v[kLimit] = 0; v[kAttack] = 15;
    v[kLink] = 1;
    knk::Engine a = make(v); render(a, L, R, oL, oR);
    float gl = 0, gr = 0;
    for (int i = 0; i < (int)L.size(); ++i) { if (std::fabs(L[(size_t)i]) > 1e-4f) gl = std::max(gl, oL[(size_t)i] / L[(size_t)i]); if (std::fabs(R[(size_t)i]) > 1e-4f) gr = std::max(gr, oR[(size_t)i] / R[(size_t)i]); }
    CHECK(std::fabs(gl - gr) < 0.05f * gr, "Link: sides get different gains (%.3f vs %.3f)", (double)gl, (double)gr);
    v[kLink] = 0;
    std::vector<float> Z((size_t)L.size(), 0.0f);
    knk::Engine b = make(v); render(b, Z, R, oL, oR);
    CHECK(peakAbs(oL) == 0.0f, "Unlinked: silent left side is not silent");
    std::printf("link: ok\n");
}

static float maxDiff(const std::vector<float>& a, const std::vector<float>& b)
{
    float d = 0.0f;
    for (size_t i = 0; i < a.size(); ++i) d = std::max(d, std::fabs(a[i] - b[i]));
    return d;
}

static void testBendOff()
{
    std::vector<float> L, R, oL, oR, rL, rR;
    hits(L, R, (int)(2.0f * FS), 0.5f);
    std::mt19937 rng(5);
    std::uniform_real_distribution<float> u(0.0f, 1.0f);
    for (int trial = 0; trial < 8; ++trial)
    {
        auto v = defaults();
        v[kAttack] = -15.0f + 30.0f * u(rng); v[kSustain] = -24.0f + 48.0f * u(rng); v[kSpeed] = -100.0f + 200.0f * u(rng);
        v[kFocus] = -100.0f + 200.0f * u(rng); v[kMix] = 100.0f * u(rng); v[kLink] = (float)(trial & 1);
        knk::Engine ref = make(v); render(ref, L, R, rL, rR);
        auto w = v;
        for (int p = kBStab; p <= kBStarve; ++p) w[(size_t)p] = 100.0f * u(rng);
        w[kBRect] = (float)(trial % 3);
        w[kBend] = 0;
        knk::Engine e = make(w); render(e, L, R, oL, oR);
        CHECK(maxDiff(oL, rL) == 0.0f && maxDiff(oR, rR) == 0.0f, "Bend Off is not bit-identical (trial %d)", trial);
        // Bend on with every bend at zero and the stock rectifier: also identical
        auto z = v; z[kBend] = 1;
        knk::Engine e0 = make(z); render(e0, L, R, oL, oR);
        CHECK(maxDiff(oL, rL) == 0.0f && maxDiff(oR, rR) == 0.0f, "Bend on at zero is not bit-identical (trial %d)", trial);
        // each bend at full travel changes the sound and stays bounded
        for (int p = kBStab; p <= kBRect; ++p)
        {
            auto b = v; b[kBend] = 1; b[(size_t)p] = p == kBRect ? 2.0f : 100.0f; b[kAttack] = 10; b[kSustain] = -6; b[kMix] = 100;
            knk::Engine eb = make(b); render(eb, L, R, oL, oR);
            CHECK(finite(oL) && peakAbs(oL) < 1.0f, "bend %d at full: not finite or over full scale (%.3f)", p, (double)peakAbs(oL));
        }
    }
    std::printf("BENT: Bend Off bit-identical, bounded: ok\n");
}

static void testPrograms()
{
    std::vector<float> L, R, oL, oR;
    hits(L, R, (int)(4.0f * FS), 0.7f, 0.12f);
    int k = 0;
    for (const ProgDef& pd : programs())
    {
        auto v = defaults();
        for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
        knk::Engine e = make(v);
        render(e, L, R, oL, oR, 96 + (k % 5) * 64);
        const float pk = peakAbs(oL);
        CHECK(finite(oL) && finite(oR), "program %s: not finite", pd.name);
        CHECK(pk < 1.0f, "program %s: peak %.3f", pd.name, (double)pk);
        CHECK(pk > 0.05f, "program %s: silent", pd.name);
        ++k;
    }
    std::printf("%d programs rendered: ok\n", k);
}

static void testFuzz()
{
    std::vector<float> L, R, oL, oR;
    hits(L, R, (int)(20.0f * FS), 0.9f, 0.3f);
    std::mt19937 rng(11);
    std::uniform_real_distribution<float> u(0.0f, 1.0f);
    knk::Engine e; e.prepare(FS);
    auto v = defaults();
    const int n = (int)L.size();
    oL.assign((size_t)n, 0.0f); oR.assign((size_t)n, 0.0f);
    float pk = 0.0f;
    bool fin = true;
    for (int i = 0; i < n;)
    {
        const int m = 1 + (int)(u(rng) * 511.0f);
        const int mm = std::min(m, n - i);
        v[kOutput] = -20.0f + 30.0f * u(rng); v[kAttack] = -15.0f + 30.0f * u(rng); v[kSustain] = -24.0f + 48.0f * u(rng);
        v[kOn] = u(rng) > 0.1f; v[kLink] = u(rng) > 0.5f; v[kPower] = u(rng) > 0.05f; v[kMix] = 100.0f * u(rng);
        v[kSpeed] = -100.0f + 200.0f * u(rng); v[kFocus] = -100.0f + 200.0f * u(rng); v[kLimit] = 1;
        v[kBend] = u(rng) > 0.3f;
        for (int p = kBStab; p <= kBStarve; ++p) v[(size_t)p] = 100.0f * u(rng);
        v[kBRect] = (float)(int)(u(rng) * 2.99f);
        e.set(toSettings(v.data()));
        e.process(&L[(size_t)i], &R[(size_t)i], &oL[(size_t)i], &oR[(size_t)i], mm);
        for (int j = i; j < i + mm; ++j) { fin = fin && std::isfinite(oL[(size_t)j]) && std::isfinite(oR[(size_t)j]); pk = std::max(pk, std::fabs(oL[(size_t)j])); }
        i += mm;
    }
    CHECK(fin, "fuzz: not finite");
    std::printf("fuzz 20 s, every block random: peak %.3f\n", (double)pk);
    // with Limit on the output stays under full scale whatever the input does (the input itself peaks at 0.9)
    CHECK(pk < 1.0f, "fuzz: peak %.3f", (double)pk);
}

static void testCpu()
{
    std::vector<float> L, R, oL, oR;
    const float secs = 20.0f;
    hits(L, R, (int)(secs * FS), 0.5f);
    auto v = defaults(); v[kAttack] = 10; v[kSustain] = 8; v[kFocus] = 40; v[kLink] = 0; v[kBend] = 1; v[kBRipple] = 50; v[kBThump] = 50; v[kBStab] = 50;
    knk::Engine e = make(v);
    const auto t0 = std::chrono::steady_clock::now();
    render(e, L, R, oL, oR);
    const double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("CPU (unlinked, focus, three bends): %.2f %% of one PC core\n", 100.0 * dt / secs);
}

int main()
{
    testUnity();
    testAttackSustain();
    testLevelIndependence();
    testSteady();
    testLink();
    testBendOff();
    testPrograms();
    testFuzz();
    testCpu();
    if (gFails) { std::printf("%d FAILED\n", gFails); return 1; }
    std::printf("all passed\n");
    return 0;
}
