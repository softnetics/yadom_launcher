"""Direct-drive cycloidal reducer, shared by PAN_DRIVE and TILT_DRIVE (design D12a, task 6.9).

Reducer frame: axis z; z = 0 on the ground face (the deck top for pan, the right cheek's inner face for
tilt). The ring housing bolts to the ground face; the output hub turns, its face at z = L["red_top"].
Below the ground: the NEMA17 pancake on the axis, its flange against the plate underside. The housing's
spigot passes through the plate and its bore takes the motor's Ø22 pilot boss, so the motor centres the
reducer. 4 x M3 x 15 from the housing floor through the plate into the motor clamp the three together.

Stack (z, mm): spigot -5.5..0; housing floor 0..8; eccentric hub -3.1..9 on the Ø5 shaft (round bore below the D-flat, D bore
over the flat at the shaft tip; an M3 set screw in an M3x3x4 insert at z 4 pushes the shaft from the side opposite the flat,
so the flat seats on the bore's flat: no play; reached through a radial port in the housing floor); ring pins 4..20 at R38;
disc 9..16 on a 6806 on the cam; output flange 17..24 (8 output pins 9..25, the eccentric's top journal
in the 6804 seat 17..24); 6812 26..36 between the housing and the output hub; retainer 36..38; hub face
39.5. Ratio: ring fixed, output = -ecc / lobes.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B  # noqa: E402
import features as F  # noqa: E402
import layout as LAY  # noqa: E402
from purchased import (BEARING_6812, BEARING_6806, BEARING_6804, DOWEL_4, M3, INSERT_M3x6x5, INSERT_M3x3x4,  # noqa: E402
                       NEMA17_PANCAKE, SET_SCREW_M3, MOTOR_SCREW_M3_LEN)

MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)
L = LAY.derive()

Z = {"floor": (0.0, 8.0), "hub": (L["red_boss_top"] + 0.4, 9.0), "set": 4.0, "pins": (4.0, 20.0), "bore": (8.0, 20.5), "disc": (9.0, 16.0),
     "flange": (17.0, 24.0), "up6804": (17.0, 24.0), "out_pins": (9.0, 25.0), "lip": (20.5, 24.5),
     "shoulder": (24.5, 26.0), "main": (26.0, 36.0), "retainer": (36.0, 38.0), "top": L["red_top"]}
HOUSING_R = 47.0
INS_R = 43.2
FLANGE_R = 35.6
LIP_R = 36.2
SHOULDER_R = 35.0
HUB_R = BEARING_6812["id"] / 2
HUB_STEP_R = BEARING_6812["inner_od"] / 2 - 0.25
RETAINER_IN_R = 35.5
JOURNAL_D = BEARING_6804["id"]
HUB_D = L["ecc_hub_d"]
FLOOR_HOLE_R = HUB_D / 2 + 1.0
SPIGOT = (-L["deck_t"] + 0.5, 0.0)            # spigot z range (0.5 short of the plate's underside)
BOSS_BORE_R = NEMA17_PANCAKE["boss_d"] / 2 + 0.1
MOTOR_SCREW_HEAD_Z = 5.0                      # M3 x 15 heads seat here (floor top 8, disc from 9)
PORT_DEG = 11.25                              # set-screw access port: halfway between two ring pins
D_FLAT_X = NEMA17_PANCAKE["shaft_d"] / 2 - NEMA17_PANCAKE["flat_depth"]
LOBE_D = BEARING_6806["id"]
SHOULDER_D = 23.0
HUB_INSERT_R = 21.0


def zcyl(r, z0, z1, x=0.0, y=0.0):
    return B.Pos(x, y, z0) * B.Cylinder(r, z1 - z0, align=MIN)


def rotz(deg, pts):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(c * x - s * y, s * x + c * y) for x, y in pts]


# ------------------------------------------------------------------ profiles
def cycloid_points(n_pins, R, r, e, steps=1800):
    """Lehmann disc profile for n_pins ring pins on radius R (pin radius r), eccentricity e; disc centre
    at the origin."""
    pts = []
    N = n_pins
    for i in range(steps):
        t = 2 * math.pi * i / steps
        psi = math.atan2(math.sin((1 - N) * t), (R / (e * N)) - math.cos((1 - N) * t))
        x = R * math.cos(t) - r * math.cos(t + psi) - e * math.cos(N * t)
        y = -R * math.sin(t) + r * math.sin(t + psi) + e * math.sin(N * t)
        pts.append((x, y))
    return pts


def prism(pts, z0, z1):
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    pts = pts if area > 0 else list(reversed(pts))      # counter-clockwise: the extrude goes up
    return B.Pos(0, 0, z0) * B.extrude(B.Polygon(*pts, align=None), amount=z1 - z0)


def ring_pin_xy():
    return F.bolt_circle(L["cyc_lobes"] + 1, L["cyc_ring_r"])


def out_pin_xy(rot=0.0):
    return F.bolt_circle(L["cyc_out_n"], L["cyc_out_r"], 22.5 + rot)


def _profile_min_clear(pts, cx):
    return min(min(math.hypot(x + cx - px, y - py) for x, y in pts) for px, py in ring_pin_xy()) - DOWEL_4["d"] / 2


def profile():
    """Disc profile oriented so that, with the disc centre at (+e, 0), every lobe meets its pin at the
    design clearance (the generator's own orientation may put the centre at (-e, 0): then rotate by half
    a pin pitch)."""
    pts = cycloid_points(L["cyc_lobes"] + 1, L["cyc_ring_r"], DOWEL_4["d"] / 2 + L["cyc_profile_clear"], L["cyc_e"])
    a = _profile_min_clear(pts, L["cyc_e"])
    alt = rotz(180.0 / (L["cyc_lobes"] + 1) * 0 + 180.0, pts)      # 180 deg turn swaps +e and -e
    b = _profile_min_clear(alt, L["cyc_e"])
    c0 = L["cyc_profile_clear"]
    return (pts, a) if abs(a - c0) <= abs(b - c0) else (alt, b)


PROFILE, PROFILE_CLEAR = profile()


# ------------------------------------------------------------------ fixed parts
def motor_screw_xy():
    h = NEMA17_PANCAKE["bolt_sq"] / 2
    return [(h, h), (-h, h), (-h, -h), (h, -h)]


def housing():
    f0, f1 = Z["floor"]
    h = zcyl(HOUSING_R, f0, Z["retainer"][0]) + zcyl(L["spigot_od"] / 2, SPIGOT[0], f0 + 0.01)
    h -= zcyl(FLOOR_HOLE_R, SPIGOT[0] - 1, f1 + 0.01)                          # eccentric hub
    h -= zcyl(BOSS_BORE_R, SPIGOT[0] - 1, L["red_boss_top"] - L["red_motor_face"] + SPIGOT[0] + 0.2)
    h -= zcyl(L["cyc_ring_r"] + L["cyc_ring_bore_clear"], *Z["bore"])
    h -= zcyl(LIP_R, *Z["lip"])
    h -= zcyl(SHOULDER_R, Z["shoulder"][0] - 0.01, Z["shoulder"][1] + 0.01)
    h -= zcyl(BEARING_6812["od"] / 2 + 0.05, Z["main"][0], Z["retainer"][0] + 1)
    for x, y in ring_pin_xy():
        h -= zcyl(DOWEL_4["d"] / 2, Z["pins"][0], Z["bore"][1], x, y)
    for x, y in F.bolt_circle(4, INS_R, 56.25):
        h -= F.insert((x, y, f0), into=(0, 0, 1))
    for x, y in F.bolt_circle(4, INS_R, 11.25):
        h -= F.insert((x, y, Z["retainer"][0]), into=(0, 0, -1))
    for x, y in motor_screw_xy():                                              # M3 x 15 into the motor
        h -= F.screw((x, y, MOTOR_SCREW_HEAD_Z), into=(0, 0, -1), length=MOTOR_SCREW_HEAD_Z - SPIGOT[0] + 1,
                     head_depth=0.0) + zcyl(M3["cbore"] / 2, MOTOR_SCREW_HEAD_Z, f1 + 1, x, y)
    a = math.radians(PORT_DEG)                                                 # set-screw port (hex key 1.5)
    h -= F.cyl(4.0, HOUSING_R + 1 - FLOOR_HOLE_R + 1, at=((HOUSING_R + 1) * math.cos(a), (HOUSING_R + 1) * math.sin(a), Z["set"]),
               into=(-math.cos(a), -math.sin(a), 0))
    return h


def retainer():
    z0, z1 = Z["retainer"]
    r = zcyl(HOUSING_R, z0, z1) - zcyl(RETAINER_IN_R, z0 - 1, z1 + 1)
    for x, y in F.bolt_circle(4, INS_R, 11.25):
        r -= F.screw((x, y, z1), into=(0, 0, -1), length=3, head=False)
    return r


def ring_pins():
    return [zcyl(DOWEL_4["d"] / 2, Z["pins"][0], Z["pins"][0] + DOWEL_4["len"], x, y) for x, y in ring_pin_xy()]


def ground_cuts():
    """Holes in the ground plate (deck or cheek), plate between z = -deck_t and 0."""
    t = L["deck_t"]
    c = zcyl(L["spigot_od"] / 2 + 0.2, -t - 1, 1)
    for x, y in F.bolt_circle(4, INS_R, 56.25):
        c += F.screw((x, y, -t), into=(0, 0, 1), length=t + 1, head_depth=3.0)
    for x, y in motor_screw_xy():
        c += zcyl(M3["clear"] / 2, -t - 1, 1, x, y)
    return c


# ------------------------------------------------------------------ turning parts
def disc():
    z0, z1 = Z["disc"]
    d = prism(PROFILE, z0, z1)
    d -= zcyl(BEARING_6806["od"] / 2, z0 - 1, z1 + 1)
    hole_r = DOWEL_4["d"] / 2 + L["cyc_e"] + 0.1
    for x, y in out_pin_xy():
        d -= zcyl(hole_r, z0 - 1, z1 + 1, x, y)
    return d


def d_bore(z0, z1):
    """Ø5 shaft bore, 0.05 clearance: round below the D-flat, D (flat on +x, eccentric at angle 0) from the
    flat's start on the longest shaft reading, so the round part never meets the bore's flat."""
    r = NEMA17_PANCAKE["shaft_d"] / 2 + 0.05
    zf = L["red_flat_z0"]
    return zcyl(r, z0, zf) + (zcyl(r, zf - 0.01, z1) & (B.Pos(D_FLAT_X + 0.05 - 10.0, 0, zf - 0.01) *
                                                         B.Box(20.0, 20.0, z1 - zf + 0.01, align=MIN)))


def ecc_shaft():
    """Eccentric at angle 0 (lobe offset +x): hub on the motor shaft, cam for the 6806, top journal in the
    output hub's 6804. The set screw enters from -x and pushes the shaft toward +x, seating its D-flat on
    the bore's flat higher up."""
    h0, h1 = Z["hub"]
    s = zcyl(HUB_D / 2, h0, h1)
    s += zcyl(LOBE_D / 2, *Z["disc"], L["cyc_e"], 0)
    s += zcyl(SHOULDER_D / 2, Z["disc"][1], Z["up6804"][0])
    s += zcyl(JOURNAL_D / 2, *Z["up6804"])
    s -= d_bore(h0 - 1, L["red_shaft_top"] + 0.5)
    s -= F.insert((-HUB_D / 2, 0, Z["set"]), into=(1, 0, 0), kind=INSERT_M3x3x4)
    s -= F.cyl(M3["clear"], HUB_D / 2, at=(-HUB_D / 2, 0, Z["set"]), into=(1, 0, 0))
    s -= zcyl(6.0, L["red_shaft_top"] + 1.5, Z["up6804"][1] + 1)               # lighten the journal above the shaft
    return s


def output_hub():
    o = zcyl(FLANGE_R, *Z["flange"]) + zcyl(HUB_STEP_R, Z["flange"][1] - 0.01, Z["main"][0])
    o += zcyl(HUB_R, Z["main"][0] - 0.01, Z["top"])
    o -= F.bearing_seat(BEARING_6804, (0, 0, Z["up6804"][0]), into=(0, 0, 1), fit=F.PRESS)
    o -= zcyl(13.0, Z["up6804"][1] - 0.01, Z["top"] + 1)
    for x, y in out_pin_xy():
        o -= F.pin_bore((x, y, Z["flange"][0]), into=(0, 0, 1), depth=Z["out_pins"][1] - Z["flange"][0])
    for x, y in F.bolt_circle(4, HUB_INSERT_R, 45.0):
        o -= F.insert((x, y, Z["top"]), into=(0, 0, -1))
    return o


def out_pins():
    return [zcyl(DOWEL_4["d"] / 2, Z["out_pins"][0], Z["out_pins"][0] + DOWEL_4["len"], x, y) for x, y in out_pin_xy()]


def disc_pose(ecc_deg):
    """Disc placement for an eccentric angle relative to the fixed ring: centre on the eccentric, turned
    by the output angle (-ecc / lobes)."""
    a = math.radians(ecc_deg)
    return B.Pos(L["cyc_e"] * math.cos(a), L["cyc_e"] * math.sin(a), 0) * B.Rot(0, 0, output_angle(ecc_deg))


def output_angle(ecc_deg):
    return -ecc_deg / L["cyc_lobes"]


# ------------------------------------------------------------------ checks
def checks():
    e, R, r = L["cyc_e"], L["cyc_ring_r"], DOWEL_4["d"] / 2
    rad = [math.hypot(x, y) for x, y in PROFILE]
    B.wall_check("cycloid: no undercut, R / (e (N + 1))", R / (e * (L["cyc_lobes"] + 1)) - 1.0, 0.3)
    B.wall_check("cycloid: pin clearance at the design pose (mm)", PROFILE_CLEAR, 0.045)
    B.wall_check("disc ring between the 6806 seat and the output holes",
                 L["cyc_out_r"] - (r + e + 0.1) - BEARING_6806["od"] / 2, 2.0)
    B.wall_check("disc ring outside the output holes", min(rad) - L["cyc_out_r"] - (r + e + 0.1), 2.5)
    B.wall_check("disc lobes clear of the housing bore", R + L["cyc_ring_bore_clear"] - max(rad) - e, 0.3)
    B.wall_check("flange inside the lip", LIP_R - FLANGE_R, 0.5)
    B.wall_check("lip covers the ring pin tops (radial overlap)", R + r - LIP_R, 2.0)
    B.wall_check("output pins in the hub (wall outside)", HUB_R - L["cyc_out_r"] - r, 1.5)
    B.wall_check("hub step inside the 6812 inner ring", BEARING_6812["inner_od"] / 2 - HUB_STEP_R, 0.2)
    B.wall_check("housing shoulder holds the 6812 outer ring", BEARING_6812["outer_id"] / 2 - SHOULDER_R, 1.0)
    B.wall_check("housing shoulder clear of the hub step", SHOULDER_R - HUB_STEP_R, 2.0)
    B.wall_check("retainer clear of the inner ring", RETAINER_IN_R - BEARING_6812["inner_od"] / 2, 2.0)
    B.wall_check("housing wall at the inserts", HOUSING_R - INS_R - INSERT_M3x6x5["hole"] / 2, 1.5)
    B.wall_check("housing wall: insert to the 6812 seat",
                 INS_R - INSERT_M3x6x5["hole"] / 2 - BEARING_6812["od"] / 2, 1.2)
    shaft_r = NEMA17_PANCAKE["shaft_d"] / 2 + 0.05
    B.wall_check("hub wall behind the set-screw insert", HUB_D / 2 - INSERT_M3x3x4["depth"] - shaft_r, 1.0)
    B.wall_check("set screw reaches the shaft (insert end to the round side)",
                 SET_SCREW_M3["len"] - (HUB_D / 2 - INSERT_M3x3x4["depth"] - shaft_r), 1.0)
    B.wall_check("set screw on the round shaft, below the D-flat", L["red_flat_z0"] - 1.5 - Z["set"], 1.0)
    B.wall_check("D-flat engaged in the D bore, shortest reading (mm)", L["red_shaft_top_min"] - L["red_flat_z0"], 3.0)
    into = L["red_motor_face"] - (MOTOR_SCREW_HEAD_Z - MOTOR_SCREW_M3_LEN)
    B.wall_check("motor screw thread in the block (mm)", into, 3.0)
    B.wall_check("motor screw short of the block thread bottom", NEMA17_PANCAKE["screw_depth"] - into, 0.3)
    B.wall_check("cam covers the hub (6806 seat round the hub)", LOBE_D / 2 - e - HUB_D / 2, 3.0)
    B.wall_check("spigot wall round the motor boss", L["spigot_od"] / 2 - BOSS_BORE_R, 3.0)
    B.wall_check("boss engagement in the spigot bore", L["red_boss_top"] - SPIGOT[0], 1.0)
    B.wall_check("motor screws clear of the floor hole", math.hypot(*motor_screw_xy()[0]) - M3["cbore"] / 2 - FLOOR_HOLE_R, 1.0)
    B.wall_check("motor screw heads under the disc", Z["disc"][0] - Z["floor"][1], 0.5)
    B.wall_check("shaft engaged in the eccentric", L["red_shaft_top_min"] - Z["hub"][0], 15.0)
    B.wall_check("output pins clear the housing floor", Z["out_pins"][0] - Z["floor"][1], 0.5)
    return min(rad), max(rad)


def self_test():
    rmin, rmax = checks()
    parts = {"housing": housing(), "retainer": retainer(), "disc": disc(), "ecc_shaft": ecc_shaft(),
             "output_hub": output_hub()}
    for k, v in parts.items():
        if B.solid_count(v) != 1 or v.volume <= 0:
            raise B.VerifyError("cycloidal %s: not one solid (%d)" % (k, B.solid_count(v)))
    print("cycloidal: ratio %d, disc r %.2f..%.2f, pin clearance %.3f mm, %d parts OK" %
          (L["ratio"], rmin, rmax, PROFILE_CLEAR, len(parts)))
    return parts


if __name__ == "__main__":
    self_test()
