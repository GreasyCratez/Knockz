// Knockz.cpp - Knockz: a level-independent transient shaper (attack / sustain) insert effect for standalone MPCs,
// modelled on the SPL Transient Designer.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/knock_engine.h (signal flow in its header), the parameter list in src/knock_params.h, the
// defaults / settings map / factory programs in src/knock_map.h (shared with the tests). This file feeds the engine and
// formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): Knockz never calls the host (the exception: a short report after a preset pick, see gc_preset_report.h), never writes its own parameters and starts no
// threads. prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a
// flag and the engine is reset at the start of the next block, on the audio thread. The lamps are drawn by the skin
// straight from the On / Link / Power parameters.
//
// MIDI: the MPC gives effects no MIDI and the real unit has none, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "knock_engine.h"
#include "knock_map.h"
#include "knock_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace knp;

class Knockz : public mpc::Plugin
{
public:
    Knockz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        auto bendKnob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 100.0f, kDef[idx], "%", 0)); };
        addParam(floatParam("output", "Output", -20.0f, 10.0f, kDef[kOutput], "dB", 1));
        // the control panel
        addParam(floatParam("attack", "Attack", -15.0f, 15.0f, kDef[kAttack], "dB", 1));
        addParam(floatParam("sustain", "Sustain", -24.0f, 24.0f, kDef[kSustain], "dB", 1));
        sw("on", "On", kOn);
        sw("link", "Link", kLink);
        // the power panel
        sw("power", "Power", kPower);
        // ours
        addParam(floatParam("mix", "Mix", 0.0f, 100.0f, kDef[kMix], "%", 0));
        addParam(floatParam("speed", "Speed", -100.0f, 100.0f, kDef[kSpeed], "", 0));
        addParam(floatParam("focus", "Focus", -100.0f, 100.0f, kDef[kFocus], "", 0));
        sw("limit", "Limit", kLimit);
        // BENT page: circuit bends on the DET board. Plugin-only; inert while Bend is down.
        bendKnob("b_stab", "Stab", kBStab);          // a spring on the VCA's control line: the attack overshoots and bounces
        bendKnob("b_choke", "Choke", kBChoke);       // a shorted sustain cap: tails chopped like a gate
        bendKnob("b_flutter", "Flutter", kBFlutter); // a cold joint on the follower: the control voltage drops out
        bendKnob("b_ripple", "Ripple", kBRipple);    // the rectifier's smoothing cap pulled: the VCA follows the waveform
        bendKnob("b_thump", "Thump", kBThump);       // control-voltage bleed: every hit adds a low thump
        bendKnob("b_starve", "Starve", kBStarve);    // the VCA on a starved rail: it squashes as the gain rises
        addParam(choiceParam("b_rect", "Rect", { "Full", "Half", "Hold" }, 0));   // the rectifier swapped
        addParam(boolParam("b_bend", "Bend", false));                              // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Knockz: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { engine_.prepare((float)newFs); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        engine_.set(toSettings(v));

        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, ctx.numFrames);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        switch (index)
        {
            case kOutput: case kAttack: case kSustain:
                if (std::fabs(v) < 0.05f) { out = "0 dB"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)v); out = buf; return true;
            case kMix:
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v)); out = buf; return true;
            case kSpeed:
                std::snprintf(buf, sizeof buf, "x%.2f", (double)knk::speedMul(v)); out = buf; return true;
            case kFocus:
            {
                if (std::fabs(v) < 1.0f) { out = "Full"; return true; }
                const float hz = knk::focusHz(v);
                if (hz >= 1000.0f) std::snprintf(buf, sizeof buf, "%s %.1f kHz", v < 0.0f ? "LP" : "HP", (double)hz / 1000.0);
                else std::snprintf(buf, sizeof buf, "%s %.0f Hz", v < 0.0f ? "LP" : "HP", (double)hz);
                out = buf; return true;
            }
            case kBStab: case kBChoke: case kBFlutter: case kBRipple: case kBThump: case kBStarve:
                if (v < 0.5f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v)); out = buf; return true;
            default: break;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Knockz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('K', 'n', 'k', 'z');   // == "uid" in plugin.json
        i.version = 1020;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    knk::Engine engine_;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Knockz)
