"""Spike 3.1 test rig v38: spoked TPU tyre D at a fixed, adjustable gap. No springs, no linear bushings.

Changes from v35 (cad/v2/spike_helix.py, kept as it is):
- User, 2026-12-22: the tyre alone takes the round (tools/tyre_nl.py: tyre D gives 20 N on Ø15.7 at 1.09 mm squeeze,
  41 N on the Ø17 band), so the slide springs, the M3 hard stops and the LM6UU bushings go.
- Both wheels move, by the same amount: carriage A (+y) and carriage B (-y) each slide on their own pair of Ø6 rods
  (x = +-60, z = 0) through 30 mm long printed bores (printed Ø5.8, drilled to 6.0: snug, moved by hand only).
  The rods stop at |y| = 14, leaving the round's path clear.
- One bidirectional lead screw T8x2 (RH half to carriage A, LH half to B) sets the gap, in front of the wheels under
  the shot line (x = 57, z = -24). Its middle runs in a centre block bolted to the deck, held axially by two shaft
  collars. The centre block is split under the bore: one M3 bolt from the front closes the slit and locks the screw.
  One turn = 2 x 2 mm = 4 mm of gap. A knob on the -y end turns it.
- Setting: slide a Ø13.5 drill shank between the tyres, close until it drags, lock. Gap 13.5 = 15.7 - 2 x 1.09.
- The squeeze pushes both carriages outward, so the play in the screw, nuts and bores is always taken up the same way.
  The screw sits 57 mm ahead of the nip, so the squeeze also tries to turn each carriage about z (40 N x 57 mm
  = 2.3 N.m at the band); the 30 mm bores on the two rods take it.
The skew seat (carrier + saddle, 0/15/20/25 deg) is v35's; carriage B carries saddle B turned 180 deg about z, as v35.
Frame: launcher frame (origin at the nip, x along the round, y left, z up), as spike_helix.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B
from purchased import M3, INSERT_M3x6x5, ROD_6, ROUND, LEADSCREW_T8_LR, NUT_T8, COLLAR_8, GAP_GAUGE_D
import spike_helix as S
import wheel as W

MIN = S.MIN
_box, _cyl_y = S._box, S._cyl_y
SQUEEZE_SET = 1.09            # tyre D, 20 N on Ø15.7 (docs/spikes/tyre_nl_sweep_rank.json, fine mesh)

P = dict(S.P)
P.update({
    "c_stop": W.P["tyre_od"] + ROUND["d_min"] - 2 * SQUEEZE_SET,   # nominal wheel centre distance (58.52)
    "gap_range": (12.5, 16.0),          # gap the screw must reach (tyre to tyre)
    "deck_x": (-85.0, 80.0), "deck_y": (-80.0, 80.0),
    "tower_rel_y": (-6.0, 24.0),        # rod bores, relative to the wheel centre: 30 long
    "bore_print": 5.8,                  # printed, then drilled 6.0
    "screw_x": 57.0, "screw_z": -24.0,
    "nut_rel_y": (-6.0, 7.0),           # nut block (y, relative to the wheel centre); the flange sits on its outer face
    "front_web_rel_y": (-6.0, 7.0),     # front web only under the nut block: room for the flange behind it
    "nut_block_x": (46.0, 66.0),
    "front_strip_x": (70.0, 76.0),      # front rod frame strip beside the towers (the nut block sits under them)
    "cblock_x": (51.0, 63.0), "cblock_half_y": 5.0, "cblock_bore": 8.3,
    "slit_w": 1.0, "slit_z0": -38.0, "lock_z": -32.0,
    "knob_y": (-50.0, -42.0), "knob_d": 20.0,
})


def derive(p=P):
    d = S.derive(p)
    d["c_nom"] = p["c_stop"]
    d["gap_nom"] = p["c_stop"] - W.P["tyre_od"]
    d["shift_range"] = tuple((W.P["tyre_od"] + g - p["c_stop"]) / 2 for g in p["gap_range"])
    d["nut_face"] = d["a_y"] + p["nut_rel_y"][1]                 # flange seat (A, +y side)
    return d


def shift_for_gap(gap, p=P):
    return (W.P["tyre_od"] + gap - p["c_stop"]) / 2


def side_place(side, shift, p=P):
    return B.Pos(0, shift if side == "A" else -shift, 0)


def mirror_y(shape):
    return shape.mirror(B.Plane.XZ)


# ---------------------------------------------------------------- carriages

def _carriage_sym(short_x=1, p=P, g=S.G):
    """Carriage A without its nut block, at the nominal gap: saddle + plate + webs + bore towers. The web on the
    short_x side (+1: +x) stops at the nut block, leaving room for the nut flange; B is built with short_x = -1 and
    turned 180 deg, so its short web also ends up at the front."""
    d = derive(p)
    f = d["carr_bot"]
    ay = d["a_y"]
    c = S.seat_place("A", p) * S.saddle(f, p, g)
    py0, py1 = ay - 18.0, ay + 30.5                              # = v35's plate (11.5..60) about its wheel centre
    pl = _box(-p["tower_x"][0] + 1, p["tower_x"][0] - 1, py0, py1, f, f + p["plate_t"])
    pl -= _box(12.0, 47.0, ay + 14.5, ay + 25.5, f - 1, f + p["plate_t"] + 1)   # where the ear swings down
    c += pl
    ty0, ty1 = ay + p["tower_rel_y"][0], ay + p["tower_rel_y"][1]
    for s in (1, -1):
        tx0, tx1 = sorted((s * p["tower_x"][0], s * p["tower_x"][1]))
        wx0, wx1 = sorted((s * p["web_x"][0], s * p["web_x"][1]))
        c += _box(tx0, tx1, ty0, ty1, p["tower_z"][0], p["tower_z"][1])
        wy = (ay + p["front_web_rel_y"][0], ay + p["front_web_rel_y"][1]) if s == short_x else (ty0, ty1)
        c += _box(wx0, wx1, wy[0], wy[1], f, p["tower_z"][0] + 0.01)
    return c


def _bores(p=P):
    d = derive(p)
    ay = d["a_y"]
    ty0, ty1 = ay + p["tower_rel_y"][0], ay + p["tower_rel_y"][1]
    out = None
    for s in (1, -1):
        b = B.Pos(s * p["rod_x"], (ty0 + ty1) / 2, 0) * B.Rot(90, 0, 0) * B.Cylinder(p["bore_print"] / 2, ty1 - ty0 + 2)
        out = b if out is None else out + b
    return out


def _nut_block(p=P):
    """Under the front tower of carriage A: the RH nut's body through it, its flange on the outer (+y) face, 4 M3
    inserts. The squeeze pushes the carriage +y, so the block's outer face bears on the flange."""
    d = derive(p)
    ay = d["a_y"]
    y0, y1 = ay + p["nut_rel_y"][0], ay + p["nut_rel_y"][1]
    x, z = p["screw_x"], p["screw_z"]
    r = NUT_T8["flange_d"] / 2 + 2.0
    return _box(*p["nut_block_x"], y0, y1, z - r, p["tower_z"][0] + 0.01)


def _nut_holes(p=P):
    d = derive(p)
    ay = d["a_y"]
    y0, y1 = ay + p["nut_rel_y"][0], ay + p["nut_rel_y"][1]
    x, z = p["screw_x"], p["screw_z"]
    blk = B.Pos(x, (y0 + y1) / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(NUT_T8["body_d"] / 2 + 0.25, y1 - y0 + 2)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        hx, hz = x + NUT_T8["pcd"] / 2 * math.cos(a), z + NUT_T8["pcd"] / 2 * math.sin(a)
        blk += B.Pos(hx, y1 - INSERT_M3x6x5["depth"] / 2, hz) * B.Rot(90, 0, 0) * \
            B.Cylinder(INSERT_M3x6x5["hole"] / 2, INSERT_M3x6x5["depth"] + 0.02)
    return blk


def carriage(side, p=P):
    """Carriage at the nominal gap (world). A as built; B = A's symmetric part turned 180 deg about z (so saddle B
    matches v35) plus A's nut block mirrored in y (the screw is one straight line at x = screw_x)."""
    nut = _nut_block(p)
    holes = _nut_holes(p)
    if side == "A":
        return _carriage_sym(1, p) + nut - _bores(p) - holes
    return B.Rot(0, 0, 180) * (_carriage_sym(-1, p) - _bores(p)) + mirror_y(nut) - mirror_y(holes)


def nut(side, p=P):
    d = derive(p)
    y = d["nut_face"]
    x, z = p["screw_x"], p["screw_z"]
    n = B.Pos(x, y + NUT_T8["flange_t"] / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(NUT_T8["flange_d"] / 2, NUT_T8["flange_t"])
    body = NUT_T8["len"] - NUT_T8["flange_t"]
    n += B.Pos(x, y - body / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(NUT_T8["body_d"] / 2, body)
    n -= B.Pos(x, y, z) * B.Rot(90, 0, 0) * B.Cylinder(LEADSCREW_T8_LR["d"] / 2, 60)
    return n if side == "A" else mirror_y(n)


# ---------------------------------------------------------------- screw, centre block, collars, knob

def screw(p=P):
    L = LEADSCREW_T8_LR["len"]
    y0 = p["knob_y"][0]
    return B.Pos(p["screw_x"], y0 + L / 2, p["screw_z"]) * B.Rot(90, 0, 0) * B.Cylinder(LEADSCREW_T8_LR["d"] / 2, L)


def centre_block(p=P):
    """Bolted to the deck on the centre line under the shot. Split below the bore (slit in the x = screw_x plane);
    one M3 bolt along x, head at the front, closes the slit and clamps the screw."""
    d = derive(p)
    x, z = p["screw_x"], p["screw_z"]
    hy = p["cblock_half_y"]
    top = z + p["cblock_bore"] / 2 + 3.0
    blk = _box(*p["cblock_x"], -hy, hy, d["deck_top"], top)
    blk -= B.Pos(x, 0, z) * B.Rot(90, 0, 0) * B.Cylinder(p["cblock_bore"] / 2, 2 * hy + 2)
    blk -= _box(x - p["slit_w"] / 2, x + p["slit_w"] / 2, -hy - 1, hy + 1, p["slit_z0"], z)
    blk -= B.Pos((p["cblock_x"][0] + p["cblock_x"][1]) / 2, 0, p["lock_z"]) * B.Rot(0, 90, 0) * \
        B.Cylinder(M3["clear"] / 2, p["cblock_x"][1] - p["cblock_x"][0] + 2)
    blk -= B.Pos(p["cblock_x"][0] - 0.01, 0, p["lock_z"]) * B.Rot(0, 90, 0) * \
        B.Cylinder(M3["nut_af"] / 2 / math.cos(math.radians(30)) + 0.15, 2.6, align=MIN)           # nut, rear face
    for xx in (x - 3.5, x + 3.5):
        blk -= B.Pos(xx, 0, d["deck_top"]) * B.Cylinder(INSERT_M3x6x5["hole"] / 2, INSERT_M3x6x5["depth"], align=MIN)
    return blk


def collars(p=P):
    x, z = p["screw_x"], p["screw_z"]
    hy = p["cblock_half_y"]
    out = None
    for s in (1, -1):
        c = B.Pos(x, s * (hy + COLLAR_8["w"] / 2), z) * B.Rot(90, 0, 0) * \
            (B.Cylinder(COLLAR_8["od"] / 2, COLLAR_8["w"]) - B.Cylinder(COLLAR_8["id"] / 2, COLLAR_8["w"] + 1))
        out = c if out is None else out + c
    return out


def knob(p=P):
    """Printed knob on the -y end of the screw: knurled Ø20, M3 grub screw onto the screw (insert)."""
    y0, y1 = p["knob_y"]
    x, z = p["screw_x"], p["screw_z"]
    k = B.Cylinder(p["knob_d"] / 2, y1 - y0)
    for i in range(12):
        a = 360.0 * i / 12
        k -= B.Rot(0, 0, a) * B.Pos(p["knob_d"] / 2 + 0.6, 0, 0) * B.Cylinder(1.4, y1 - y0 + 2)
    k -= B.Cylinder(LEADSCREW_T8_LR["d"] / 2 + 0.1, y1 - y0 + 2)
    k -= B.Pos(p["knob_d"] / 4 + 1.5, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(INSERT_M3x6x5["hole"] / 2, p["knob_d"] / 2)
    return B.Pos(x, (y0 + y1) / 2, z) * B.Rot(90, 0, 0) * k


# ---------------------------------------------------------------- rod frames, rods, deck

def rod_frame(front, p=P):
    """+y side frame (A); the -y side uses mirror_y. Inner + outer clamp (x = tower_x) and a strip joining them:
    beside the towers at the front (the nut block sits under them), under them at the rear (as v35)."""
    d = derive(p)
    sgn = 1 if front else -1
    y0, y1 = d["rod_y"]
    ct = d["clamp_t"]
    x0, x1 = sorted((sgn * p["tower_x"][0], sgn * p["tower_x"][1]))
    fx0, fx1 = p["front_strip_x"] if front else sorted((sgn * p["frame_x"][0], sgn * p["frame_x"][1]))
    sx1 = p["tower_z"][1] if front else p["strip_ztop"]
    fr = _box(x0, x1, y0, y0 + ct, d["deck_top"], p["tower_z"][1])
    fr += _box(x0, x1, y1 - ct, y1, d["deck_top"], p["tower_z"][1])
    fr += _box(fx0, fx1, y0, y1, d["deck_top"], sx1)
    fr -= B.Pos(sgn * p["rod_x"], (y0 + y1) / 2, 0) * B.Rot(90, 0, 0) * B.Cylinder(ROD_6["d"] / 2, y1 - y0 + 2)
    if front:                                                   # the screw passes the inner clamp
        fr -= B.Pos(p["screw_x"], y0 + ct / 2, p["screw_z"]) * B.Rot(90, 0, 0) * B.Cylinder(LEADSCREW_T8_LR["d"] / 2 + 1.0, ct + 2)
    for yy in (y0 + ct / 2, y1 - ct / 2, (y0 + y1) / 2):
        fr -= B.Pos((fx0 + fx1) / 2, yy, d["deck_top"]) * B.Cylinder(INSERT_M3x6x5["hole"] / 2, INSERT_M3x6x5["depth"], align=MIN)
    return fr


def frame_screw_xy(p=P):
    d = derive(p)
    y0, y1 = d["rod_y"]
    ct = d["clamp_t"]
    pts = []
    for front in (True, False):
        fx = sum(p["front_strip_x"]) / 2 if front else -sum(p["frame_x"]) / 2
        for yy in (y0 + ct / 2, y1 - ct / 2, (y0 + y1) / 2):
            pts += [(fx, yy), (fx, -yy)]
    return pts


def rods(p=P):
    r = S.rods(p)
    return r + mirror_y(r)


def deck(p=P):
    d = derive(p)
    dk = _box(*p["deck_x"], *p["deck_y"], d["deck_bot"], d["deck_top"])
    dk += _box(*p["tongue_x"], *p["feed_y"], d["deck_bot"], d["deck_bot"] + p["deck_t"] / 2)

    def cb(x, y):
        nonlocal dk
        dk -= B.Pos(x, y, d["deck_bot"] - 1) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 2, align=MIN)
        dk -= B.Pos(x, y, d["deck_bot"] - 1) * B.Cylinder(M3["cbore"] / 2, 1 + 3, align=MIN)
    for x, y in frame_screw_xy(p):
        cb(x, y)
    for xx in (p["screw_x"] - 3.5, p["screw_x"] + 3.5):
        cb(xx, 0.0)
    for xx in S.rail_screw_x(p):
        cb(xx, 0.0)
    for yy in (-14.0, 14.0):                                        # lap joint with the feed deck: M3 + nut
        dk -= B.Pos(-95.0, yy, d["deck_bot"] - 1) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 2, align=MIN)
        dk -= B.Pos(-95.0, yy, d["deck_bot"] - 0.01) * B.Cylinder(M3["nut_af"] / 2 / math.cos(math.radians(30)) + 0.2, 2.6, align=MIN)
    for xx in (p["deck_x"][0] + 10, p["deck_x"][1] - 10):           # stand inserts underneath
        for yy in (p["deck_y"][0] + 7.5, p["deck_y"][1] - 7.5):
            dk -= B.Pos(xx, yy, d["deck_bot"]) * B.Cylinder(2.0, 3.5, align=MIN)
    return dk


# ---------------------------------------------------------------- assembly + checks

_WHEELS = {}


def wheel_shapes(real):
    """real: hub + spoked tyre D (A flipped, see rig_viewer.wheel_parts); else v35's solid wheel, the same outside
    envelope, for the interference sweep (much faster to intersect)."""
    if real not in _WHEELS:
        if real:
            import rig_viewer as RV
            hub, ta, tb = RV.wheel_parts()
            _WHEELS[real] = (hub + ta, hub + tb)
        else:
            w = S.wheel_set()
            _WHEELS[real] = (w, w)
    return _WHEELS[real]


def assembly(theta, gap, p=P, real_wheels=False):
    sh = shift_for_gap(gap, p)
    parts = {"deck": deck(p), "feed_deck": S.feed_deck(p), "rail": S.rail(p), "sol_cradle": S.sol_cradle(p),
             "sol_strap": S.sol_strap(p), "solenoid": S.solenoid_dummy(p), "round": S.round_part(p=p),
             "rods": rods(p), "screw": screw(p), "cblock": centre_block(p), "collars": collars(p), "knob": knob(p)}
    for front in (True, False):
        fr = rod_frame(front, p)
        parts["frame%s_A" % ("F" if front else "R")] = fr
        parts["frame%s_B" % ("F" if front else "R")] = mirror_y(fr)
    wa, wb = wheel_shapes(real_wheels)
    for sd in ("A", "B"):
        mv = side_place(sd, sh, p)
        parts["carriage" + sd] = mv * carriage(sd, p)
        parts["nut" + sd] = mv * nut(sd, p)
        m = mv * S.motor_frame(sd, theta, 0.0, p)
        parts["carrier" + sd] = mv * S.carrier_world(sd, theta, 0.0, p)
        parts["motor" + sd] = m * S.motor_dummy()
        parts["wheel" + sd] = m * (wa if sd == "A" else wb)
        parts["pin" + sd] = mv * S.pin_world(sd, theta, 0.0, p)
        parts["bolts" + sd] = mv * S.bolts_world(sd, theta, 0.0, p)
    return parts


ALLOWED = [{"carrier" + s, "motor" + s} for s in "AB"] + [{"motor" + s, "wheel" + s} for s in "AB"] + \
    [{"screw", "nut" + s} for s in "AB"] + [{"screw", "collars"}, {"screw", "knob"}] +     [{"rods", "carriage" + s} for s in "AB"]    # bores printed Ø5.8 and drilled 6.0: the 0.1 mm overlap is the drill's


def checks(p=P):
    d = derive(p)
    lo, hi = d["shift_range"]
    ay = d["a_y"]
    B.wall_check("rod bore tower clear of the inner clamp at the smallest gap",
                 ay + lo + p["tower_rel_y"][0] - (d["rod_y"][0] + d["clamp_t"]), 0.5)
    B.wall_check("rod bore tower clear of the outer clamp at the largest gap",
                 (d["rod_y"][1] - d["clamp_t"]) - (ay + hi + p["tower_rel_y"][1]), 0.5)
    body = NUT_T8["len"] - NUT_T8["flange_t"]
    B.wall_check("nut body clear of the inner clamp at the smallest gap",
                 d["nut_face"] + lo - body - (d["rod_y"][0] + d["clamp_t"]), 0.5)
    B.wall_check("collar clear of the inner clamp", d["rod_y"][0] - (p["cblock_half_y"] + COLLAR_8["w"]), 0.5)
    B.wall_check("nut flange clear of the knob at the largest gap",
                 -p["knob_y"][1] - (d["nut_face"] + hi + NUT_T8["flange_t"]), 0.5)
    B.wall_check("centre block + collars under the round",
                 -ROUND["d_max"] / 2 - max(p["screw_z"] + p["cblock_bore"] / 2 + 3.0, p["screw_z"] + COLLAR_8["od"] / 2), 4.0)
    B.wall_check("nut flange under the tower", p["tower_z"][0] - (p["screw_z"] + NUT_T8["flange_d"] / 2), 0.5)
    B.wall_check("nut flange clear of the saddle cheek (x)", p["screw_x"] - NUT_T8["flange_d"] / 2 - S.G["cheek_x"][1], 0.5)
    B.wall_check("nut flange clear of the front strip (x)", p["front_strip_x"][0] - (p["screw_x"] + NUT_T8["flange_d"] / 2), 0.5)
    B.wall_check("screw reaches both nuts through the largest gap",
                 p["knob_y"][0] + LEADSCREW_T8_LR["len"] - (d["nut_face"] + hi + NUT_T8["flange_t"]), 0.0)
    B.wall_check("centre block slit hinge", p["slit_z0"] - d["deck_top"], 5.0)
    B.wall_check("lock bolt below the bore", (p["screw_z"] - p["cblock_bore"] / 2) - (p["lock_z"] + M3["clear"] / 2), 1.5)
    B.wall_check("launcher deck fits the A1 mini bed",
                 180.0 - max(p["deck_x"][1] - p["deck_x"][0], p["deck_y"][1] - p["deck_y"][0]), 0.0)
    B.wall_check("gauge = the set gap (mm)", 0.2 - abs(GAP_GAUGE_D - d["gap_nom"]), 0.0)


def main():
    out = os.path.join(HERE, "out", "rig_v38")
    os.makedirs(out, exist_ok=True)
    checks()
    S.checks(S.P)                                      # skew seat checks (unchanged)
    d = derive()
    print("v38: gap %.2f nominal (c %.2f), screw range gap %.1f..%.1f = shift %+.2f..%+.2f per side"
          % (d["gap_nom"], d["c_nom"], *P["gap_range"], *d["shift_range"]), flush=True)
    exports = {"rig38_deck": deck(), "rig38_carriage_A": carriage("A"), "rig38_carriage_B": carriage("B"),
               "rig38_frame_front_A": rod_frame(True), "rig38_frame_front_B": mirror_y(rod_frame(True)),
               "rig38_frame_rear_A": rod_frame(False), "rig38_frame_rear_B": mirror_y(rod_frame(False)),
               "rig38_centre_block": centre_block(), "rig38_knob": knob(), "rig38_carrier": S.carrier(P),
               "rig38_feed_deck": S.feed_deck(P), "rig38_rail": S.rail(P), "rig38_sol_cradle": S.sol_cradle(P),
               "rig38_sol_strap": S.sol_strap(P),
               "rig38_stand_15": S.rail_stand(15, P), "rig38_stand_30": S.rail_stand(30, P)}
    for name, shp in exports.items():
        B.export_verified(shp, os.path.join(out, name + ".stl"), name, step=True)
    for th in S.THETAS:
        for gap in (P["gap_range"][0], d["gap_nom"], P["gap_range"][1]):
            bad = S.interference(assembly(th, gap), ALLOWED)
            print("assembly theta=%d gap=%.2f: %s" % (th, gap, "CLEAN" if not bad else "OVERLAP %s" % bad), flush=True)
    asm = None
    for v in assembly(20, d["gap_nom"], real_wheels=True).values():
        asm = v if asm is None else asm + v
    B.export_step(asm, os.path.join(out, "rig38_assembly_20deg.step"))


if __name__ == "__main__":
    main()
