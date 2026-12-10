// knock_params.h - Knockz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The real unit has no MIDI, so there is no CC map. Knobs are in their real units (dB, %, x), as printed on the panel.

#pragma once

namespace knp {

enum P
{
    kOutput,                                    // OUTPUT GAIN (control panel, bottom). Parameter 0 is nudged by the host on load.
    // --- the control panel, top to bottom: ATTACK, SUSTAIN, the ON / LINK keys (OUTPUT GAIN is parameter 0) -------------
    kAttack, kSustain,
    kOn, kLink,
    // --- the power panel ---------------------------------------------------------------------------------------------
    kPower,                                     // the POWER button: off = true bypass
    // --- ours, on the outboard module --------------------------------------------------------------------------------
    kMix,                                       // parallel blend of the unprocessed signal (the 500-series TDx has one)
    kSpeed,                                     // scales every envelope time (x0.25 .. x4)
    kFocus,                                     // what the detector listens to: low-pass left, full at noon, high-pass right
    kLimit,                                     // soft clip ceiling at the end
    // --- BENT page: circuit bends on the DET board, all inert while Bend is down -------------------------------------
    kBStab, kBChoke, kBFlutter, kBRipple, kBThump, kBStarve, kBRect, kBend,
    kNumParams
};

}  // namespace knp
