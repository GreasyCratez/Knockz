"""bent_spec.py - Knockz's BENT page: the DET board after a circuit bender got to it (drawn by tools/bent_board.py, the
family's shared board; this file only says what is on Knockz's board).

The board: the input buffer (U4), a full-wave rectifier (D1, D2), the two envelope-follower pairs of a Differential
Envelope circuit (U2: the attack pair with its slow-attack cap C4; U3: the sustain pair with its long-release cap C6),
the gain computer (U5) and a VCA (U1) with its control-voltage line. The bends:
  STAB     a coil soldered into the VCA's control line          -> the attack boost overshoots and bounces
  CHOKE    a bodge wire across the sustain cap C6                -> tails chopped like a gate
  FLUTTER  a cold joint on the follower's output (circled)       -> the control voltage drops out in stutters
  RIPPLE   the rectifier's smoothing cap C3 pulled (empty pads)  -> the VCA follows the waveform: grainy AM
  THUMP    a lead from the control line into the output amp      -> every hit adds a low thump
  STARVE   a trimpot in the VCA's supply rail                    -> it squashes as the gain rises
  RECT     three jumpers at the rectifier: FULL (stock) / HALF / HOLD
  BEND     the toggle that switches all of it in (down = the stock unit)
Bottle-green solder mask, a door knocker in the copper, REV GC-64.

Q-Links in COLUMNS (the house direction): left column (bank 1) Stab, Choke, Flutter, Ripple; right column (bank 2)
Thump, Starve, Rect, BEND. The two-column layout is registered here at import (the Lost Hertz / Puddlez way), so
bent_board.py stays identical to MoodRing's master. The bottle-green mask and the door knocker are registered here too.
"""

import math

import bent_board as bb

# ---- Knockz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("bottle", dict(sub=(8, 36, 24), pour=(20, 78, 52), hi=(28, 96, 64), hi2=(46, 124, 86),
                                   hatch=(42, 118, 80), panel=(6, 24, 16), line=(214, 236, 222), dim=(190, 220, 202),
                                   edge=(4, 26, 16), bevel=(40, 106, 74)))

_mascot_mask = bb.mascot_mask


def _knocker_mask(kind, x, y, s=1.0):
    """A door knocker: a round backplate with a scalloped rim and a boss, the hinge, a heavy ring and the strike plate."""
    if kind != "door knocker":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        (ax, ay) = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    # backplate: scalloped rim, a groove, a domed boss
    for k in range(16):
        a = 2 * math.pi * k / 16
        ell(110 + math.cos(a) * 62, 70 + math.sin(a) * 62, 14, 14)
    ell(110, 70, 64, 64)
    ell(110, 70, 50, 50, 0)
    ell(110, 70, 44, 44)
    ell(110, 70, 18, 18, 0)
    ell(110, 70, 12, 12)
    # the hinge at the bottom of the plate
    d.rectangle(bb.pts([T(92, 128), T(128, 142)]), fill=255)
    ell(110, 135, 9, 9, 0)
    # the ring: heavy, hanging from the hinge
    ell(110, 196, 58, 58)
    ell(110, 196, 42, 42, 0)
    # the strike plate under it
    ell(110, 266, 22, 12)
    ell(110, 266, 12, 6, 0)
    for k in range(3):                       # the knock: three little impact arcs
        extras.append((bb.bezier(T(158 + k * 14, 246 - k * 6), T(170 + k * 16, 256), T(170 + k * 16, 276), T(158 + k * 14, 286 + k * 6), 24), 2.0))
    dots.append((T(110, 70)[0], T(110, 70)[1], 3.5 * s))
    return m, extras, dots


bb.mascot_mask = _knocker_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
U4 = (470, 100)          # input buffer
U1 = (720, 100)          # the VCA
U6 = (880, 232)          # output amp
D1 = (430, 214)          # rectifier diodes
D2 = (430, 244)
C3 = (520, 228)          # the smoothing cap (pulled: empty pads)
U2 = (600, 330)          # attack follower pair
C4 = (730, 330)          # slow-attack cap
U3 = (640, 460)          # sustain follower pair
C6 = (790, 450)          # long-release cap (electrolytic)
COIL = (790, 196)        # STAB coil in the control line
JOINT = (600, 404)       # FLUTTER cold joint
RAIL = (880, 100)        # STARVE trimpot in the VCA's rail
JMP = (420, 330)         # RECT jumpers


def parts(d, lyr):
    _ = lyr
    bb.dip(d, U4[0], U4[1], 8, 96, 44, ["IN BUF", "TL072"], print_size=13)
    bb.silk_text(d, (U4[0] - 70, U4[1] - 40), "U4", 14)
    bb.dip(d, U1[0], U1[1], 8, 150, 56, ["VCA", "DET CORE"], print_size=14)
    bb.silk_text(d, (U1[0] - 96, U1[1] + 38), "U1", 14)
    bb.glass_diode(d, D1[0], D1[1], (210, 120, 60), (30, 30, 30))
    bb.glass_diode(d, D2[0], D2[1], (210, 120, 60), (30, 30, 30))
    bb.silk_text(d, (D1[0] - 52, D1[1] - 8), "D1", 12)
    bb.silk_text(d, (D2[0] - 52, D2[1] - 8), "D2", 12)
    for k in (-10, 10):                                     # C3: two empty pads where the cap was
        bb.solder_joint(d, C3[0] + k, C3[1], 5.0)
    bb.silk_rect(d, (C3[0] - 22, C3[1] - 14, C3[0] + 22, C3[1] + 14), r=6)
    bb.silk_text(d, (C3[0] - 10, C3[1] + 18), "C3", 12)
    bb.dip(d, U2[0], U2[1], 8, 96, 44, ["ENV ATK", "PAIR"], print_size=13)
    bb.silk_text(d, (U2[0] - 74, U2[1] - 40), "U2", 14)
    bb.film_box(d, C4[0], C4[1], 40, 22, "4u7")
    bb.silk_text(d, (C4[0] - 12, C4[1] + 18), "C4", 12)
    bb.dip(d, U3[0], U3[1], 8, 96, 44, ["ENV SUS", "PAIR"], print_size=13)
    bb.silk_text(d, (U3[0] - 74, U3[1] - 40), "U3", 14)
    bb.electrolytic(d, C6[0], C6[1], 17, "C6 47u")
    bb.film_box(d, COIL[0], COIL[1], 34, 26, "10mH", col=(196, 120, 52))
    bb.silk_text(d, (COIL[0] - 14, COIL[1] + 20), "L1", 12)
    bb.solder_joint(d, JOINT[0], JOINT[1], 6.5)
    bb.trimpot(d, RAIL[0], RAIL[1], 26, 120)
    bb.silk_text(d, (RAIL[0] - 14, RAIL[1] + 20), "V-", 12)
    bb.dip(d, U6[0], U6[1], 8, 90, 38, ["OUT", "NE5532"], print_size=13)
    bb.silk_text(d, (U6[0] + 54, U6[1] - 6), "U6", 14)
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 34 + k * 34 - 12, JMP[1] - 10, JMP[0] - 34 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 52, JMP[1] + 16), "JP1 FULL HALF HOLD", 12)
    bb.film_box(d, 560, 540, 34, 18, "100n")
    bb.silk_text(d, (556, 564), "C7", 12)
    bb.resistor(d, 380, 450, 540)
    bb.silk_text(d, (410, 516), "R9", 13)
    bb.resistor(d, 700, 770, 540)


SPEC = dict(
    mask="bottle",
    title="KNOCKZ",
    rev="REV GC-64",
    mascot=("door knocker", 610, 150, 0.74),
    seed=64,
    top=[
        dict(kind="knob", param="Stab", name="Stab", pad_dx=LPAD, to=(COIL[0] - 20, COIL[1] + 10),
             path=bb.route_hv(lpad(0), (COIL[0] - 20, COIL[1] + 10))),
        dict(kind="knob", param="Choke", name="Choke", pad_dx=LPAD, to=(C6[0] - 20, C6[1]),
             path=bb.route_hv(lpad(1), (C6[0] - 20, C6[1]))),
        dict(kind="knob", param="Flutter", name="Flutter", pad_dx=LPAD, to=(JOINT[0] - 10, JOINT[1]),
             path=bb.route_hv(lpad(2), (JOINT[0] - 10, JOINT[1]))),
        dict(kind="knob", param="Ripple", name="Ripple", pad_dx=LPAD, to=(C3[0] - 20, C3[1] + 10),
             path=bb.route_hv(lpad(3), (C3[0] - 20, C3[1] + 10))),
    ],
    bottom=[
        dict(kind="knob", param="Thump", name="Thump", pad_dx=RPAD, to=(U6[0] + 20, U6[1] + 20),
             path=bb.route_hv(rpad(0), (U6[0] + 20, U6[1] + 20))),
        dict(kind="knob", param="Starve", name="Starve", pad_dx=RPAD, to=(RAIL[0] + 14, RAIL[1] + 10),
             path=bb.route_hv(rpad(1), (RAIL[0] + 14, RAIL[1] + 10))),
        dict(kind="seg", param="Rect", name="Rect", options=["Full", "Half", "Hold"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U4[0] + 48, U4[1]), (U1[0] - 76, U1[1])],                                   # in buffer -> VCA
        [(U1[0] + 76, U1[1] + 12), (U6[0] - 46, U6[1] - 10)],                         # VCA -> out amp
        [(U4[0], U4[1] + 22), (D1[0], D1[1] - 8)],                                    # buffer -> rectifier
        [(D2[0] + 18, D2[1]), (U2[0] - 48, U2[1])],                                   # rectifier -> attack pair
        [(U2[0] + 48, U2[1]), (C4[0] - 22, C4[1])],                                   # attack pair -> its cap
        [(D2[0], D2[1] + 8), (U3[0] - 48, U3[1])],                                    # rectifier -> sustain pair
        [(U3[0] + 48, U3[1]), (C6[0] - 18, C6[1])],                                   # sustain pair -> its cap
        [(C4[0] + 22, C4[1]), (U1[0] + 40, U1[1] + 30)],                              # control line -> VCA
    ],
    parts=parts,
    tape=[(372, 470, 70, 20, -8, 64)],
    wires=[
        ((RAIL[0] - 12, RAIL[1] - 6), (830, 60), (790, 60), (U1[0] + 60, U1[1] - 30), (226, 60, 60)),             # STARVE -> VCA rail
        ((C6[0] - 18, C6[1] - 12), (770, 410), (812, 410), (C6[0] + 18, C6[1] - 12), (240, 200, 40)),              # CHOKE: across C6
        ((COIL[0] + 18, COIL[1]), (840, 220), (820, 160), (U1[0] + 50, U1[1] + 30), (60, 160, 236)),               # STAB coil -> control pin
    ],
    leads=[((U1[0] + 40, U1[1] + 30), (U6[0] - 40, U6[1] + 10), 20, 160, (220, 40, 40), 50)],                    # THUMP: CV -> out
    glue=[(COIL[0], COIL[1], 30, 24)],
    kapton=[(JMP[0] + 6, JMP[1] - 30, 56, 14, 8, 21)],
    sticker=(806, 330),
    notes=[
        (802, 142, "make it bounce", 19, -3),
        (840, 494, "short the tail", 19, 3),
        (690, 398, "cold joint!", 18, -3),
        (470, 168, "cap pulled", 19, 4),
        (870, 296, "hits thump", 19, -4),
        (560, 22, "starve the VCA", 19, 2),
        (380, 290, "pick a rectifier", 19, 4),
        (856, 574, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(360, 250)],
    tag=(850, 420),
    legend=(360, 570),
)

PRODUCT = "Knockz"
TABS = ["FRONT", "BENT"]
ACTIVE = 1
DEMO = {"Stab": (0.4, "40 %"), "Choke": (0.25, "25 %"), "Flutter": (0.0, "Off"), "Ripple": (0.35, "35 %"),
        "Thump": (0.5, "50 %"), "Starve": (0.15, "15 %"), "Rect": (0, ""), "Bend": (1, "")}
