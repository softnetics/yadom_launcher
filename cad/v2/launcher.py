"""LAUNCHER (design D12e, task 7.9): two fixed wheel seats, no springs, no slide. Launcher frame:
origin at the nip, x along the round (forward), y left, z up, round axis = x axis.

- Each motor stands on a slim printed seat (`seat_R`, `seat_L` = its mirror) screwed to the base plate, its
  face wedged to the skew. The centres sit at y = +-c/2, c = 58.52: tyre D (spoked TPU on hub D r 16, rig
  v38/v39) squeezes Ø15.7 by 1.09 mm each side (20 N), so the tyre alone sets the squeeze. Not adjustable in
  rev D3 (user 2026-12-22; memory rig-pending-changes keeps the later centre-lock requirement).
- Skew: the left wheel's axis turns by +skew about y, the right by -skew, so both contacts spin the
  round the same way (D2 sim).

Wheel frame: origin at the tyre centre, z along the motor axis (motor toward -z). Hub frame
(wheel.py / tyre_coupon hub D) sits at z = -wheel_mid_z in it. Motor base face at z = -(body_h + mid_above_bell_top).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cycloidal as C  # noqa: E402
import features as F  # noqa: E402
import layout as LAY  # noqa: E402
import tyre_coupon as TC  # noqa: E402
import wheel as W  # noqa: E402
from purchased import MOTOR, M3  # noqa: E402

B = C.B
MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)
L = LAY.derive()
WD = W.derive(TC.hub_d_params())
COMPONENT = "LAUNCHER"

BASE_FACE = -(MOTOR["body_h"] + WD["mid_above_bell_top"])     # motor base face, wheel frame
SEAT_T = 5.0
SEAT_W = 40.0
SEAT_Y = (13.5, 54.0)                                         # |y| span of a seat on the base plate
LB_Z0, LB_Z1 = L["lb_plate_z"]
LB_X = (-44.0, 46.0)
LB_Y = (-58.0, 58.0)
LAP_SCREWS = [(-40.0, -25.0), (-40.0, 25.0), (-28.0, -25.0), (-28.0, 25.0)]   # into the receiver floor (from below)
SHROUD_SCREWS = [(-38.0, -50.0), (34.0, -50.0), (-38.0, 50.0), (34.0, 50.0)]  # shroud pillars (from below)
SEAT_SCREWS = [(-15.0, 50.0), (15.0, 50.0), (-15.0, 16.0), (15.0, 16.0)]      # left seat; the right one mirrors y


def wheel_frame(side, skew=L["skew"], delta=0.0):
    """side +1: left, -1: right. delta is kept for callers of the D2 API and must be 0."""
    return B.Pos(0, side * L["wheel_y"], 0) * B.Rot(0, side * skew, 0)


def keep_out(side, skew, delta, grow=2.0):
    """Space the wheel, its cap and the motor need, in the launcher frame."""
    wf = wheel_frame(side, skew, delta)
    r_t = L["tyre_r"] + grow
    k = B.Pos(0, 0, -W.P["tyre_w"] / 2 - grow) * B.Cylinder(r_t, W.P["tyre_w"] + 2 * grow, align=MIN)
    k += B.Pos(0, 0, BASE_FACE) * B.Cylinder(MOTOR["base_d"] / 2 + grow, -BASE_FACE + 1.0, align=MIN)
    k += B.Pos(0, 0, 0) * B.Cylinder(WD["lip_r"] + grow, 30.0, align=MIN)          # hub, cap, nut, shaft
    return wf * k


def seat_cuts():
    """Motor holes in the seat, wheel frame: both drawing patterns (r 8 circle and 16 x 16 square)."""
    c = B.Pos(0, 0, BASE_FACE - 30) * B.Cylinder(MOTOR["base_clear_d"] / 2 + 0.5, 31.0, align=MIN)
    for x, y in F.bolt_circle(4, MOTOR["mount_r_circle"], 0.0) + F.bolt_circle(4, MOTOR["mount_r_square"], 45.0):
        c += F.screw((x, y, BASE_FACE - SEAT_T), into=(0, 0, 1), length=SEAT_T + 1, head_depth=0.0, head=False)
        c += B.Pos(x, y, BASE_FACE - 40) * B.Cylinder(M3["head_d"] / 2 + 0.4, 40 - SEAT_T, align=MIN)  # driver access
    return c


def pedestal(side, skew, delta, z0, y_range):
    """Block from z0 up to the tilted motor seat (wheel frame plane z = BASE_FACE), seat holes cut."""
    wf = wheel_frame(side, skew, delta)
    y0, y1 = y_range
    blk = B.Pos(0, (y0 + y1) / 2, z0) * B.Box(SEAT_W, y1 - y0, 60.0, align=MIN)
    below = wf * (B.Pos(0, 0, BASE_FACE - 200) * B.Box(400, 400, 200, align=MIN))
    return (blk & below) - wf * seat_cuts()


def seat_screws(side):
    return [(x, side * y) for x, y in SEAT_SCREWS]


def base_plate():
    x0, x1 = LB_X
    y0, y1 = LB_Y
    p = B.Pos((x0 + x1) / 2, (y0 + y1) / 2, LB_Z0) * B.Box(x1 - x0, y1 - y0, LB_Z1 - LB_Z0, align=MIN)
    p = B.safe_fillet(p, B.vertical_edges(p), 6.0)
    for x, y in seat_screws(1) + seat_screws(-1) + SHROUD_SCREWS:
        p -= F.screw((x, y, LB_Z0), into=(0, 0, 1), length=LB_Z1 - LB_Z0 + 1, head_depth=2.0)
    for x, y in LAP_SCREWS:
        p -= F.insert((x, y, LB_Z0), into=(0, 0, 1), kind={"hole": 4.0, "depth": 3.5})
    return p


def seat(side, skew=L["skew"]):
    """Slim fixed seat: a block wedged to the skew, motor screwed on top, screwed to the plate from below."""
    y0, y1 = SEAT_Y
    m = pedestal(side, skew, 0.0, LB_Z1, (y0, y1) if side > 0 else (-y1, -y0))
    for x, y in seat_screws(side):
        m -= F.insert((x, y, LB_Z1), into=(0, 0, 1))
    return m - keep_out(side, skew, 0.0, grow=1.0)


def printed(skew=L["skew"], delta=0.0):
    g = {"base_plate": base_plate(), "seat_R": seat(-1, skew), "seat_L": seat(1, skew)}
    hub = TC.hub_d() + TC.cap_d().moved(B.Location((0, 0, WD["hub_h"])))
    for side, nm, hand in ((-1, "R", "R"), (1, "L", "L")):
        wf = wheel_frame(side, skew) * B.Pos(0, 0, -WD["wheel_mid_z"])
        g["hub_%s" % nm] = wf * hub
        g["tyre_%s" % nm] = wf * B.Pos(0, 0, WD["tyre_z0"]) * TC.tyre_d(hand)
    return g


def motor_dummy():
    m = B.Pos(0, 0, BASE_FACE) * B.Cylinder(MOTOR["base_d"] / 2, MOTOR["body_h"] - MOTOR["bell_len"], align=MIN)
    m += B.Pos(0, 0, BASE_FACE + MOTOR["body_h"] - MOTOR["bell_len"]) * B.Cylinder(MOTOR["bell_d"] / 2, MOTOR["bell_len"], align=MIN)
    m += B.Pos(0, 0, BASE_FACE + MOTOR["body_h"]) * B.Cylinder(2.5, MOTOR["shaft_len"], align=MIN)
    return m


def bought(skew=L["skew"], delta=0.0):
    return {"motor_R": wheel_frame(-1, skew) * motor_dummy(), "motor_L": wheel_frame(1, skew) * motor_dummy()}


PRINTED = {"base_plate": base_plate, "seat_R": lambda: seat(-1), "seat_L": lambda: seat(1)}


def checks(skew=L["skew"]):
    LAY.checks(L)
    B.wall_check("seats inside the base plate (y)", LB_Y[1] - SEAT_Y[1], 2.0)
    B.wall_check("seat clear of the round's path (inner face to the Ø17 rail)", SEAT_Y[0] - 17.0 / 2 - 0.4, 4.0)
    g = {**printed(skew), **bought(skew)}
    ok_pairs = {frozenset(p) for p in (("hub_L", "tyre_L"), ("hub_R", "tyre_R"), ("hub_L", "motor_L"), ("hub_R", "motor_R"),
                                       ("seat_R", "motor_R"), ("seat_L", "motor_L"))}
    bad = []
    names = sorted(g)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if frozenset((a, b)) in ok_pairs:
                continue
            v = (g[a] & g[b]).volume
            if v > 0.5:
                bad.append((a, b, round(v, 1)))
    if bad:
        raise B.VerifyError("launcher clash: %s" % bad)
    print("launcher: skew %.0f, fixed seats at c %.2f (gap %.2f), clean" % (skew, L["c_stop"], L["gap_stop"]))


def main():
    checks()
    out = os.path.join(HERE, "out", "turret")
    os.makedirs(out, exist_ok=True)
    for name, fn in PRINTED.items():
        B.export_verified(fn(), os.path.join(out, "%s__%s.stl" % (COMPONENT, name)), "%s/%s" % (COMPONENT, name))
    print("%s: OK" % COMPONENT)


if __name__ == "__main__":
    main()
