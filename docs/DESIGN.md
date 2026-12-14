# Knockz: design notes

Modelled on the **SPL Transient Designer** and its Differential Envelope Technology. The face follows the two-panel
outboard look in the user's screenshot of 2026-12-09: a control panel and a power panel. This is our own code, numbers
and behaviour only, with no text, artwork or code of the original.

## Sources (read 2026-12-09)

- The user's screenshot of the panel pair, `briefs/Knockz-ref/photo_front.jpg`, with 4x crops. It is 261 x 215 px, so
  every small print size and position is our reading.
- The SPL TDx manual (the 500-series Transient Designer, v1.0, 2016), extracted to
  `briefs/Knockz-ref/spl_tdx_manual_text.txt`. Read for:
  - the ranges: ATTACK amplifies or attenuates the attack by up to 15 dB, SUSTAIN the sustain by up to 24 dB;
  - the principle: each is computed from the difference between two envelopes, a follower and one with a slower attack
    or a longer sustain;
  - level independence: no threshold;
  - "time constants adapt to the signal";
  - ON / bypass, a MIX that blends 1:1 at noon, OUTPUT, and a SIG LED at -20 dB.
- The maker's plug-in page (the "Plus" version) mentions a parallel mix, a side-chain filter and a soft-clip limiter.
  Context only: our MIX, FOCUS and LIMIT are our own laws.
- **Tone3000, checked 2026-12-09** (searched in the browser for "transient designer", "transient" and "spl"): no capture
  of any Transient Designer. Other SPL outboard is there (Tube Vitalizer, Channel One, Gold Mike 9844 NAM captures), but
  none of it applies. A transient designer is dynamics: its gain moves with the playing. A NAM capture is trained on one
  fixed setting and an IR holds only a static linear response, so neither can hold it. The manual is the only source.

## How Knockz maps it

The manual gives no time constants, so every number in this table is our reading, tuned until the measurements below
came out right.

| The unit | Knockz |
|---|---|
| Attack pair: a follower and an envelope with a slower attack | A1 has an instant attack; A2 has a 12 ms attack. Both release in 60 ms. dA = A1 / A2 in dB |
| Sustain pair: a follower and an envelope with a longer sustain | S1 releases in 40 ms, S2 in 350 ms, and both attack instantly. dS = S2 / S1 in dB |
| What the pairs follow | one peak envelope: instant attack, a 12 ms hold (longer than half a period of 45 Hz, so a steady bass note is a flat line), then a 15 ms release |
| ATTACK +-15 dB | gain = ATTACK x min(1, dA / 8 dB) |
| SUSTAIN +-24 dB | gain = SUSTAIN x min(1, dS / 12 dB) |
| no threshold | differences below 0.3 dB are left alone (a dead zone), and below -84 .. -64 dBFS the shaping fades out so the noise floor is not pumped |
| the VCA | gain computed every 16 samples (log / exp only there). The attack gain is smoothed over 0.3 ms. The sustain gain is smoothed over 1 ms, and over 0.1 ms on its way back to 0 dB, so a new hit is not touched by the last one's tail. Interpolated per sample |
| "adapts to the signal" | not modelled beyond the peak hold; SPEED (ours) scales every time by x0.25 .. x4 |
| ON | the gain held at 0 dB (OUTPUT still applies) |
| LINK (amber key on this panel) | one detector on the louder side for both; off = two detectors |
| OUTPUT GAIN | -20 .. +10 dB, 0 dB at the centre mark (our reading of the photo's scale), smoothed over 10 ms |
| POWER | a 10 ms fade, then the input bit for bit |
| the SIG LED | our PWR pilot lamp, lit with POWER (a choice, not the unit's meaning) |
| (ours) MIX | dry x (1 - MIX) + shaped x MIX |
| (ours) FOCUS | the detector listens through a one-pole low-pass, 2 kHz down to 60 Hz (left), or a high-pass, 40 Hz up to 4 kHz (right); the audio is never filtered |
| (ours) LIMIT | a soft clip: identity up to 0.708 (-3 dBFS), then a smooth knee towards 1.0 |

## Measured (`tests/dsp_test.cpp`, 48 kHz)

| Test | Result |
|---|---|
| defaults (Attack 0, Sustain 0, Mix 100) | bit-exact unity |
| POWER off | bit-exact |
| ATTACK +15 / -15 on a synthetic drum | onset +14.73 / -14.64 dB, tail +-0.03 dB |
| SUSTAIN +24 / -24 | tail +23.66 / -23.57 dB, onset +-0.01 dB |
| the same hit at 0 dBFS and -30 dBFS | 0.000 dB difference |
| steady sine | untouched |
| BENT off, and BENT on with every bend at 0 | bit-identical to stock |
| 20 s fuzz, random settings every block | finite, peak below 1.0 |
| CPU (unlinked, Focus, three bends) | 0.16 % of one PC core |

Level check (`briefs/level_check.exe`, the house rule): defaults +0.0 dB; programs -4.7 .. +1.8 dB; peaks at most 0.93
(Long Ring) with LIMIT on.

## The face: real against ours

| Real unit (photo) | Knockz |
|---|---|
| Two brushed-aluminium modules, a black stadium panel in each, Phillips screws top and bottom | the same; ours are 0.43 : 1 against the photo's 0.36 : 1, to fit the MPC screen |
| ATTACK and SUSTAIN: grey domed knobs with scales, arched names | the same, 270 degree sweep, scales numbered at our reading |
| a yellow LED top left | the PWR pilot lamp (the manual calls the LED SIG) |
| blue ON key, amber LINK key | the same, legend beside each key |
| OUTPUT GAIN: the biggest knob, arched name | the same, 1.2 x the ATTACK knob (the photo's is about 1.35 x; ours is limited by the screen height) |
| the model name arched along the bottom | "KNOCKZ" |
| the maker's logo plate | a plate with the GreasyCratez crate over GREASYCRATEZ |
| product name in the middle of the power panel | "Knockz" / "Transient Shaper" / GREASYCRATEZ |
| blue POWER button | the same; the one spin is faint record grooves around it (the power panel as a record's dead wax) |
| "MADE IN GERMANY" arched at the bottom | "MADE FOR MPC" |
| (not on the unit) | the graphite "OURS" module: MIX, SPEED, FOCUS, LIMIT and the DET SCOPE |

The DET SCOPE is two film strips (31 and 25 frames) bound to Attack and Sustain. They are drawn by `det_curves()` in
`tools/make_skin.py`, a Python twin of the gain law, so the picture shows the law. It is not a live meter, and it has not
yet been seen on the MPC.

A second-opinion review (2026-12-09) led to these changes:

- a bigger OUTPUT GAIN knob;
- baked text raised to 15 px where there was room;
- "Hz" on the Focus readout;
- fainter record grooves;
- a 1 px seam in the scope;
- the BENT notes and sticker moved off the traces.

Kept on purpose: the 13 px scale numbers and the PWR / KNOCKZ silkscreen (decorative, sized like the unit's print), the
BENT board's small part labels (house style on every board), and the short explainer under the scope.

## BENT (REV GC-64)

Bottle-green board, door-knocker mascot in the copper, two columns. Each bend is gated by BEND, and every law is ours:

| Bend | What it does in the code |
|---|---|
| Stab | the attack gain drives a spring (18 Hz, damping 0.15) instead of arriving directly: overshoot and bounce |
| Choke | extra tail cut on top of SUSTAIN, a chopping gate |
| Flutter | random drop-outs of the control voltage from its own xorshift RNG; the gain glides back over 1 ms |
| Ripple | the rectified signal leaks into the gain: AM at the waveform |
| Thump | each detected hit kicks a 52 Hz resonator into the output |
| Starve | a soft squash, x / (1 + abs(x)), blended in: the louder the shaped signal, the more it is crushed |
| Rect | Full / Half (one half-wave x 1.41) / Hold (a peak sample-and-hold every 96 samples) |

## Licence

MIT. All DSP is original. "SPL" and "Transient Designer" are trademarks of their owner. They appear in these notes
and the README only to name the model, and nowhere in the plugin.
