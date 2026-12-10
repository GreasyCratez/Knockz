#!/usr/bin/env python3
"""Knockz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The FRONT page is the unit as it stands in its rack, drawn from the photo of the real one (briefs/Knockz-ref/): two
narrow modules side by side, each a brushed-aluminium frame with a Phillips screw top and bottom round a black
stadium-shaped panel.
  control panel  PWR pilot + ATTACK (-15..+15 dB), SUSTAIN (-24..+24 dB), the lit ON (blue) and LINK (amber) keys,
                 OUTPUT GAIN under its arched name, our name arched along the bottom where the maker's model name runs
  power panel    where the maker's logo plate, product name and "made in" line sit, ours: a crate logo plate, KNOCKZ /
                 TRANSIENT SHAPER, and the blue POWER button as the spindle of a record pressed into the black (the
                 one spin: the power panel is a record's dead wax), MADE FOR MPC arched along the bottom.
Things the unit does not have (parallel MIX, SPEED, FOCUS, LIMIT) are on an outboard module on the right, marked as
ours, with the DET SCOPE: one drum hit before (grey) and after (blue), two film strips bound to ATTACK and SUSTAIN.

Two tabs (function keys):
  FRONT  Q-Link column A = the control panel top to bottom (Attack, Sustain, On, Output; LINK is touch only),
         B = Power, D = Mix, Speed, Focus, Limit.
  BENT   the circuit-bent DET board (tools/bent_board.py, shared by the family; tools/bent_spec.py), two Q-Link columns:
         Stab, Choke, Flutter, Ripple | Thump, Starve, Rect, BEND.

One layout table drives both the TUI.json and the previews, so the previews show exactly the geometry the MPC gets
(text is approximate: the MPC draws live values in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/knock_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Output", "Attack", "Sustain", "On", "Link", "Power", "Mix", "Speed", "Focus", "Limit",
          "Stab", "Choke", "Flutter", "Ripple", "Thump", "Starve", "Rect", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Rect": ["Full", "Half", "Hold"]}
BOOLS = ["On", "Link", "Power", "Limit", "Bend"]
RANGES = {"Output": (-20.0, 10.0), "Attack": (-15.0, 15.0), "Sustain": (-24.0, 24.0), "Mix": (0.0, 100.0),
          "Speed": (-100.0, 100.0), "Focus": (-100.0, 100.0)}


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette (sampled from the photo: light brushed aluminium, a near-black panel, white print, grey knobs, a blue and an
# amber key, a blue power lamp, an amber pilot)
# ------------------------------------------------------------------------------------------------------------------
ALU_HI, ALU_LO = (214, 216, 220), (176, 179, 185)
PANEL_TOP, PANEL_BOT = (34, 35, 39), (14, 15, 17)
PRINT = (236, 238, 240)
PRINT_SOFT = (168, 172, 178)
BLUE = (70, 150, 255)
BLUE_HI = (190, 226, 255)
AMBER = (255, 168, 34)
RED_LAMP = (236, 56, 46)
SLOT_TEXT = (232, 236, 240)
BG_TOP, BG_BOT = (40, 42, 46), (14, 15, 17)
# ours: a graphite module with bone print (GreasyCratez colours, kept calm)
OUT_TOP, OUT_BOT = (40, 41, 44), (24, 25, 28)
BONE = (238, 236, 230)
BONE_SOFT = (176, 172, 164)
CRATE_RED = (226, 38, 43)
W, HT = 1280, 628
SS = 4

# --- the unit -------------------------------------------------------------------------------------------------------
MW, MH, MY = 262, 616, 6                    # one module: 262 x 616 (the photo's are 0.36 : 1; ours 0.43 : 1 for the screen)
CTRL_X, PWR_X = 14, 278
INSET_X, INSET_Y = 24, 44                   # the black stadium inside the aluminium
CX = CTRL_X + MW // 2                       # control panel centre line
PX = PWR_X + MW // 2                        # power panel centre line
IN_W = MW - 2 * INSET_X                     # 226
IN_TOP, IN_BOT = MY + INSET_Y, MY + MH - INSET_Y     # 50, 578
IN_R = IN_W // 2

SWEEP = 270.0
ATK = dict(cy=150, size=80, tick_r=(42, 47), num_r=56, slot_y=194, slot_w=60)
SUS = dict(cy=298, size=74, tick_r=(39, 44), num_r=52, slot_y=338, slot_w=60)
OUT = dict(cy=478, size=96, tick_r=(50, 55), num_r=65, slot_y=530, slot_w=56)
KEYS_CY = 377
KEY = 34
VAL_H = 20
LAMP = 22
PWR_BTN = 54
PWR_CY = 456

# --- the outboard module (ours) -------------------------------------------------------------------------------------
OB_X, OB_Y, OB_W, OB_H = 556, 6, 714, 616
CX_D = 640
OB_KNOB = 62
OB_CY = (140, 268, 396)
LIMIT_CY = 500
SCOPE_X, SCOPE_Y, SCOPE_H = 730, 108, 226
SCOPE_AW, SCOPE_SW = 150, 360               # attack window (0..30 ms), sustain window (30..700 ms)


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy, 'lm' = left, 'rm' = right."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def comp(dst, src, pos=(0, 0)):
    """Composite an RGBA picture onto dst (RGB canvases blend with paste + mask; RGBA with alpha_composite)."""
    if dst.mode == "RGB":
        dst.paste(src, pos, src)
    else:
        dst.alpha_composite(src, pos)


def hl_spot(im, box, alpha, blur=0.0):
    """A soft white highlight composited (not written) onto an RGBA asset."""
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse(box, fill=(255, 255, 255, alpha))
    if blur:
        lay = lay.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(im, lay)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    t = np.clip(np.hypot(xx - centre[0] * size, yy - centre[1] * size) / (size / 2), 0, 1) ** power
    a = np.array(inner, np.float32)[None, None, :] * (1 - t[..., None]) + np.array(outer, np.float32)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    a = math.radians(angle_deg)
    p = xx * math.cos(a) + yy * math.sin(a)
    t = (p - p.min()) / max(1e-6, p.max() - p.min())
    out = np.array(c1, np.float32)[None, None, :] * (1 - t[..., None]) + np.array(c2, np.float32)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


def arc_text(im, cx, cy, r, text, fnt, fill, centre_deg, outward_up=True, track=1.0):
    """Text along a circle. centre_deg: angle of the text's middle (0 = right, 90 = down, 270 = up, screen axes).
    outward_up: letters' tops point away from the centre (an arch over a knob); False = tops towards the centre
    (text along the bottom of a dial, read left to right)."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) + track for ch in text]
    total = sum(widths) - track
    span = total / r                                    # radians
    a = math.radians(centre_deg) + (-span / 2 if outward_up else span / 2)
    asc, desc = fnt.getmetrics()
    for ch, wch in zip(text, widths):
        half = (wch - track) / 2 / r
        mid = a + (half if outward_up else -half)
        x, y = cx + r * math.cos(mid), cy + r * math.sin(mid)
        g = Image.new("RGBA", (int(wch * 2 + 8), asc + desc + 8), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        gd.text((g.width / 2, g.height / 2), ch, font=fnt, fill=fill, anchor="mm")
        deg = math.degrees(mid)
        rot = (270.0 - deg) if outward_up else (90.0 - deg)
        g = g.rotate(rot, resample=Image.BICUBIC, expand=True)
        comp(im, g, (int(round(x - g.width / 2)), int(round(y - g.height / 2))))
        a += (wch / r) if outward_up else -(wch / r)


# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
def brushed(w, h, base_hi, base_lo, seed=3, vertical=False):
    """Brushed aluminium: a soft top-to-bottom gradient with fine grain streaks along the brushing."""
    rng = np.random.default_rng(seed)
    img = np.asarray(linear(w, h, base_hi, base_lo, 90), np.float32)
    if vertical:
        n = rng.normal(0, 1, (1, w)).repeat(h, 0) * 3.2 + rng.normal(0, 1, (h, w)) * 1.2
    else:
        n = rng.normal(0, 1, (h, 1)).repeat(w, 1) * 3.2 + rng.normal(0, 1, (h, w)) * 1.2
    n = np.asarray(Image.fromarray(np.clip(n * 8 + 128, 0, 255).astype(np.uint8), "L").filter(
        ImageFilter.BoxBlur(0.6)), np.float32) / 8 - 16
    return Image.fromarray(np.clip(img + n[..., None], 0, 255).astype(np.uint8), "RGB")


def stadium_mask(w, h, k=1):
    m = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=w * k // 2, fill=255)
    return downsample(m, w, h) if k > 1 else m


def frame_mask(w, h, bow=7, radius=26, k=4):
    """The module's aluminium outline: straight sides, top and bottom edges bowed outwards, rounded corners."""
    m = Image.new("L", (w * k, h * k), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, bow * k, w * k - 1, (h - bow) * k - 1], radius=radius * k, fill=255)
    d.ellipse([radius * k * 0.4, 0, w * k - radius * k * 0.4, bow * k * 2 + radius * k], fill=255)
    d.ellipse([radius * k * 0.4, (h - bow * 2) * k - radius * k, w * k - radius * k * 0.4, h * k - 1], fill=255)
    return downsample(m, w, h)


def screw(size):
    """A chrome Phillips pan-head screw from above."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.08, big * 0.14, big * 0.98, big * 1.0], fill=(0, 0, 0, 120))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.04)))
    head = radial(big, (250, 250, 252), (112, 114, 122), centre=(0.36, 0.30), power=0.9)
    im.paste(head, (0, 0), circle_mask(big, big * 0.42, c, c))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.42, c - big * 0.42, c + big * 0.42, c + big * 0.42], outline=(84, 86, 92, 255), width=SS)
    for ang in (35, 125):
        a = math.radians(ang)
        ux, uy = math.cos(a) * big * 0.27, math.sin(a) * big * 0.27
        d.line([(c - ux, c - uy), (c + ux, c + uy)], fill=(70, 72, 78, 255), width=int(big * 0.10))
        d.line([(c - ux + SS, c - uy + SS), (c + ux + SS, c + uy + SS)], fill=(236, 238, 242, 120), width=SS)
    return downsample(im, size, size)


def knob_strip(size, frames=127, sweep=SWEEP):
    """The unit's knob: a light-grey domed metal cap on a dark collar, a soft sheen from the top left, a dark pointer
    line from near the centre to the rim. One top-left light, contact shadow on the panel."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.10, big * 0.16, big * 0.98, big * 1.0], fill=(0, 0, 0, 170))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.035)))
    d = ImageDraw.Draw(base)
    d.ellipse([big * 0.05, big * 0.05, big * 0.95, big * 0.95], fill=(18, 18, 20, 255))            # the collar
    rim = radial(big, (196, 198, 204), (92, 94, 100), centre=(0.34, 0.30), power=0.85)                  # cap side
    base.paste(rim, (0, 0), circle_mask(big, big * 0.42, c, c))
    top = radial(big, (246, 247, 249), (150, 152, 158), centre=(0.38, 0.32), power=1.05)               # domed top
    base.paste(top, (0, 0), circle_mask(big, big * 0.35, c, c))
    d = ImageDraw.Draw(base)
    d.ellipse([c - big * 0.42, c - big * 0.42, c + big * 0.42, c + big * 0.42], outline=(60, 62, 68, 255), width=int(SS * 1.2))
    d.ellipse([c - big * 0.35, c - big * 0.35, c + big * 0.35, c + big * 0.35], outline=(120, 122, 128, 200), width=SS)
    hl = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(hl).ellipse([c - big * 0.24, c - big * 0.28, c - big * 0.02, c - big * 0.12], fill=(255, 255, 255, 150))
    base = Image.alpha_composite(base, hl.filter(ImageFilter.GaussianBlur(big * 0.03)))
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        ux, uy = math.cos(ang), math.sin(ang)
        p0 = (c + ux * big * 0.10, c + uy * big * 0.10)
        p1 = (c + ux * big * 0.40, c + uy * big * 0.40)
        dd.line([p0, p1], fill=(34, 34, 38, 255), width=int(big * 0.055))
        dd.line([(p0[0] - uy * SS, p0[1] + ux * SS), (p1[0] - uy * SS, p1[1] + ux * SS)], fill=(120, 120, 126, 255), width=SS)
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def square_key(on, colour, size=KEY):
    """A square lit key: a dark bezel and a translucent coloured cap that glows when on."""
    big = size * SS
    pad = int(big * 0.10)
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle([pad // 2, pad // 2, big - pad // 2, big - pad // 2], radius=big * 0.2, fill=rgba(colour, 170))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.08)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([pad, pad, big - pad, big - pad], radius=big * 0.16, fill=(12, 12, 14, 255), outline=(96, 98, 104, 255), width=SS)
    cap = int(big * 0.20)
    lo = mix(colour, (0, 0, 0), 0.25) if on else mix(colour, (14, 14, 16), 0.78)
    hi = mix(colour, (255, 255, 255), 0.55) if on else mix(colour, (30, 30, 34), 0.70)
    g = radial(big, hi, lo, centre=(0.42, 0.38), power=0.9)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).rounded_rectangle([cap, cap, big - cap, big - cap], radius=big * 0.10, fill=255)
    im.paste(g, (0, 0), m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([cap, cap, big - cap, big - cap], radius=big * 0.10, outline=rgba(mix(colour, (255, 255, 255), 0.3) if on else (70, 72, 78), 255), width=SS)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).line([(cap + SS * 3, cap + SS * 3), (big - cap - SS * 4, cap + SS * 3)], fill=(255, 255, 255, 140 if on else 50), width=SS)
    im = Image.alpha_composite(im, lay)
    return downsample(im, size, size)


def legend_key(text, on, colour, text_left):
    """A key with its printed legend baked in beside it (so the legend travels with the control)."""
    f = font(FONT_SEMI, 16)
    tw = int(ImageDraw.Draw(Image.new("RGBA", (4, 4))).textlength(text, font=f) + 2 * 1.2 * (len(text) - 1)) + 2
    w = KEY + 7 + tw
    im = Image.new("RGBA", (w, KEY), (0, 0, 0, 0))
    k = square_key(on, colour)
    d = ImageDraw.Draw(im)
    if text_left:
        tracked(d, (0, KEY / 2), text, f, rgba(PRINT), track=1.2, anchor="lm")
        im.alpha_composite(k, (w - KEY, 0))
    else:
        im.alpha_composite(k, (0, 0))
        tracked(d, (KEY + 7, KEY / 2), text, f, rgba(PRINT), track=1.2, anchor="lm")
    return im


def power_button(on, size=PWR_BTN):
    """The round blue POWER button: a chrome bezel, a frosted lens, lit from inside when on."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([big * 0.02, big * 0.02, big * 0.98, big * 0.98], fill=rgba(BLUE, 200))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.07)))
    bez = radial(big, (236, 238, 242), (84, 86, 94), centre=(0.34, 0.30), power=0.9)
    im.paste(bez, (0, 0), circle_mask(big, big * 0.34, c, c))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.34, c - big * 0.34, c + big * 0.34, c + big * 0.34], outline=(60, 62, 70, 255), width=SS)
    lens_hi = BLUE_HI if on else (70, 84, 104)
    lens_lo = (30, 110, 230) if on else (20, 26, 36)
    lens = radial(big, (255, 255, 255) if on else lens_hi, lens_lo, centre=(0.5, 0.5), power=0.7 if on else 1.0)
    im.paste(lens, (0, 0), circle_mask(big, big * 0.25, c, c))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.25, c - big * 0.25, c + big * 0.25, c + big * 0.25], outline=rgba(BLUE if on else (40, 50, 64), 255), width=SS)
    im = hl_spot(im, [c - big * 0.15, c - big * 0.19, c - big * 0.02, c - big * 0.10], 150, big * 0.01)
    return downsample(im, size, size)


def lamp_strip(size, colour):
    """The pilot lamp: a small domed LED in a dark ring; frame 0 dark, frame 1 lit."""
    out = Image.new("RGBA", (size, size * 2), (0, 0, 0, 0))
    for fi, on in enumerate((False, True)):
        big = size * SS
        c = big / 2
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if on:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([0, 0, big, big], fill=rgba(colour, 190))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.30, c - big * 0.30, c + big * 0.30, c + big * 0.30], fill=(10, 10, 12, 255), outline=(90, 92, 98, 255), width=SS)
        lens = radial(big, mix(colour, (255, 255, 255), 0.65) if on else (84, 70, 40), colour if on else (40, 32, 18), centre=(0.44, 0.40))
        im.paste(lens, (0, 0), circle_mask(big, big * 0.21, c, c))
        d = ImageDraw.Draw(im)
        im = hl_spot(im, [c - big * 0.12, c - big * 0.15, c - big * 0.02, c - big * 0.07], 170)
        out.paste(downsample(im, size, size), (0, fi * size))
    return out


# ------------------------------------------------------------------------------------------------------------------
# Scales and value slots (printed into the background)
# ------------------------------------------------------------------------------------------------------------------
def frac_to_angle(f):
    return math.radians(-90 - SWEEP / 2 + SWEEP * f)


def draw_scale(im, cx, cy, spec, labels, minor=None):
    """Ticks and numbers round a knob. labels: [(fraction 0..1, text)], minor: extra tick fractions."""
    d = ImageDraw.Draw(im, "RGBA")
    r0, r1 = spec["tick_r"]
    fnum = font(FONT_SEMI, 13)
    for f in (minor or []):
        a = frac_to_angle(f)
        d.line([(cx + math.cos(a) * (r0 + 2), cy + math.sin(a) * (r0 + 2)), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
               fill=rgba(PRINT, 150), width=1)
    for f, t in labels:
        a = frac_to_angle(f)
        d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
               fill=rgba(PRINT, 235), width=2)
        rn = spec["num_r"]
        d.text((cx + math.cos(a) * rn, cy + math.sin(a) * rn), t, font=fnum, fill=rgba(PRINT, 230), anchor="mm")


def draw_slot(im, cx, y, w):
    """The live value's window: an engraved dark slot with a thin bright lower lip, like a small display."""
    big = Image.new("RGBA", (w * SS, VAL_H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([0, 0, w * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=(4, 4, 6, 255), outline=(70, 72, 78, 255), width=SS)
    d.arc([SS, SS, w * SS - SS, VAL_H * SS * 2 - SS], 200, 340, fill=(0, 0, 0, 255), width=SS * 2)
    comp(im, downsample(big, w, VAL_H), (int(cx - w / 2), int(y)))


def frac(name, v):
    lo, hi = RANGES[name]
    return (v - lo) / (hi - lo)


# ------------------------------------------------------------------------------------------------------------------
# The two modules
# ------------------------------------------------------------------------------------------------------------------
def draw_module(im, x0, seed):
    """Aluminium frame + black stadium panel + two screws. Returns nothing; draws into im."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    m = frame_mask(MW, MH)
    sh.paste((0, 0, 0, 170), (x0 + 4, MY + 8), m)
    comp(im, sh.filter(ImageFilter.GaussianBlur(9)))
    alu = brushed(MW, MH, ALU_HI, ALU_LO, seed=seed).convert("RGBA")
    # edge light: brighter left / top, darker right / bottom
    edge = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
    ed = ImageDraw.Draw(edge)
    ed.line([(2, 30), (2, MH - 30)], fill=(255, 255, 255, 90), width=3)
    ed.line([(MW - 3, 30), (MW - 3, MH - 30)], fill=(0, 0, 0, 80), width=3)
    alu = Image.alpha_composite(alu, edge.filter(ImageFilter.GaussianBlur(1.5)))
    im.paste(alu, (x0, MY), m)
    d = ImageDraw.Draw(im, "RGBA")
    # outline of the frame
    om = m.filter(ImageFilter.FIND_EDGES)
    ol = Image.new("RGBA", (MW, MH), (70, 72, 78, 0))
    ol.putalpha(om.point(lambda v: min(255, v * 2)))
    comp(im, ol, (x0, MY))
    # the recess the panel sits in: a dark lip, then the panel
    px0, py0 = x0 + INSET_X, IN_TOP
    lip = stadium_mask(IN_W + 6, IN_BOT - IN_TOP + 6, 4)
    im.paste((92, 94, 100, 255), (px0 - 3, py0 - 3), lip)
    hi_lip = Image.new("RGBA", (IN_W + 6, IN_BOT - IN_TOP + 6), (0, 0, 0, 0))
    ImageDraw.Draw(hi_lip).rounded_rectangle([0, 0, IN_W + 5, IN_BOT - IN_TOP + 5], radius=(IN_W + 6) // 2, outline=(236, 238, 242, 200), width=2)
    comp(im, hi_lip, (px0 - 3, py0 - 1))
    panel = linear(IN_W, IN_BOT - IN_TOP, PANEL_TOP, PANEL_BOT, 90).convert("RGBA")
    # a faint satin grain on the black, and an inner shadow along the top (it sits a little lower than the frame)
    rng = np.random.default_rng(seed + 9)
    g = np.asarray(panel, np.float32)
    g[..., :3] += rng.normal(0, 1.4, g.shape[:2])[..., None]
    panel = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8), "RGBA")
    inner = Image.new("RGBA", panel.size, (0, 0, 0, 0))
    ImageDraw.Draw(inner).rounded_rectangle([-6, -2, IN_W + 5, IN_BOT - IN_TOP + 30], radius=IN_W // 2 + 4, outline=(0, 0, 0, 200), width=10)
    panel = Image.alpha_composite(panel, inner.filter(ImageFilter.GaussianBlur(5)))
    im.paste(panel, (px0, py0), stadium_mask(IN_W, IN_BOT - IN_TOP, 4))
    sc = screw(22)
    comp(im, sc, (x0 + MW // 2 - 11, MY + 11))
    comp(im, sc, (x0 + MW // 2 - 11, MY + MH - 33))
    _ = d


def draw_control_panel(im):
    draw_module(im, CTRL_X, 3)
    d = ImageDraw.Draw(im, "RGBA")
    cap = font(FONT_SEMI, 17)
    arc_text(im, CX, ATK["cy"], 71, "ATTACK", cap, rgba(PRINT), 270, outward_up=True, track=1.6)
    tracked(d, (CX - 62, 96), "PWR", font(FONT_SEMI, 13), rgba(PRINT_SOFT), track=0.8)
    arc_text(im, CX, SUS["cy"], 67, "SUSTAIN", cap, rgba(PRINT), 270, outward_up=True, track=1.6)
    # scales
    draw_scale(im, CX, ATK["cy"], ATK, [(frac("Attack", v), ("%+d" % v) if v else "0") for v in (-15, -10, -5, 0, 5, 10, 15)],
               minor=[frac("Attack", v) for v in range(-15, 16, 1) if v % 5])
    draw_scale(im, CX, SUS["cy"], SUS, [(frac("Sustain", v), ("%+d" % v) if v else "0") for v in (-24, -16, -8, 0, 8, 16, 24)],
               minor=[frac("Sustain", v) for v in range(-24, 25, 2) if v % 8])
    draw_scale(im, CX, OUT["cy"], OUT, [(frac("Output", v), ("%+d" % v) if v else "0") for v in (-20, -10, -5, 0, 5, 10)],
               minor=[frac("Output", v) for v in range(-20, 11, 1) if v % 5 and v > -10] + [frac("Output", -15)])
    arc_text(im, CX, OUT["cy"], 86, "OUTPUT GAIN", font(FONT_SEMI, 16), rgba(PRINT), 270, outward_up=True, track=1.6)
    arc_text(im, CX, OUT["cy"], 88, "KNOCKZ", font(FONT_SEMI, 13), rgba(PRINT_SOFT), 90, outward_up=False, track=2.6)
    for spec in (ATK, SUS, OUT):
        draw_slot(im, CX, spec["slot_y"], spec["slot_w"])


def crate_icon(d, x, y, s, col, a=255):
    """Our record crate: a slatted box with three record edges standing in it."""
    c = rgba(col, a)
    w, h = 34 * s, 22 * s
    for k in range(3):
        rx = x + (6 + k * 9) * s
        d.ellipse([rx, y - 10 * s, rx + 14 * s, y + 4 * s], outline=c, width=max(1, int(1.6 * s)))
    d.rectangle([x, y, x + w, y + h], outline=c, width=max(1, int(2 * s)))
    for k in (1, 2):
        d.line([(x, y + h * k / 3), (x + w, y + h * k / 3)], fill=c, width=max(1, int(1.4 * s)))
    d.rectangle([x + w * 0.36, y + h * 0.40, x + w * 0.64, y + h * 0.58], fill=c)


def draw_power_panel(im):
    draw_module(im, PWR_X, 5)
    d = ImageDraw.Draw(im, "RGBA")
    # the logo plate, where the maker's sits: a slightly lighter, satin-black plate with our crate and name
    pw_, ph_ = 128, 62
    px0, py0 = PX - pw_ // 2, 98
    plate = linear(pw_, ph_, (54, 55, 60), (30, 31, 35), 90).convert("RGBA")
    pm = Image.new("L", (pw_ * 4, ph_ * 4), 0)
    ImageDraw.Draw(pm).rounded_rectangle([0, 0, pw_ * 4 - 1, ph_ * 4 - 1], radius=24, fill=255)
    im.paste(plate, (px0, py0), downsample(pm, pw_, ph_))
    d.rounded_rectangle([px0, py0, px0 + pw_ - 1, py0 + ph_ - 1], radius=6, outline=(84, 86, 92, 255), width=1)
    d.line([(px0 + 6, py0 + 1), (px0 + pw_ - 7, py0 + 1)], fill=(255, 255, 255, 50), width=1)
    big = Image.new("RGBA", (pw_ * 4, ph_ * 4), (0, 0, 0, 0))
    bd = ImageDraw.Draw(big)
    crate_icon(bd, 14 * 4, 22 * 4, 3.0, PRINT)
    tracked(bd, (pw_ * 4 * 0.67, ph_ * 4 * 0.47), "gc", font(FONT_SEMI, 190), rgba(PRINT), track=2, anchor="mm")
    comp(im, downsample(big, pw_, ph_), (px0, py0))
    # the product name, where the maker's two lines sit
    name_col = (222, 224, 228)
    tracked(d, (PX, 236), "Knockz", font(FONT_SEMI, 38), rgba(name_col), track=1.0)
    tracked(d, (PX, 272), "Transient Shaper", font(FONT_SEMI, 21), rgba(name_col), track=0.8)
    tracked(d, (PX, 298), "GREASYCRATEZ", font(FONT_SEMI, 15), rgba(PRINT_SOFT), track=3.0)
    # the spin: a record pressed into the black, the POWER button its spindle
    rec = Image.new("RGBA", (W * 2, HT * 2), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rec)
    cx2, cy2 = PX * 2, PWR_CY * 2
    rnd = random.Random(64)
    for r in range(100, 162, 3):
        a = 14 + int(7 * math.sin(r * 0.31)) + rnd.randint(-3, 3)
        rd.ellipse([cx2 - r, cy2 - r, cx2 + r, cy2 + r], outline=(255, 255, 255, max(6, a)), width=1)
    rd.ellipse([cx2 - 162, cy2 - 162, cx2 + 162, cy2 + 162], outline=(255, 255, 255, 30), width=2)   # the lead-in edge
    # the sheen of a record under a lamp: two opposite wedges a little brighter
    for a0 in (-60, 120):
        for k in range(14):
            rd.arc([cx2 - 160, cy2 - 160, cx2 + 160, cy2 + 160], a0 - 14 + k * 2, a0 - 12 + k * 2, fill=(255, 255, 255, 6), width=60)
    rd.ellipse([cx2 - 92, cy2 - 92, cx2 + 92, cy2 + 92], fill=(26, 27, 31, 255), outline=(70, 72, 78, 255), width=2)   # the label
    comp(im, downsample(rec, W, HT))
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (PX, PWR_CY - 34), "POWER", font(FONT_SEMI, 14), rgba(PRINT), track=1.4)
    arc_text(im, PX, IN_BOT - IN_R, 98, "MADE FOR MPC", font(FONT_SEMI, 15), rgba(PRINT_SOFT), 90, outward_up=False, track=2.4)


# ------------------------------------------------------------------------------------------------------------------
# The outboard module (ours) and the DET scope
# ------------------------------------------------------------------------------------------------------------------
def det_curves(attack_db, sustain_db, fs=8000.0, secs=0.70):
    """Python twin of the engine's detector on one synthetic hit (a 1 ms rise, a 120 ms decay), at a low rate: returns
    (t, env, shaped) in linear amplitude. Close enough to draw; the plugin's own numbers are in the tests."""
    n = int(fs * secs)
    t = np.arange(n) / fs
    env = np.where(t < 0.001, t / 0.001, np.exp(-(t - 0.001) / 0.12))
    env = np.concatenate([np.zeros(int(fs * 0.004)), env])[:n]
    c = lambda ms: 1.0 - math.exp(-1.0 / (ms * 0.001 * fs))
    a_slow, r_atk, r_sf, r_ss, r_pk = c(12), c(60), c(40), c(350), c(15)
    hold_n = int(0.012 * fs)
    p = a1 = a2 = s1 = s2 = 0.0
    hold = 0
    out = np.zeros(n)
    eps = 1e-9
    for i in range(n):
        a = env[i]
        if a >= p:
            p, hold = a, hold_n
        elif hold > 0:
            hold -= 1
        else:
            p += r_pk * (a - p)
        e = p
        a1 = e if e > a1 else a1 + r_atk * (e - a1)
        a2 += (a_slow if e > a2 else r_atk) * (e - a2)
        s1 = e if e > s1 else s1 + r_sf * (e - s1)
        s2 = e if e > s2 else s2 + r_ss * (e - s2)
        da = max(0.0, 20 * math.log10((a1 + eps) / (a2 + eps)) - 0.3)
        ds = max(0.0, 20 * math.log10((s2 + eps) / (s1 + eps)) - 0.3)
        gate = min(1.0, max(0.0, (20 * math.log10(s2 + eps) + 84) / 20))
        g = (attack_db * min(1.0, da / 8.0) + sustain_db * min(1.0, ds / 12.0)) * gate
        out[i] = a * 10 ** (g / 20)
    return t, env, out


def amp_to_y(a, h, floor_db=-54.0, top_db=12.0):
    db = 20 * np.log10(np.maximum(a, 1e-6))
    return np.clip((db - floor_db) / (top_db - floor_db), 0, 1) * (h / 2 - 6)


def scope_frame(attack_db, sustain_db, part, w, h):
    """One frame of the DET scope: the hit's envelope as a mirrored silhouette (dB scale), original grey, shaped blue.
    part: 'a' = 0..30 ms, 's' = 30..700 ms (log-ish time so the decay reads)."""
    t, env, shaped = det_curves(attack_db if part == "a" else 0.0, sustain_db if part == "s" else 0.0)
    if part == "a":
        sel = t <= 0.030
        xs = t[sel] / 0.030
    else:
        sel = t >= 0.030
        xs = (t[sel] - 0.030) / (0.700 - 0.030)
    k = 3
    big = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    mid = h * k / 2
    for arr, fill, line in ((env[sel], (150, 154, 162, 70), (170, 174, 182, 190)), (shaped[sel], rgba(BLUE, 92), rgba(BLUE_HI, 255))):
        ys = amp_to_y(arr, h) * k
        px = xs * (w * k - 1)
        top = list(zip(px, mid - ys))
        bot = list(zip(px[::-1], (mid + ys)[::-1]))
        d.polygon(top + bot, fill=fill)
        d.line(top, fill=line, width=k)
        d.line(bot[::-1], fill=line, width=k)
    return downsample(big, w, h)


def scope_strip(name, part, w, h, frames):
    lo, hi = RANGES[name]
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = lo + (hi - lo) * fi / (frames - 1)
        strip.paste(scope_frame(v, v, part, w, h), (0, fi * h))
    return strip


def draw_outboard(im):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([OB_X + 4, OB_Y + 8, OB_X + OB_W + 4, OB_Y + OB_H + 8], radius=22, fill=(0, 0, 0, 150))
    comp(im, sh.filter(ImageFilter.GaussianBlur(9)))
    body = brushed(OB_W, OB_H, OUT_TOP, OUT_BOT, seed=21).convert("RGBA")
    m = Image.new("L", (OB_W * 4, OB_H * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, OB_W * 4 - 1, OB_H * 4 - 1], radius=88, fill=255)
    im.paste(body, (OB_X, OB_Y), downsample(m, OB_W, OB_H))
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([OB_X, OB_Y, OB_X + OB_W - 1, OB_Y + OB_H - 1], radius=22, outline=(84, 86, 92, 255), width=2)
    d.rounded_rectangle([OB_X + 3, OB_Y + 3, OB_X + OB_W - 4, OB_Y + OB_H - 4], radius=19, outline=(255, 255, 255, 28), width=1)
    # header
    tracked(d, (OB_X + 30, 34), "OURS", font(FONT_SEMI, 17), rgba(CRATE_RED), track=3, anchor="lm")
    tracked(d, (OB_X + 90, 34), "OUTSIDE THE BOX: NOT ON THE UNIT", font(FONT_SEMI, 15), rgba(BONE_SOFT), track=2.2, anchor="lm")
    d.line([(OB_X + 28, 50), (OB_X + OB_W - 28, 50)], fill=rgba(BONE, 50), width=1)
    # column D names
    lab = font(FONT_SEMI, 17)
    for cy, nm in zip(OB_CY, ("MIX", "SPEED", "FOCUS")):
        tracked(d, (CX_D, cy - OB_KNOB // 2 - 19), nm, lab, rgba(BONE), track=2.0)
    # a light tick ring under each knob (ends and centre), no words: the value says it
    for cy in OB_CY:
        for f in (0.0, 0.25, 0.5, 0.75, 1.0):
            a = frac_to_angle(f)
            d.line([(CX_D + math.cos(a) * 35, cy + math.sin(a) * 35), (CX_D + math.cos(a) * 40, cy + math.sin(a) * 40)],
                   fill=rgba(BONE, 160 if f in (0.0, 0.5, 1.0) else 90), width=2)
        draw_slot(im, CX_D, cy + OB_KNOB // 2 + 8, 74)
    # the DET scope: a dark glass window, a grid, the two halves' names
    sx0, sy0 = SCOPE_X - 12, SCOPE_Y - 12
    sw_, sh_ = SCOPE_AW + SCOPE_SW + 24 + 1, SCOPE_H + 24
    gl = linear(sw_, sh_, (10, 14, 20), (4, 6, 9), 90).convert("RGBA")
    gm = Image.new("L", (sw_ * 4, sh_ * 4), 0)
    ImageDraw.Draw(gm).rounded_rectangle([0, 0, sw_ * 4 - 1, sh_ * 4 - 1], radius=40, fill=255)
    im.paste(gl, (sx0, sy0), downsample(gm, sw_, sh_))
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([sx0, sy0, sx0 + sw_ - 1, sy0 + sh_ - 1], radius=10, outline=(84, 86, 92, 255), width=2)
    gx1 = SCOPE_X + SCOPE_AW + 1
    for k in range(1, 6):
        y = SCOPE_Y + SCOPE_H * k / 6
        d.line([(SCOPE_X, y), (SCOPE_X + SCOPE_AW + 1 + SCOPE_SW, y)], fill=(255, 255, 255, 14), width=1)
    for k in range(1, 3):
        x = SCOPE_X + SCOPE_AW * k / 3
        d.line([(x, SCOPE_Y), (x, SCOPE_Y + SCOPE_H)], fill=(255, 255, 255, 14), width=1)
    for k in range(1, 6):
        x = gx1 + SCOPE_SW * k / 6
        d.line([(x, SCOPE_Y), (x, SCOPE_Y + SCOPE_H)], fill=(255, 255, 255, 14), width=1)
    d.line([(gx1 - 1, SCOPE_Y + 4), (gx1 - 1, SCOPE_Y + SCOPE_H - 4)], fill=(255, 255, 255, 40), width=1)
    tracked(d, (SCOPE_X + SCOPE_AW / 2, SCOPE_Y + SCOPE_H + 28), "ATTACK  0-30 ms", font(FONT_SEMI, 15), rgba(BONE), track=1.4)
    tracked(d, (gx1 + SCOPE_SW / 2, SCOPE_Y + SCOPE_H + 28), "SUSTAIN  30-700 ms", font(FONT_SEMI, 15), rgba(BONE), track=1.4)
    tracked(d, (SCOPE_X - 2, SCOPE_Y - 26), "DET SCOPE", font(FONT_SEMI, 15), rgba(BLUE_HI), track=2.4, anchor="lm")
    tracked(d, (SCOPE_X + 108, SCOPE_Y - 26), "one hit, before (grey) and after (blue)", font(FONT_MED, 15), rgba(BONE_SOFT), track=0.6, anchor="lm")
    # how it works, in plain words
    body_f = font(FONT_MED, 17)
    lines = ("No threshold. Two pairs of envelope followers watch",
             "the signal; only the difference between them moves",
             "the gain, so a quiet hit is shaped like a loud one.",
             "ATTACK: the first milliseconds. SUSTAIN: the tail.")
    for k, t in enumerate(lines):
        d.text((SCOPE_X - 4, 400 + k * 25), t, font=body_f, fill=rgba(BONE_SOFT))
    # limit key caption and our signature
    tracked(d, (CX_D, LIMIT_CY + KEY // 2 + 16), "SOFT CLIP AT -3 dB", font(FONT_MED, 15), rgba(BONE_SOFT), track=1.0)
    crate_icon(d, 1080, 544, 1.5, BONE_SOFT, 220)
    tracked(d, (1140, 568), "GreasyCratez", font(FONT_SEMI, 19), rgba(BONE), track=1.2, anchor="lm")
    tracked(d, (SCOPE_X - 4, 574), "CRATE-DUG FILTH", font(FONT_SEMI, 15), rgba(BONE_SOFT), track=2.0, anchor="lm")


def draw_front_tab():
    im = linear(W, HT, BG_TOP, BG_BOT, 90)          # an RGB canvas: semi-transparent strokes blend
    draw_control_panel(im)
    draw_power_panel(im)
    draw_outboard(im)
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def front_widgets():
    wg = []
    for p, spec in (("Attack", ATK), ("Sustain", SUS), ("Output", OUT)):
        wg.append(dict(kind="knob", param=p, cx=CX, cy=spec["cy"], size=spec["size"], strip="knob_%d.png" % spec["size"],
                       pill=spec["slot_y"] - (spec["cy"] + spec["size"] // 2), pw=spec["slot_w"], vcol=SLOT_TEXT, col="A"))
    on_w = legend_key("ON", True, BLUE, True).width
    link_w = legend_key("LINK", True, AMBER, False).width
    wg.append(dict(kind="key", param="On", x=CX - 30 - on_w, y=KEYS_CY - KEY // 2, w=on_w, h=KEY, img="key_on", col="A"))
    wg.append(dict(kind="key", param="Link", x=CX + 30, y=KEYS_CY - KEY // 2, w=link_w, h=KEY, img="key_link", col="", frame="A"))
    wg.append(dict(kind="lamp", param="Power", cx=CX - 62, cy=80, size=LAMP, strip="lamp_amber.png", frames=2, col=""))
    wg.append(dict(kind="key", param="Power", x=PX - PWR_BTN // 2, y=PWR_CY + 10 - PWR_BTN // 2, w=PWR_BTN, h=PWR_BTN, img="power", col="B"))
    for r, p in enumerate(("Mix", "Speed", "Focus")):
        wg.append(dict(kind="knob", param=p, cx=CX_D, cy=OB_CY[r], size=OB_KNOB, strip="knob_%d.png" % OB_KNOB, pill=8, pw=74,
                       vcol=SLOT_TEXT, col="D"))
    lim_w = legend_key("LIMIT", True, RED_LAMP, False).width
    wg.append(dict(kind="key", param="Limit", x=CX_D - lim_w // 2, y=LIMIT_CY - KEY // 2, w=lim_w, h=KEY, img="key_limit", col="D"))
    wg.append(dict(kind="scope", param="Attack", x=SCOPE_X, y=SCOPE_Y, w=SCOPE_AW, h=SCOPE_H, strip="scope_attack.png", frames=31, col=""))
    wg.append(dict(kind="scope", param="Sustain", x=SCOPE_X + SCOPE_AW + 1, y=SCOPE_Y, w=SCOPE_SW, h=SCOPE_H, strip="scope_sustain.png",
                   frames=25, col=""))
    return wg


FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def cell_w(size):
    return size + 30


def knob_cell_def(strip, size, vcol, pill_dy, pw):
    """Knob + value readout. The cell is the knob plus its value slot below (the scale and names are in the background)."""
    w = cell_w(size)
    h = size + pill_dy + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcol), 16.0), "%d %d %d %d" % ((w - pw) // 2, size + pill_dy, pw, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000"), w, h


cell_defs_size = {}


def cell_name(wd):
    return "knob_%d_%d_%d" % (wd["size"], wd["pill"], wd["pw"])


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
def build_tui(widgets, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff16171a"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = cell_name(wd)
            cw, chh = cell_defs_size[name]
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
        elif k == "key":
            ch.append(entry(p + " key", "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k in ("lamp", "scope"):
            if k == "lamp":
                s = wd["size"]
                box = (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s)
            else:
                box = (wd["x"], wd["y"], wd["w"], wd["h"])
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " " + k, "Image", strip, "%d %d %d %d" % box, "No", "Hide", "Always", remap=remap))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "FRONT"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, bgc, bg_image="bg_front.png")),
                ("qlinkBoundsData", front_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        cw = cell_w(wd["size"])
        return wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, wd["size"] + wd["pill"] + VAL_H
    if k == "lamp":
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_qrect(col, gap=10):
    boxes = [widget_box(wd) for wd in front_widgets() if wd.get("col") == col or wd.get("frame") == col]
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in boxes) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in boxes) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def front_qrects():
    return [column_qrect("A", 8), column_qrect("B", 5), column_qrect("D", 8)]


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    front = [["Attack", "Sustain", "On", "Output"], ["Power", None, None, None], ["Mix", "Speed", "Focus", "Limit"], [None] * 4]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(front))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap([["Attack", "Sustain", "Output", "Mix"], ["Speed", "Focus", "On", "Link"], ["Limit", "Power", None, None], [None] * 4])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Output": 0.0, "Attack": 9.0, "Sustain": -6.0, "On": 1, "Link": 1, "Power": 1, "Mix": 100.0, "Speed": 0.0,
        "Focus": -55.0, "Limit": 1}
DEMO_TEXT = {"Output": "0 dB", "Attack": "+9.0 dB", "Sustain": "-6.0 dB", "Mix": "100 %", "Speed": "x1.00", "Focus": "LP 293 Hz"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    return frac(p, v)


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 15)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            comp(im, frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            py_ = wd["cy"] - s // 2 + s + wd["pill"]
            tracked(d, (wd["cx"], py_ + VAL_H / 2), DEMO_TEXT.get(p, ""), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "key":
            on = norm_of(p) >= 0.5
            comp(im, assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "lamp":
            s = wd["size"]
            comp(im, frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "scope":
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            comp(im, frame(assets[wd["strip"]], fi, wd["frames"]), (wd["x"], wd["y"]))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    for s in sorted({ATK["size"], SUS["size"], OUT["size"], OB_KNOB}):
        save("knob_%d.png" % s, knob_strip(s))
    for on in (True, False):
        sfx = "_on.png" if on else "_off.png"
        save("key_on" + sfx, legend_key("ON", on, BLUE, True))
        save("key_link" + sfx, legend_key("LINK", on, AMBER, False))
        save("key_limit" + sfx, legend_key("LIMIT", on, RED_LAMP, False))
        save("power" + sfx, power_button(on))
    save("lamp_amber.png", lamp_strip(LAMP, AMBER))
    save("scope_attack.png", scope_strip("Attack", "a", SCOPE_AW, SCOPE_H, 31))
    save("scope_sustain.png", scope_strip("Sustain", "s", SCOPE_SW, SCOPE_H, 25))

    bg = draw_front_tab()
    bg.save(os.path.join(a.out, "bg_front.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in front_widgets():
        if wd["kind"] == "knob":
            name = cell_name(wd)
            if name not in cell_defs:
                cd, cw, chh = knob_cell_def(wd["strip"], wd["size"], wd["vcol"], wd["pill"], wd["pw"])
                cell_defs[name] = cd
                cell_defs_size[name] = (cw, chh)
    tui = build_tui(front_widgets(), cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg, front_widgets(), assets, front_qrects()).convert("RGB").save(os.path.join(a.preview, "Knockz - FRONT.png"))
        render_preview(bg, front_widgets(), assets, None).convert("RGB").save(os.path.join(a.preview, "Knockz - FRONT (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Knockz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
