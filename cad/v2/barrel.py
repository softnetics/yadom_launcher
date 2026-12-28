"""BARREL (design D11, task 7.7): the tilting cannon. Barrel frame: origin on the trunnion axis where
the muzzle line crosses it, x forward, y left, z up at tilt 0.

Structure: the receiver (floor + two walls) carries the trunnions: the right wall bolts to TILT_DRIVE's
output hub; on the left wall sits the ESC box, coaxial with the trunnion, whose hollow stub turns in the
6806 of CARRIAGE's left cheek and passes the 5 tilt wires (D12c). The ESC turns with the barrel, so the
motor phases never cross a joint. FEED (rail, hopper, solenoid saddle) and, at the front, LAUNCHER (its
base plate laps over the receiver floor). Cosmetic, carrying no precision feature (D11e): the breech shroud over
the launcher, the barrel tube with its muzzle ring, the receiver cover and the cascabel.

Gravity bias (D11d): the nose-down torque about the trunnion must stay >= bias_min at every tilt and
hopper fill, and below 25 % of the tilt motor's holding torque x 0.5 x 15.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cycloidal as C  # noqa: E402
import dummies as D  # noqa: E402
import features as F  # noqa: E402
import feed as FD  # noqa: E402
import launcher as LN  # noqa: E402
import layout as LAY  # noqa: E402
from purchased import (ESC_4IN1, MASS, PLA_DENSITY, PLA_FILL, ROUND, COUNTERWEIGHT, BEARING_6806)  # noqa: E402

B = C.B
MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)
L = LAY.derive()
COMPONENT = "BARREL"
XN = L["x_nip"]
FZ0, FZ1 = L["floor_z"]
RX0, RX1 = L["receiver_x"]
WY, WT = L["wall_y"], L["wall_t"]
WALL_X1 = XN - L["shroud_back"] - 6.0
WALL_Z1 = 30.0
# ESC box on the left wall (y outward), centred on the trunnion axis (D12c)
BOX_IN = ESC_4IN1["board"][0] / 2 + 3.0                       # inner half size
BOX_OUT = BOX_IN + L["esc_box_wall"]
BOX_FLOOR = (WY + 16.5, WY + 16.5 + L["esc_box_wall"])           # floor (outer face of the box)
ESC_Y = (BOX_FLOOR[0] - L["esc_standoff"] - ESC_4IN1["board"][2], BOX_FLOOR[0] - L["esc_standoff"])
BOX_SCREW = BOX_IN + 0.5                                        # corner bosses (x, z = +-BOX_SCREW)
STUB_Y1 = L["cheek_y"][0] + BEARING_6806["w"] + 1.5             # stub end = the cheek lip's outer face
WIRE_SLOT = (-18.0, -8.0)                                       # x and z of the wall slot to the ESC (inside the box)
S_X0, S_X1 = XN - L["shroud_back"], XN + L["shroud_front"]
S_Y = L["shroud_y"]
S_Z0, S_Z1 = L["shroud_z"]
S_T = 2.0
TUBE_X = (S_X1, S_X1 + L["btube_len"])
SHROUD_POSTS = LN.SHROUD_SCREWS                                                  # launcher frame


def xbox(x0, x1, y0, y1, z0, z1):
    return B.Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * B.Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def to_b(pts):
    """Launcher-frame (x, y) -> barrel frame."""
    return [(x + XN, y) for x, y in pts]


def receiver():
    r = xbox(RX0, RX1, -WY, WY, FZ0, FZ1)
    r += xbox(RX0, WALL_X1, WY - WT, WY, FZ0, WALL_Z1) + xbox(RX0, WALL_X1, -WY, -WY + WT, FZ0, WALL_Z1)
    # right trunnion: bolts into TILT_DRIVE's output hub (4 x M3 at r 21), tube hole on the axis
    for a in (45, 135, 225, 315):
        x, z = C.HUB_INSERT_R * math.cos(math.radians(a)), C.HUB_INSERT_R * math.sin(math.radians(a))
        r -= F.screw((x, -WY + WT, z), into=(0, -1, 0), length=WT + 1, head_depth=2.5)
    # left wall: ESC box inserts + the slot for the ESC's motor, DShot and power leads into the receiver
    for dx in (-1, 1):
        for dz in (-1, 1):
            r -= F.insert((dx * BOX_SCREW, WY, dz * BOX_SCREW), into=(0, -1, 0), kind={"hole": 4.0, "depth": 3.5})
    r -= xbox(WIRE_SLOT[0] - 5.0, WIRE_SLOT[0] + 5.0, WY - WT - 1, WY + 1, WIRE_SLOT[1] - 6.0, WIRE_SLOT[1] + 6.0)
    # inserts: launcher lap screws, rail legs, solenoid saddle, cover, cascabel
    for x, y in to_b(LN.LAP_SCREWS):
        r -= F.screw((x, y, FZ0), into=(0, 0, 1), length=FZ1 - FZ0 + 1, head_depth=2.0)
    for x, y in to_b(FD.RAIL_SCREWS) + to_b([(FD.SOL_X0 + 6, 0), (FD.SOL_X1 - 6, 0)]):
        r -= F.insert((x, y, FZ1), into=(0, 0, -1), kind={"hole": 4.0, "depth": 3.5})
    for x in (RX0 + 8, WALL_X1 - 8):
        for s in (-1, 1):
            r -= F.insert((x, s * (WY - WT / 2), WALL_Z1), into=(0, 0, -1))
    for s in (-1, 1):
        for z in (FZ0 + 10, WALL_Z1 - 10):
            r -= F.insert((RX0, s * (WY - WT / 2), z), into=(1, 0, 0))
    return r


def esc_box():
    """Cup open toward the receiver wall, the ESC on 4 standoffs on its floor, the hollow stub on the outside
    (runs in the left cheek's 6806). Inner tilt-wire clamp: zip tie through the two floor slots."""
    y0, (f0, f1) = WY, BOX_FLOOR
    b = xbox(-BOX_OUT, BOX_OUT, y0, f1, -BOX_OUT, BOX_OUT) - xbox(-BOX_IN, BOX_IN, y0 - 1, f0, -BOX_IN, BOX_IN)
    b = B.safe_fillet(b, [e for e in b.edges() if abs(e.tangent_at().Y) > 0.99 and e.length > 10], 3.0)
    for dx in (-1, 1):
        for dz in (-1, 1):
            x, z = dx * BOX_SCREW, dz * BOX_SCREW
            b += F.cyl(7.0, f0 - y0, at=(x, y0, z), into=(0, 1, 0))
            b -= F.screw((x, f1, z), into=(0, -1, 0), length=f1 - y0 + 1, head_depth=2.5)
            hx, hz = dx * ESC_4IN1["holes"] / 2, dz * ESC_4IN1["holes"] / 2
            b += F.cyl(6.0, L["esc_standoff"] + 0.01, at=(hx, f0 + 0.01, hz), into=(0, -1, 0))   # overlap into the floor, not the board
            b -= F.self_tap((hx, ESC_Y[1], hz), into=(0, 1, 0), depth=L["esc_standoff"] + 2.0)
    b += F.cyl(L["stub_od"], STUB_Y1 - f1 + 0.01, at=(0, f1 - 0.01, 0), into=(0, 1, 0))
    b -= F.cyl(L["stub_id"], STUB_Y1 - y0 + 2, at=(0, y0, 0), into=(0, 1, 0))
    for sx in (-1, 1):
        b -= xbox(sx * 13.5 - 1.5, sx * 13.5 + 1.5, f0 - 1, f1 + 1, -3.0, 3.0)
    return b


def receiver_cover():
    x1 = XN + FD.RAIL_X0 - 0.5
    c = xbox(RX0, x1, -WY, WY, WALL_Z1, WALL_Z1 + 3.0)
    for x in (RX0 + 8, WALL_X1 - 8):
        if x < x1 - 4:
            for s in (-1, 1):
                c -= F.screw((x, s * (WY - WT / 2), WALL_Z1 + 3.0), length=4, head_depth=1.5)
    return c


CW_X1 = RX0 - 4.0                       # counterweight pocket front face
CW_Z = -4.0


def counterweight_x():
    return (CW_X1 - 0.5 - COUNTERWEIGHT["len"], CW_X1 - 0.5)


def cascabel():
    """Rear plate + the counterweight housing (steel slug, D11d bias) + the knob."""
    c = xbox(RX0 - 4.0, RX0, -WY, WY, FZ0, WALL_Z1 + 3.0)
    x0, x1 = counterweight_x()
    c += B.Pos(x0 - 3.0, 0, CW_Z) * B.Rot(0, 90, 0) * B.Cylinder(COUNTERWEIGHT["d"] / 2 + 3.0, x1 - x0 + 4.5, align=MIN)
    # pocket open through the plate: the slug goes in from the front before the cascabel is screwed on;
    # a set screw holds it, and at +10..+40 deg gravity keeps it against the pocket bottom
    c -= B.Pos(x0, 0, CW_Z) * B.Rot(0, 90, 0) * B.Cylinder(COUNTERWEIGHT["d"] / 2 + 0.3, RX0 + 1.0 - x0, align=MIN)
    c -= F.self_tap((x0 + 10, 0, CW_Z + COUNTERWEIGHT["d"] / 2 + 3.0), depth=4.0)            # slug set screw
    c += B.Pos(x0 - 3.0, 0, CW_Z) * B.Rot(0, -90, 0) * B.Cylinder(7.0, 8.0, align=MIN)
    knob = B.Pos(x0 - 25.0, 0, CW_Z) * B.Rot(0, 90, 0) * B.Cylinder(10.0, 14.01, align=MIN)
    knob = B.safe_fillet(knob, [e for e in knob.edges() if abs(e.center().X - (x0 - 25.0)) < 0.01], 4.0)
    c += knob
    for s in (-1, 1):
        for z in (FZ0 + 10, WALL_Z1 - 10):
            c -= F.screw((RX0 - 4.0, s * (WY - WT / 2), z), into=(1, 0, 0), length=5, head_depth=1.5)
    return c


def shroud():
    """Breech block over the launcher, printed top-down; 4 pillars screw into the launcher base plate."""
    s = xbox(S_X0, S_X1, -S_Y, S_Y, S_Z0, S_Z1) - xbox(S_X0 + S_T, S_X1 - S_T, -S_Y + S_T, S_Y - S_T, S_Z0 - 1, S_Z1 - S_T)
    s = B.safe_fillet(s, [e for e in s.edges() if abs(e.center().Z - S_Z1) < 0.01 and e.length > 60], 6.0)
    hx0, hx1 = XN + FD.RAIL_X0 - 1.0, XN + FD.HX1 + FD.WT + 1.0
    s -= xbox(S_X0 - 1, hx1, -FD.RAIL_Y_FRONT - 0.8, FD.RAIL_Y_FRONT + 0.8, S_Z0 - 1, S_Z1 + 1)  # hopper + rail
    s -= xbox(S_X0 - 1, S_X0 + S_T + 1, -WY - 1.0, WY + 1.0, S_Z0 - 1, FZ1 + 4.0)               # receiver floor
    s -= F.cyl(L["btube_id"], S_T + 2, at=(S_X1 + 1, 0, 0), into=(-1, 0, 0))
    for x, y in to_b(SHROUD_POSTS):
        s += B.Pos(x, y, LN.LB_Z1) * B.Cylinder(5.0, S_Z1 - S_T - LN.LB_Z1 + 0.01, align=MIN)
        s -= F.insert((x, y, LN.LB_Z1), into=(0, 0, 1))
    for a in (90, 210, 330):
        y, z = 23.0 * math.cos(math.radians(a)), 23.0 * math.sin(math.radians(a))
        s -= F.cyl(3.4, S_T + 2, at=(S_X1 - S_T - 1, y, z), into=(1, 0, 0))
    for k in range(5):                                                                         # cooling vents
        for sgn in (-1, 1):
            s -= xbox(S_X0 + 18 + 12 * k, S_X0 + 24 + 12 * k, sgn * S_Y - 2, sgn * S_Y + 2, S_Z0 + 12, S_Z1 - 16)
    return s


def barrel_tube():
    x0, x1 = TUBE_X
    od0, od1 = L["btube_od"]
    t = B.Pos(x0, 0, 0) * B.Rot(0, 90, 0) * B.Cone(od0 / 2, od1 / 2, x1 - x0, align=MIN)
    t += B.Pos(x0, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(30.0, 4.0, align=MIN)                    # flange
    t += B.Pos(x1 - 8.0, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(L["muzzle_od"] / 2, 8.0, align=MIN)  # muzzle ring
    t -= B.Pos(x0 - 1, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(L["btube_id"] / 2, x1 - x0 + 2, align=MIN)
    for a in (90, 210, 330):
        y, z = 23.0 * math.cos(math.radians(a)), 23.0 * math.sin(math.radians(a))
        t -= F.insert((x0, y, z), into=(1, 0, 0), kind={"hole": 4.0, "depth": 3.5})
    return t


def printed():
    return {"receiver": receiver(), "receiver_cover": receiver_cover(), "cascabel": cascabel(),
            "shroud": shroud(), "barrel_tube": barrel_tube(), "esc_box": esc_box()}


def bought():
    return {"esc": B.Pos(0, ESC_Y[1], 0) * B.Rot(90, 0, 0) * D.esc(),
            "counterweight": B.Pos(counterweight_x()[0], 0, CW_Z) * B.Rot(0, 90, 0) *
            B.Cylinder(COUNTERWEIGHT["d"] / 2, COUNTERWEIGHT["len"], align=MIN)}


def group(n_rounds=None, delta=0.0):
    """Everything that tilts, in the barrel frame: name -> (component, shape)."""
    T = LAY.launcher_to_barrel(L)
    g = {}
    for k, v in printed().items():
        g["BARREL/" + k] = v
    for k, v in bought().items():
        g["BARREL/" + k] = v
    for k, v in {**LN.printed(), **LN.bought()}.items():
        g["LAUNCHER/" + k] = T * v
    for k, v in {**FD.printed(), **FD.bought(n_rounds)}.items():
        g["FEED/" + k] = T * v
    return g


PRINTED = {"receiver": receiver, "receiver_cover": receiver_cover, "cascabel": cascabel, "shroud": shroud,
           "barrel_tube": barrel_tube, "esc_box": esc_box}

BOUGHT_MASS = {"LAUNCHER/motor_": MASS["motor_2207"], "FEED/solenoid": MASS["solenoid"],
               "FEED/round": ROUND["mass_max"], "BARREL/esc": MASS["esc"],
               "BARREL/counterweight": 3.14159 * (COUNTERWEIGHT["d"] / 2) ** 2 * COUNTERWEIGHT["len"] * COUNTERWEIGHT["density"]}
TPU = ("LAUNCHER/tyre_",)


def mass_of(name, shape):
    for pref, m in BOUGHT_MASS.items():
        if name.startswith(pref):
            return m
    rho = 1.2e-6 if name.startswith(TPU) else PLA_DENSITY
    return shape.volume * rho * (1.0 if name.startswith(TPU) else PLA_FILL)


def bias(g=None):
    """Gravity torque about the trunnion (N.m, + = nose down) over tilt 10..40 and fill 0..10.
    Returns (min, max, worst tilt, worst fill, mass full, CoM full (x, z))."""
    g = g or group()
    items = []
    for k, v in g.items():
        m = mass_of(k, v)
        c = v.center()
        fill_k = int(k[len("FEED/round"):]) if k.startswith("FEED/round") else 0
        items.append((m, c.X, c.Z, fill_k))
    lo, hi, worst = 1e9, -1e9, None
    for n in range(0, L["hopper_n"] + 1):
        # with n rounds left the stack is rounds 1..n (round 1 in the rail)
        sel = [(m, x, z) for m, x, z, k in items if k == 0 or k <= n]
        for t in range(int(L["tilt_min"]), int(L["tilt_max"]) + 1, 5):
            th = math.radians(t)
            tq = sum(m * 9.81 * (x * math.cos(th) - z * math.sin(th)) for m, x, z in sel) / 1000.0
            if tq < lo:
                lo, worst = tq, (t, n)
            hi = max(hi, tq)
    full = [(m, x, z) for m, x, z, k in items]
    M = sum(m for m, _, _ in full)
    cx = sum(m * x for m, x, _ in full) / M
    cz = sum(m * z for m, _, z in full) / M
    return lo, hi, worst[0], worst[1], M, (cx, cz)


def checks():
    B.wall_check("shroud rear face clear of the cheek discs", S_X0 - L["cheek_r"], 2.0)
    B.wall_check("launcher seats inside the shroud", XN - LN.SEAT_W / 2 - (S_X0 + S_T), 1.0)
    B.wall_check("ESC box floor clear of the left cheek", L["cheek_y"][0] - BOX_FLOOR[1], 3.0)
    B.wall_check("ESC clear of the receiver wall (y)", ESC_Y[0] - WY, 2.0)
    B.wall_check("ESC inside the box (corner bosses)", math.hypot(BOX_SCREW - ESC_4IN1["board"][0] / 2,
                                                                  BOX_SCREW - ESC_4IN1["board"][1] / 2) - 3.5, 1.0)
    B.wall_check("ESC box on the receiver wall (z)", min(-BOX_OUT - FZ0, WALL_Z1 - BOX_OUT), 1.0)
    B.wall_check("ESC box on the receiver wall (x)", min(-BOX_OUT - RX0, WALL_X1 - BOX_OUT), 1.0)
    B.wall_check("stub wall", (L["stub_od"] - L["stub_id"]) / 2, 3.0)
    zone, g = LAY.launcher_to_barrel(L) * FD.lead_zone(), group()
    hit = [(k, round((zone & v).volume, 1)) for k, v in g.items() if k != "FEED/solenoid" and (zone & v).volume > 0.2]
    if hit:
        raise B.VerifyError("solenoid leads blocked by %s" % hit)
    lo, hi, t, n, M, (cx, cz) = bias()
    limit = 0.25 * L["holding_nm"] * 0.5 * L["ratio"]
    print("barrel: %.3f kg full, CoM x %+.1f z %+.1f mm; gravity torque %.3f..%.3f N.m (worst tilt %d, %d rounds); limit %.3f" %
          (M, cx, cz, lo, hi, t, n, limit))
    B.wall_check("gravity bias nose-down everywhere (N.m)", lo, L["bias_min"])
    B.wall_check("gravity torque below 25 % of the holding torque x 0.5 x 15", limit - hi, 0.0)
    return lo, hi


def main():
    checks()
    out = os.path.join(HERE, "out", "turret")
    os.makedirs(out, exist_ok=True)
    for name, fn in PRINTED.items():
        B.export_verified(fn(), os.path.join(out, "%s__%s.stl" % (COMPONENT, name)), "%s/%s" % (COMPONENT, name))
    print("%s: OK" % COMPONENT)


if __name__ == "__main__":
    main()
