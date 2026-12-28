"""FEED (design D11b, task 7.6): breech rail, gravity hopper (10 rounds) and the JF-0826B pusher.
Launcher frame (origin at the nip, x forward, z up, round axis = x axis).

The bottom round lies in the rail with its tail on the plunger (gravity holds it there at +10..+40 deg)
and its nose at nose_rest. One stroke pushes the nose past the grab point; the wheels take it. The
hopper's front wall starts above round 1 (z 10.5), so round 2 stays behind; it drops into the rail
when round 1 has gone. Rail and hopper are sized for Ø17 + clearance along the whole length, so
rounds load either way round (D11g). Everything the tilted tyres need is cut from the rail and
hopper with launcher.keep_out().
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cycloidal as C  # noqa: E402
import dummies as D  # noqa: E402
import features as F  # noqa: E402
import launcher as LN  # noqa: E402
import layout as LAY  # noqa: E402
from purchased import ROUND, SOLENOID_JF0826B, M3  # noqa: E402

B = C.B
MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)
L = LAY.derive()
COMPONENT = "FEED"

HX0, HX1 = L["hopper_in_x"]                 # hopper inner x (rear wall face .. front wall face)
HY = L["hopper_in_y"]
WT = L["hopper_wall"]
R_IN = HY                                   # rail trough radius = hopper half width
RAIL_TOP = 6.0
RAIL_Y = 15.0
RAIL_Y_FRONT = 12.0                         # beside the rods' inner clamps (y 14) and the wheel seats
NARROW_X = -48.0
RAIL_X0 = HX0 - WT
RAIL_X1 = L["rail_floor_x1"]
LB_X0 = LN.LB_X[0]
FLOOR_TOP_L = L["floor_z"][1]               # receiver floor top (barrel frame z = launcher frame z)
RAIL_SCREWS = [(RAIL_X0 + 6, 11.0), (RAIL_X0 + 6, -11.0), (LB_X0 - 12, 11.0), (LB_X0 - 12, -11.0)]
HOP_SCREWS = [(RAIL_X0 + 6, 12.5), (RAIL_X0 + 6, -12.5), (NARROW_X - 6, 12.5), (NARROW_X - 6, -12.5)]
SOL_X0, SOL_X1 = L["sol_x"]
SAD_Y = 15.5
SAD_Z1 = SOLENOID_JF0826B["frame"][2] / 2


def tyre_cut():
    return LN.keep_out(-1, L["skew"], 0.0, grow=1.5) + LN.keep_out(1, L["skew"], 0.0, grow=1.5)


def xbox(x0, x1, y0, y1, z0, z1):
    return B.Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * B.Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def rail():
    r = xbox(RAIL_X0, NARROW_X, -RAIL_Y, RAIL_Y, LN.LB_Z1, RAIL_TOP)
    r += xbox(NARROW_X - 0.01, RAIL_X1, -RAIL_Y_FRONT, RAIL_Y_FRONT, LN.LB_Z1, RAIL_TOP)
    r += xbox(RAIL_X0, LB_X0 - 0.5, -RAIL_Y, RAIL_Y, FLOOR_TOP_L, LN.LB_Z1 + 0.01)   # leg on the receiver floor
    r -= F.cyl(2 * R_IN, RAIL_X1 - HX0 + 1, at=(HX0, 0, 0), into=(1, 0, 0))
    r -= xbox(HX0, RAIL_X1 + 1, -HY, HY, 0, RAIL_TOP + 1)
    r -= F.cyl(SOLENOID_JF0826B["push_d"] + 1.0, WT + 2, at=(RAIL_X0 - 1, 0, 0), into=(1, 0, 0))
    for x, y in RAIL_SCREWS:
        r -= F.screw((x, y, RAIL_TOP), into=(0, 0, -1), length=60, head_depth=35.0)   # counterbore down to 5 mm above the leg bottom
    for x, y in HOP_SCREWS:
        r -= F.insert((x, y, RAIL_TOP), into=(0, 0, -1))
    return r - tyre_cut()


def hopper():
    top = L["hopper_top"]
    h = xbox(HX0 - WT, HX1 + WT, -HY - WT, HY + WT, RAIL_TOP, top)
    h += xbox(RAIL_X0, NARROW_X, -RAIL_Y, RAIL_Y, RAIL_TOP, RAIL_TOP + 4.0)          # flange on the rail
    h -= xbox(HX0, HX1, -HY, HY, RAIL_TOP - 1, top + 1)
    h -= xbox(HX1 - 1, HX1 + WT + 1, -HY - WT - 1, HY + WT + 1, RAIL_TOP - 1, L["hopper_front_z"])
    cx0, cz = L["hopper_side_cut"]
    h -= xbox(cx0, HX1 + WT + 1, -HY - WT - 1, HY + WT + 1, RAIL_TOP - 1, cz)
    h -= xbox(HX0 + 8, HX1 - 8, -HY - WT - 1, -HY + 0.5, top - 40, top - 8)           # sight window (count)
    for x, y in HOP_SCREWS:
        h -= F.screw((x, y, RAIL_TOP + 4.0), into=(0, 0, -1), length=5, head_depth=0, head=False)
    return h - tyre_cut()


def hopper_lid():
    top = L["hopper_top"]
    lid = xbox(HX0 - WT, HX1 + WT, -HY - WT, HY + WT, top, top + 3.0)
    lid += xbox(HX0 + 0.3, HX1 - 0.3, -HY + 0.3, HY - 0.3, top - 6.0, top + 0.01)
    lid += B.Pos((HX0 + HX1) / 2, 0, top + 3.0) * B.Cylinder(6.0, 8.0, align=MIN)     # knob
    return lid


def saddle():
    """Solenoid cradle on the receiver floor: base + two cheeks, the strap screws on top."""
    fx, fy, fz = SOLENOID_JF0826B["frame"]
    s = xbox(SOL_X0 - 2.0, SOL_X1, -SAD_Y, SAD_Y, FLOOR_TOP_L, SAD_Z1)
    s -= xbox(SOL_X0 - 0.15, SOL_X1 + 1, -fy / 2 - 0.15, fy / 2 + 0.15, -fz / 2 - 0.15, SAD_Z1 + 1)
    s -= F.cyl(SOLENOID_JF0826B["pull_d"] + 1.0, 30, at=(SOL_X0 + 0.5, 0, 0), into=(-1, 0, 0))   # spring end
    for x in (SOL_X0 + 6, SOL_X1 - 6):
        for y in (-SAD_Y + 1.5, SAD_Y - 1.5):
            s -= F.insert((x, y, SAD_Z1), into=(0, 0, -1), kind={"hole": 4.0, "depth": 5.0})
    for x in (SOL_X0 + 6, SOL_X1 - 6):
        s -= F.screw((x, 0, FLOOR_TOP_L + 4.0), into=(0, 0, -1), length=10, head_depth=0, head=False)
        s -= B.Pos(x, 0, FLOOR_TOP_L + 4.0) * B.Cylinder(M3["cbore"] / 2, -fz / 2 - FLOOR_TOP_L - 4.0, align=MIN)
    return s


LEAD_WIN = (SOL_X1 - 14.0, 10.5)            # strap opening for the solenoid leads: x to the front edge, |y| <


def lead_zone():
    """Where the solenoid leads leave the top open face and the room they need (purchased lead_exit)."""
    e = SOLENOID_JF0826B["lead_exit"]
    return xbox(SOL_X1 - e["x_from_push_plate"][1], SOL_X1 - e["x_from_push_plate"][0], -e["y"], e["y"], SAD_Z1 - 0.01, SAD_Z1 + e["room"])


def strap():
    s = xbox(SOL_X0 + 1, SOL_X1 - 1, -SAD_Y, SAD_Y, SAD_Z1 + 0.3, SAD_Z1 + 3.3)
    s -= xbox(LEAD_WIN[0], SOL_X1, -LEAD_WIN[1], LEAD_WIN[1], SAD_Z1, SAD_Z1 + 4)          # leads come up here
    for x in (SOL_X0 + 6, SOL_X1 - 6):
        for y in (-SAD_Y + 1.5, SAD_Y - 1.5):
            s -= F.screw((x, y, SAD_Z1 + 3.3), into=(0, 0, -1), length=4, head_depth=0, head=False)
    return s


def rounds(n=None, fired=False):
    """The stack: round 1 on the plunger in the rail, the rest resting on the rear wall."""
    n = L["hopper_n"] if n is None else n
    g = {}
    for k in range(n):
        x0 = L["round_rest"][0] if k == 0 else HX0 + 0.05
        g["round%02d" % (k + 1)] = B.Pos(x0, 0, k * ROUND["d_max"]) * D.round_()
    return g


def solenoid(extended=False):
    return B.Pos(SOL_X1 + (SOLENOID_JF0826B["stroke"] if extended else 0.0), 0, 0) * D.solenoid() if extended else \
        B.Pos(SOL_X1, 0, 0) * D.solenoid()


def printed():
    return {"rail": rail(), "hopper": hopper(), "hopper_lid": hopper_lid(), "saddle": saddle(), "strap": strap()}


def bought(n=None):
    return {"solenoid": solenoid(), **rounds(n)}


PRINTED = {"rail": rail, "hopper": hopper, "hopper_lid": hopper_lid, "saddle": saddle, "strap": strap}


def checks():
    B.wall_check("hopper holds 10 rounds of Ø17 under the lid",
                 L["hopper_top"] - 6.0 - (-ROUND["d_max"] / 2 + L["hopper_n"] * ROUND["d_max"]), 0.5)
    B.wall_check("round length fits the hopper (x play)", (HX1 - HX0) - ROUND["len"], 1.0)
    B.wall_check("front wall above round 1 (Ø17)", L["hopper_front_z"] - ROUND["d_max"] / 2, 1.5)
    B.wall_check("front wall below round 2's centre (Ø15.7 stack)", ROUND["d_min"] - L["hopper_front_z"], 4.0)
    B.wall_check("plunger reaches past the rear wall at rest", L["plunger_rest"] - HX0, 0.5)
    B.wall_check("full stroke puts the nose past the grab (Ø15.7)",
                 L["nose_rest"] + SOLENOID_JF0826B["stroke"] - L["grab"][0], 2.0)
    g = {**printed(), **bought()}
    bad = []
    for a in g:
        for b in g:
            if a < b and not (a.startswith("round") and b.startswith("round")):
                v = (g[a] & g[b]).volume
                if v > 0.2 and {a, b} != {"hopper", "hopper_lid"}:
                    bad.append((a, b, round(v, 1)))
    lgp = {**LN.printed(), **LN.bought()}
    for a in g:
        for b in lgp:
            v = (g[a] & lgp[b]).volume
            if v > 0.2 and not (a == "rail" and b == "base_plate"):
                bad.append((a, b, round(v, 1)))
    if bad:
        raise B.VerifyError("feed clash: %s" % bad)
    print("feed: %d rounds seat, push %.1f/%.1f mm to the grab, clean with the launcher" % (L["hopper_n"], *L["push_to_grab"]))


def main():
    checks()
    out = os.path.join(HERE, "out", "turret")
    os.makedirs(out, exist_ok=True)
    for name, fn in PRINTED.items():
        B.export_verified(fn(), os.path.join(out, "%s__%s.stl" % (COMPONENT, name)), "%s/%s" % (COMPONENT, name))
    print("%s: OK" % COMPONENT)


if __name__ == "__main__":
    main()
