// knock_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "knock_engine.h"
#include "knock_params.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>

namespace knp {

// Plain defaults, in parameter order.
constexpr float kDef[kNumParams] = {
    0,                        // Output 0 dB
    0, 0,                     // Attack, Sustain (0 dB: the unit passes the signal untouched)
    1, 1,                     // On, Link
    1,                        // Power
    100, 0, 0, 1,             // Mix 100 %, Speed x1, Focus full band, Limit on
    0, 0, 0, 0, 0, 0, 0, 0,   // BENT
};

inline knk::Settings toSettings(const float* v)
{
    auto b = [&](int k) { return v[k] >= 0.5f; };
    knk::Settings s;
    s.outputDb = v[kOutput];
    s.attackDb = v[kAttack]; s.sustainDb = v[kSustain];
    s.on = b(kOn); s.link = b(kLink); s.power = b(kPower);
    s.mix = v[kMix]; s.speed = v[kSpeed]; s.focus = v[kFocus]; s.limit = b(kLimit);
    s.bend = b(kBend);
    s.bStab = v[kBStab]; s.bChoke = v[kBChoke]; s.bFlutter = v[kBFlutter]; s.bRipple = v[kBRipple];
    s.bThump = v[kBThump]; s.bStarve = v[kBStarve];
    s.bRect = std::clamp((int)std::lround(v[kBRect]), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different use of the unit. The last five carry bends. Output trims keep each
// one near the input's loudness (house level rule: tools/level_check).
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Kick Knock", { { kAttack, 9 }, { kSustain, -6 }, { kFocus, -55 }, { kOutput, -1.5 } } },
        { "Snare Crack", { { kAttack, 11 }, { kSustain, 3 }, { kFocus, 35 }, { kOutput, -2.5 } } },
        { "Breakbeat Punch", { { kAttack, 13 }, { kSustain, -4 }, { kMix, 70 }, { kOutput, -2 } } },
        { "Dry The Room", { { kAttack, 2 }, { kSustain, -16 } } },
        { "Open The Room", { { kSustain, 12 }, { kAttack, -2 }, { kOutput, -4 } } },
        { "Dusty Pillow", { { kAttack, -10 }, { kSustain, 5 }, { kMix, 85 }, { kSpeed, 30 } } },
        { "Hat Tamer", { { kAttack, -9 }, { kFocus, 80 }, { kSustain, 0 } } },
        { "Gated Tails", { { kSustain, -24 }, { kAttack, 4 }, { kSpeed, -40 } } },
        { "Bass Pluck", { { kAttack, 7 }, { kSustain, -10 }, { kFocus, -80 }, { kSpeed, 20 }, { kOutput, -1 } } },
        { "Long Ring", { { kSustain, 15 }, { kSpeed, 40 }, { kOutput, -5 } } },
        { "Parallel Smack", { { kAttack, 15 }, { kSustain, -8 }, { kMix, 50 }, { kOutput, -1.5 } } },
        { "Chop Snap", { { kAttack, 10 }, { kSustain, -14 }, { kSpeed, -60 }, { kOutput, -1 } } },
        { "Soft Keys", { { kAttack, -6 }, { kSustain, 6 }, { kSpeed, 60 }, { kOutput, -2 } } },
        { "Vocal De-Room", { { kSustain, -11 }, { kAttack, 0 }, { kFocus, 25 }, { kSpeed, 15 } } },
        { "Split Hits", { { kLink, 0 }, { kAttack, 8 }, { kSustain, -5 }, { kOutput, -1 } } },
        { "Bent: Bouncy Castle", { { kBend, 1 }, { kBStab, 80 }, { kAttack, 9 }, { kSustain, -4 }, { kOutput, -3.5 } } },
        { "Bent: Cold Joint", { { kBend, 1 }, { kBFlutter, 60 }, { kAttack, 6 }, { kSustain, 4 } } },
        { "Bent: Thumper", { { kBend, 1 }, { kBThump, 70 }, { kAttack, 6 }, { kSustain, -6 }, { kOutput, -4 } } },
        { "Bent: Chop Choke", { { kBend, 1 }, { kBChoke, 80 }, { kBRect, 2 }, { kAttack, 8 } } },
        { "Bent: Brownout", { { kBend, 1 }, { kBStarve, 75 }, { kBRipple, 45 }, { kBRect, 1 }, { kAttack, 6 }, { kOutput, 4 } } },
    };
    return p;
}

}  // namespace knp
