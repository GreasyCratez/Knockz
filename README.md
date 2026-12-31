# Knockz

A level-independent transient shaper for Akai MPC standalones: two knobs, ATTACK and SUSTAIN, that make a drum hit
knock harder or softer at the front and ring longer or shorter at the back. It has no threshold, so a ghost note is
shaped exactly like an accent. Modelled on the SPL Transient Designer and its Differential Envelope Technology. This
is a GreasyCratez recreation: our own code, with no brand, logo or text of the original anywhere in the plugin. It
adds parallel Mix, a Speed control for the envelope times, a Focus filter on the detector, a soft-clip Limit, a live
DET scope and a BENT page of circuit bends.

![Knockz, FRONT page](docs/skin-preview/Knockz%20-%20FRONT%20(clean).png)

- uid `Knkz`, version 0.1.3, effect (stereo in / stereo out, no MIDI), BENT rev GC-64 (bottle-green board, a door knocker
  in the copper).
- Needs MPC OS 3.10.1 or later, with Preferences > Enhancements (Beta) > External Plugin Support on. On the MPC Sample it
  runs as Knob FX (see below).
- Status: 0.1.1 (2026-12-10): skin only: the PWR lamp glows when on and stays dark when off (`tools/led_glow.py`). Built and tested offline 2026-12-10 (validator 0 errors / 0 warnings, host_sim PASS, Q-Links unchanged). Tested on the MPC Key 61 (MPC OS 3.10.1.12), 2026-12-10.
- Earlier: built and tested offline on 2026-12-09 (DSP tests, validator, host simulator, level check, desktop editor).

## Controls

The face is the outboard pair as it sits in the rack: the control panel, then the power panel, then our own graphite
"OURS" module beside them.

| Panel | Controls |
|---|---|
| Control panel | **ATTACK** +-15 dB, **SUSTAIN** +-24 dB, the blue **ON** key, the amber **LINK** key, **OUTPUT GAIN** -20..+10 dB (parameter 0), the PWR lamp |
| Power panel | the blue **POWER** button |
| OURS | **MIX**, **SPEED**, **FOCUS**, the red **LIMIT** key, the DET SCOPE |

- **ATTACK** turns the start of every hit up (punch, click, snap) or down (softer, further away), by up to 15 dB, whatever
  the level of the hit.
- **SUSTAIN** turns the tail of every hit up (more room, more ring) or down (dry, gated, tight), by up to 24 dB.
- **ON** puts the shaping in or out (OUTPUT still applies). **LINK** gives both sides one detector, so the stereo image
  holds still; with LINK off, left and right are shaped on their own.
- **OUTPUT GAIN** is make-up gain, 0 dB at its centre mark.
- **POWER** is a true bypass: a 10 ms fade, then the input is passed through bit for bit.
- **MIX** (ours) blends dry against shaped. At 50 % with a big ATTACK it works like parallel compression without the squash.
- **SPEED** (ours) scales every envelope time from x0.25 (only the first click is shaped) to x4 (the whole body of the hit).
- **FOCUS** (ours) changes what the detector hears, never the audio. To the left it listens through a low-pass (kicks and
  bass trigger it, hats don't). To the right it listens through a high-pass (snares and hats trigger it, the kick doesn't).
- **LIMIT** (ours) is a soft clip that is transparent below -3 dBFS and stops a big ATTACK from going over.
- **DET SCOPE** shows a drum hit's envelope before (grey) and after (blue) the shaping, and redraws as ATTACK and SUSTAIN
  move. It is a picture of the law, drawn from the same numbers as the DSP, not a live meter.

## Pages and Q-Links (MPC Key 61)

Function keys: **FRONT**, **BENT**. The Q-Links are vertical columns, read top to bottom:

| Column | Q-Links | Controls |
|---|---|---|
| 1, the control panel | 13 / 9 / 5 / 1 | Attack, Sustain, On, Output |
| 2, the power panel | 14 | Power |
| 3, OURS | 15 / 11 / 7 / 3 | Mix, Speed, Focus, Limit |

LINK is touch only. On the BENT page, column 1 (13 / 9 / 5 / 1) is Stab, Choke, Flutter, Ripple and column 2
(14 / 10 / 6 / 2) is Thump, Starve, Rect, BEND. In Program Mode the Q-Links carry Attack, Sustain, Output, Mix in the
first row, then Speed, Focus, On, Link, then Limit and Power.

## BENT (REV GC-64)

Every bend does nothing while BEND is down; tested bit-identical to the stock unit, and so is BEND up with every bend at 0.

- **Stab** puts a spring on the VCA's control line, so the attack boost overshoots and bounces.
- **Choke** is a shorted sustain cap: tails are cut much harder than SUSTAIN can cut them, a gate that chops.
- **Flutter** is a cold joint on the follower: the control voltage drops out in random little stutters.
- **Ripple** pulls the rectifier's smoothing cap, so the VCA follows the waveform itself (grainy, buzzy AM).
- **Thump** bleeds the control voltage into the audio: every hit the detector catches adds a low 52 Hz thump.
- **Starve** puts the VCA on a starved rail: it squashes as the gain rises.
- **Rect** swaps the rectifier: Full (stock), Half (one half-wave: lopsided, flammy), Hold (a sample-and-hold peak:
  stepped, chopped).

## Programs (21)

Init, Kick Knock, Snare Crack, Breakbeat Punch, Dry The Room, Open The Room, Dusty Pillow, Hat Tamer, Gated Tails, Bass
Pluck, Long Ring, Parallel Smack, Chop Snap, Soft Keys, Vocal De-Room, Split Hits, and five "Bent:" programs (Bouncy
Castle, Cold Joint, Thumper, Chop Choke, Brownout). Levels are matched to bypass (the house rule): defaults +0.0 dB, every
program between -4.7 and +1.8 dB, peaks at most 0.93 with LIMIT on.

## MPC Sample (Knob FX)

shortName `KNOCKZ`. On the MPC Sample there is no screen, so these six knobs are the whole effect; everything else stays at
program 0's value (Init: on, linked, Mix 100 %, Limit on).

| Knob | Normal | SHIFT |
|---|---|---|
| 1 | Attack | Focus: what the detector listens to |
| 2 | Sustain | Speed: how long the shaped part of the hit is |
| 3 | Mix | Limit: the soft clip on or off |

## How it works, and what is measured

`docs/DESIGN.md` covers the sources, the Tone3000 search, the real face against ours, and every time constant (each is
our reading; the maker gives none). `tests/dsp_test.cpp` measures, offline:

- Defaults are bit-exact unity. POWER off is bit-exact. MIX 0 is the input.
- ATTACK +-15 dB moves a drum onset by +14.7 / -14.6 dB and leaves the tail within 0.03 dB.
- SUSTAIN +-24 dB moves the tail by +23.7 / -23.6 dB and leaves the onset within 0.01 dB.
- The same hit at 0 dBFS and at -30 dBFS is shaped identically (0.000 dB difference).
- A steady tone passes untouched. LINK works as described.
- The bends stay bounded, all 21 programs render, and a 20 s fuzz with random settings every block peaks below 1.0.

**CPU**: 0.16 % of one PC core (unlinked, Focus on, three bends), measured on the PC. The MPC's ARM core is several times
slower, so expect a few percent at most; not yet measured on the device.

## Build

`python tools/build_all.py` (DSP tests, native build, skin, arm32 + arm64, host simulator, zip in `dist/`). The skin is
drawn by `tools/make_skin.py` (FRONT) and `tools/bent_spec.py` (BENT); previews are in `docs/skin-preview/`.

## Install

Copy the folder `GreasyCratez - VST - Knockz` from the release zip into a `VST2 Plugins` folder on a drive the MPC can
see, then restart the MPC. On an MPC Sample (firmware v1.4.0 or later, MIDI Config > Dev Enhancements (Beta) > Custom
Plug-In Support), copy it to the microSD card in SD Card Access mode.

## Licence

MIT, see `LICENSE`. All DSP is original. The SPL manual was read for ranges and principles only. "SPL" and "Transient
Designer" are trademarks of their owner, are used here only to say what this is modelled on, and appear nowhere in the
plugin.

## Contact


Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Changes

* **0.1.3** (2026-12-14): the Greasy.wtf mark replaces the crate icon on the panel. Skin only; sound and parameters unchanged.
* **0.1.2** (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.1** (2026-12-10): first public release.
