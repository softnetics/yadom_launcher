"""Spike 3.1 test rig (print set v35): the design D11c launcher with an adjustable skew seat.

Launcher frame, as in cad/v2/layout.py rev D2: origin at the nip, x along the round (firing direction),
y left, z up, round axis on the x axis.

Squeeze (design D11c): wheel B (-y) is fixed. Wheel A (+y) rides a slide carriage on two Ø6 rods with
LM6UU bushings; the rods lie along y at the round-axis height (z = 0), so the round's reaction passes
between the bushings and loads them without a moment. A compression spring sits coaxially on each rod
between the carriage and the outer clamp; an M3 hard stop at each inner clamp sets c = 59 (gap 14).
Rod, bushing, spring and stop datums come from layout.py; the rig's rods sit at x = +-RIG_ROD_X instead of
layout's +-31, because the skew saddle spans x -32..45.

Feed (design D11b): the round lies in a breech rail on the round axis with its nose at layout's
nose_rest; the JF-0826B behind it (plunger tip at the round's tail) pushes it into the grab.

Skew (user, 2026-12-21: keep it adjustable on the rig): each motor screws onto a carrier whose underside is
an R38 arc about the wheel centre, in a saddle with the matching arc. A Ø4 dowel through the saddle's outer
cheek into the carrier's ear sets 0/15/20/25 deg; two M3 x 50 bolts in arc slots clamp the carrier between
the outer and inner cheeks. Motor B's carrier and saddle are A's turned 180 deg about z.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B
from purchased import (MOTOR, ROUND, M3, INSERT_M3x6x5, DOWEL_4, ROD_6, LM6UU, SPRING_6,
                       SOLENOID_JF0826B)
import layout as LAY
import wheel as W

MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)
L = LAY.derive()
# Rig v35 is the rev-D2 slide launcher (design D11c). Layout rev D3 dropped those datums (D12e), so the rig
# keeps its own frozen copy of the D2 numbers (same formulas as layout rev D2, tyre r 22.5, k 1.0 N/mm).
_D2 = {"c_stop": 59.0, "rod_y": (14.0, 74.0), "clamp_t": 7.0, "lm_shoulder": 2.0, "spring_f0": 20.0, "slide_over": 2.0}
_D2["lm_y"] = (_D2["rod_y"][0] + _D2["clamp_t"] + 3.0, _D2["rod_y"][0] + _D2["clamp_t"] + 3.0 + LM6UU["len"])
_D2["spring_len_stop"] = _D2["rod_y"][1] - _D2["clamp_t"] - _D2["lm_y"][1] - _D2["lm_shoulder"]
_D2["delta"] = tuple(dd - (_D2["c_stop"] - W.P["tyre_od"]) for dd in (ROUND["d_min"], ROUND["d_max"]))
_D2["force"] = tuple(_D2["spring_f0"] + 2 * SPRING_6["k"] * x for x in _D2["delta"])
L.update(_D2)

P = {
    "c_stop": L["c_stop"],
    "rod_x": 60.0,                 # rig rods at x = +-60 (layout's 31 would cut the R38 saddle)
    "tower_x": (50.0, 70.0),       # LM6UU housing tower on the carriage, |x| range
    "web_x": (46.0, 54.0),         # web from the carriage plate up to the tower
    "frame_x": (56.0, 68.0),       # fixed rod-frame strip under the tower, |x| range
    "tower_z": (-12.0, 10.0),
    "strip_ztop": -14.0,
    "deck_t": 6.0,
    "deck_x": (-85.0, 75.0), "deck_y": (-66.0, 80.0),          # launcher deck (160 x 146)
    "tongue_x": (-105.0, -85.0),                                 # lap tongue under the feed deck
    "feed_x": (-148.0, -85.0), "feed_y": (-24.0, 24.0),         # feed deck (63 x 48)
    "plate_t": 4.0,                # carriage plate under saddle A
    "plate_y": (11.5, 60.0),     # carriage plate (|x| < tower_x[0] - 1), clear of the rail block
    "stop_z": -6.0,                # stop screw height (below the rod, on the tower face)
    "rail_wall": 1.5, "rail_floor_t": 2.0,
    "rail_full_x": -34.0,          # full U channel behind this x; floor only in front (tyres + cheeks)
    "rail_floor_w": 6.0,           # half width of the front floor strip (inside the inner cheeks)
    "sol_clear": 0.3, "sol_strap_t": 4.0,
}

# Skew seat, built in a unit frame: origin at the wheel centre, tilt axis = y, ear and outer cheek on +y
# (away from the nip), "front" = +x. phi = angle from straight down toward +x; a carrier point at phi
# sits at phi - theta after the tilt.
G = {
    "rc": 38.0, "rs_clear": 0.2,
    "half_w": 15.0,
    "boss_d": 27.0, "boss_h": 4.0,   # seat boss narrower than the Ø28.5 motor base: the leads drop off its edge
    "seat_t": 5.0,                   # plastic under the motor screw heads: M3 x 8 gives 3 mm into the motor
    "ear_y": (15.0, 25.0),
    "ear_r": (24.0, 46.0), "ear_phi": (58.0, 80.0), "ear_ztop": -9.0,
    "web_r": (24.0, 31.0), "web_phi": (30.0, 58.0),
    "bolts": ((16.0, -28.8), (-16.0, -28.8)),   # through-bolts (x, z) in the carrier body
    "pad_r": 4.5,                                # spacers around the bolts between body and outer cheek
    "cheek_y": (25.2, 30.2), "cheek_x": (-32.0, 45.0), "cheek_ztop": -8.0,
    "notch_x": (-4.0, 10.0), "notch_z": -22.0,   # lead notch in the outer cheek
    "inner_y": (-21.2, -15.2), "inner_x": (-30.0, 30.0),
    "inner_ztop_rear": -10.0, "inner_ztop_front": -17.0, "inner_step_x": -3.0,   # under the tyre's swing
    "nut_channel": 2.4,       # M3 nut flush in a channel on the inner cheek's inner face
    "head_channel": 2.0,      # M3 head sunk in a channel on the outer cheek's outer face
    "band_x": 24.0, "band_ztop": -18.0, "conn_x": (-24.0, -2.0),
    "pin_d": 4.1, "pin_depth": 9.5,
    "pin_phi": 68.0, "rows": {36.0: (0, 20), 42.0: (15, 25)},
    "foot_inserts": ((18.0, 0.0), (-18.0, 0.0), (-13.0, 20.0), (30.0, 27.7)),
}

# ---------------------------------------------------------------- helpers

def _polar(r, phi):
    a = math.radians(phi)
    return (r * math.sin(a), -r * math.cos(a))


def _sector_y(r0, r1, phi0, phi1, y0, y1):
    """Annular sector in the xz plane (phi from straight down toward +x), extruded y0..y1."""
    n = max(2, int(abs(phi1 - phi0) / 2) + 1)
    outer = [_polar(r1, phi0 + (phi1 - phi0) * k / (n - 1)) for k in range(n)]
    inner = [_polar(r0, phi1 - (phi1 - phi0) * k / (n - 1)) for k in range(n)]
    with B.BuildPart() as bp:
        with B.BuildSketch(B.Plane.XZ):
            B.Polygon(*(outer + inner), align=None)
        B.extrude(amount=(y1 - y0) / 2, both=True)
    return B.Pos(0, (y0 + y1) / 2, 0) * bp.part


def _arc_slot_y(r, w, phi0, phi1, y0, y1):
    s = _sector_y(r - w / 2, r + w / 2, phi0, phi1, y0, y1)
    for ph in (phi0, phi1):
        x, z = _polar(r, ph)
        s += B.Pos(x, (y0 + y1) / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(w / 2, y1 - y0)
    return s


def _cyl_y(r, y0, y1):
    return B.Pos(0, (y0 + y1) / 2, 0) * B.Rot(90, 0, 0) * B.Cylinder(r, y1 - y0)


def _box(x0, x1, y0, y1, z0, z1):
    return B.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * B.Box(x1 - x0, y1 - y0, z1 - z0)


def _bolt_polar(g=G):
    return [(math.hypot(x, z), math.degrees(math.atan2(x, -z))) for x, z in g["bolts"]]


# ---------------------------------------------------------------- skew seat

def carrier(p=P, g=G):
    d = derive(p)
    seat = -d["mid_above_base_face"]
    hw = g["half_w"]
    c = B.Pos(0, 0, seat - g["boss_h"]) * B.Cylinder(g["boss_d"] / 2, g["boss_h"], align=MIN)
    # inner half of the boss squared to the inner face: a flat print face; the leads leave on +y
    c += _box(-g["boss_d"] / 2, g["boss_d"] / 2, -hw, 0, seat - g["boss_h"], seat)
    c += _cyl_y(g["rc"], -hw, hw) & _box(-g["rc"], g["rc"], -hw, hw, -g["rc"] - 1, seat - g["boss_h"])
    y0, y1 = g["ear_y"]
    c += _sector_y(*g["ear_r"], *g["ear_phi"], y0, y1) & _box(-60, 60, y0, y1, -60, g["ear_ztop"])
    c += _sector_y(*g["web_r"], *g["web_phi"], y0, y1)
    for x, z in g["bolts"]:
        c += B.Pos(x, (y0 + y1) / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(g["pad_r"], y1 - y0)
    # motor screws: 4x M3 slots covering the Ø16 circle and the 16x16 square, counterbored from below
    r0, r1 = MOTOR["mount_r_circle"], MOTOR["mount_r_square"]
    ztop = seat - g["seat_t"]
    for k in range(4):
        slot = B.Pos((r0 + r1) / 2, 0, -60) * B.Box(r1 - r0, M3["clear"], 120)
        slot += B.Pos(r0, 0, -60) * B.Cylinder(M3["clear"] / 2, 120)
        slot += B.Pos(r1, 0, -60) * B.Cylinder(M3["clear"] / 2, 120)
        cb = B.Pos((r0 + r1) / 2, 0, (ztop - 60) / 2) * B.Box(r1 - r0, M3["cbore"], ztop + 60)
        cb += B.Pos(r0, 0, -60) * B.Cylinder(M3["cbore"] / 2, ztop + 60, align=MIN)
        cb += B.Pos(r1, 0, -60) * B.Cylinder(M3["cbore"] / 2, ztop + 60, align=MIN)
        c -= B.Rot(0, 0, 45 + 90 * k) * (slot + cb)
    c -= B.Pos(0, 0, -60) * B.Cylinder(MOTOR["base_clear_d"] / 2, 60 + seat + 1, align=MIN)
    for x, z in g["bolts"]:                       # through-bolt holes, full width
        c -= B.Pos(x, (y1 - hw) / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(M3["clear"] / 2, y1 + hw + 2)
    for r in g["rows"]:                           # index pin holes, blind from the outer face
        x, z = _polar(r, g["pin_phi"])
        c -= B.Pos(x, y1 - g["pin_depth"] / 2 + 0.5, z) * B.Rot(90, 0, 0) * B.Cylinder(g["pin_d"] / 2, g["pin_depth"] + 1)
    return c


def saddle(f, p=P, g=G):
    """Seat under a carrier; f = its floor height in the seat frame (wheel centre = 0)."""
    rs = g["rc"] + g["rs_clear"]
    hw = g["half_w"]
    iy0, iy1 = g["inner_y"]
    s = _box(-g["band_x"], g["band_x"], iy1, g["ear_y"][0] - 0.3, f, g["band_ztop"])
    s += _box(*g["conn_x"], g["ear_y"][0] - 0.3, g["cheek_y"][0] + 0.01, f, g["band_ztop"])
    s -= _cyl_y(rs, iy1 - 0.01, g["cheek_y"][0] + 0.02)
    cy0, cy1 = g["cheek_y"]
    s += _box(*g["cheek_x"], cy0, cy1, f, g["cheek_ztop"])
    s -= _box(*g["notch_x"], cy0 - 1, cy1 + 1, g["notch_z"], 10)
    xs = g["inner_step_x"]
    s += _box(g["inner_x"][0], xs, iy0, iy1 + 0.01, f, g["inner_ztop_rear"])
    s += _box(xs, g["inner_x"][1], iy0, iy1 + 0.01, f, g["inner_ztop_front"])
    th_max = max(THETAS)
    for r, ph in _bolt_polar(g):                  # bolt slots in both cheeks, nut channel on the inner face
        s -= _arc_slot_y(r, M3["clear"], ph - th_max, ph, iy0 - 1, cy1 + 1) & \
            (_box(-80, 80, iy0 - 1, iy1 + 0.02, -80, 10) + _box(-80, 80, cy0 - 0.02, cy1 + 1, -80, 10))
        s -= _arc_slot_y(r, M3["nut_af"] + 0.1, ph - th_max, ph, iy0 - 1, iy0 + g["nut_channel"])
        s -= _arc_slot_y(r, M3["head_d"] + 0.3, ph - th_max, ph, cy1 - g["head_channel"], cy1 + 1)
    for r, angles in g["rows"].items():           # one index hole per setting
        for th in angles:
            x, z = _polar(r, g["pin_phi"] - th)
            s -= B.Pos(x, (cy0 + cy1) / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(g["pin_d"] / 2, cy1 - cy0 + 2)
    for x, y in g["foot_inserts"]:
        s -= B.Pos(x, y, f) * B.Cylinder(INSERT_M3x6x5["hole"] / 2, INSERT_M3x6x5["depth"], align=MIN)
    return s


THETAS = (0, 15, 20, 25)


def derive(p=P, g=G):
    d = dict(p)
    w = W.derive()
    d["mid_above_base_face"] = MOTOR["body_h"] + w["mid_above_bell_top"]
    d["hub_z_in_motor"] = MOTOR["body_h"] - W.P["bore_depth"]
    d["a_y"] = p["c_stop"] / 2
    d["b_y"] = -p["c_stop"] / 2
    d["band_min"] = 5.8                                            # saddle band under the arc at the centre
    d["deck_top"] = -(g["rc"] + g["rs_clear"]) - d["band_min"]      # B's saddle floor = deck top
    d["deck_bot"] = d["deck_top"] - p["deck_t"]
    d["carr_bot"] = d["deck_top"] + 1.0                             # slide carriage floats 1 mm over the deck
    d["rod_y"] = L["rod_y"]
    d["clamp_t"] = L["clamp_t"]
    d["lm_y"] = L["lm_y"]
    d["spring_len_stop"] = L["spring_len_stop"]
    d["k_tot"] = 2 * SPRING_6["k"]
    d["delta"] = L["delta"]
    d["force"] = L["force"]
    d["rail_r"] = ROUND["d_max"] / 2 + L["rail_clear"]
    d["round_x"] = (L["nose_rest"] - ROUND["len"], L["nose_rest"])
    d["sol_x"] = L["sol_x"]
    return d


# ---------------------------------------------------------------- placement (launcher frame)

def seat_place(side, p=P):
    d = derive(p)
    if side == "A":
        return B.Pos(0, d["a_y"], 0)
    return B.Pos(0, d["b_y"], 0) * B.Rot(0, 0, 180)


def slide(delta):
    """Carriage A opened by delta past the hard stop (+y)."""
    return B.Pos(0, delta, 0)


def carrier_world(side, theta, delta=0.0, p=P):
    s = slide(delta) if side == "A" else B.Pos(0, 0, 0)
    return s * seat_place(side, p) * B.Rot(0, theta, 0) * carrier(p)


def motor_frame(side, theta, delta=0.0, p=P):
    d = derive(p)
    s = slide(delta) if side == "A" else B.Pos(0, 0, 0)
    return s * seat_place(side, p) * B.Rot(0, theta, 0) * B.Pos(0, 0, -d["mid_above_base_face"])


def pin_world(side, theta, delta=0.0, p=P, g=G):
    r = [rr for rr, angles in g["rows"].items() if theta in angles][0]
    x, z = _polar(r, g["pin_phi"] - theta)
    y0 = g["ear_y"][1] - g["pin_depth"]
    pin = B.Pos(x, y0 + DOWEL_4["len_out"] / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(DOWEL_4["d"] / 2, DOWEL_4["len_out"])
    s = slide(delta) if side == "A" else B.Pos(0, 0, 0)
    return s * seat_place(side, p) * pin


def bolts_world(side, theta, delta=0.0, p=P, g=G):
    out = None
    y_head = g["cheek_y"][1] - g["head_channel"]
    for x, z in g["bolts"]:
        b = B.Pos(x, y_head - 25.0, z) * B.Rot(90, 0, 0) * B.Cylinder(1.5, 50.0)
        out = b if out is None else out + b
    s = slide(delta) if side == "A" else B.Pos(0, 0, 0)
    return s * seat_place(side, p) * B.Rot(0, theta, 0) * out


# ---------------------------------------------------------------- slide carriage, rods, frames

def carriage(p=P, g=G):
    """Slide carriage A at the stop (world): saddle A + plate + webs + two LM6UU towers. One part."""
    d = derive(p)
    f = d["carr_bot"]
    c = seat_place("A", p) * saddle(f, p, g)
    pl = _box(-p["tower_x"][0] + 1, p["tower_x"][0] - 1, p["plate_y"][0], p["plate_y"][1], f, f + p["plate_t"])
    # pocket where the ear swings down (seat-frame x 12..47, y 14.5..25.5)
    pl -= _box(12.0, 47.0, d["a_y"] + 14.5, d["a_y"] + 25.5, f - 1, f + p["plate_t"] + 1)
    c += pl
    ly0, ly1 = d["lm_y"]
    for s in (1, -1):
        tx0, tx1 = sorted((s * p["tower_x"][0], s * p["tower_x"][1]))
        wx0, wx1 = sorted((s * p["web_x"][0], s * p["web_x"][1]))
        c += _box(tx0, tx1, ly0, ly1, p["tower_z"][0], p["tower_z"][1])
        c += _box(wx0, wx1, ly0, ly1, f, p["tower_z"][0] + 0.01)
        c -= B.Pos(s * p["rod_x"], (ly0 + ly1) / 2, 0) * B.Rot(90, 0, 0) * B.Cylinder(LM6UU["od"] / 2, ly1 - ly0 + 2)
    return c


def rod_frame(s, p=P):
    """Fixed frame on one side (s = +1 front, -1 rear): inner clamp + outer clamp + strip, rod holes Ø6,
    M3 stop screw through the inner clamp (along +y, onto the tower face)."""
    d = derive(p)
    y0, y1 = d["rod_y"]
    ct = d["clamp_t"]
    x0, x1 = sorted((s * p["tower_x"][0], s * p["tower_x"][1]))
    fx0, fx1 = sorted((s * p["frame_x"][0], s * p["frame_x"][1]))
    fr = _box(x0, x1, y0, y0 + ct, d["deck_top"], p["tower_z"][1])
    fr += _box(x0, x1, y1 - ct, y1, d["deck_top"], p["tower_z"][1])
    fr += _box(fx0, fx1, y0, y1, d["deck_top"], p["strip_ztop"])
    fr -= B.Pos(s * p["rod_x"], (y0 + y1) / 2, 0) * B.Rot(90, 0, 0) * B.Cylinder(ROD_6["d"] / 2, y1 - y0 + 2)
    fr -= B.Pos(s * p["rod_x"], y0 + ct / 2, p["stop_z"]) * B.Rot(90, 0, 0) * B.Cylinder(2.5 / 2, ct + 2)  # M3 tap Ø2.5
    for yy in (y0 + ct / 2, y1 - ct / 2, (y0 + y1) / 2):          # screws from below the deck
        fr -= B.Pos((fx0 + fx1) / 2, yy, d["deck_top"]) * B.Cylinder(INSERT_M3x6x5["hole"] / 2, INSERT_M3x6x5["depth"], align=MIN)
    return fr


def rods(p=P):
    d = derive(p)
    y0, y1 = d["rod_y"]
    r = None
    for s in (1, -1):
        c = B.Pos(s * p["rod_x"], (y0 + y1) / 2, 0) * B.Rot(90, 0, 0) * B.Cylinder(ROD_6["d"] / 2, y1 - y0)
        r = c if r is None else r + c
    return r


def lm6uu(delta=0.0, p=P):
    d = derive(p)
    ly0, ly1 = d["lm_y"]
    r = None
    for s in (1, -1):
        c = B.Pos(s * p["rod_x"], (ly0 + ly1) / 2 + delta, 0) * B.Rot(90, 0, 0) * \
            (B.Cylinder(LM6UU["od"] / 2, LM6UU["len"]) - B.Cylinder(LM6UU["id"] / 2 + 0.01, LM6UU["len"] + 1))
        r = c if r is None else r + c
    return r


def spring_part(length, s=SPRING_6, coils=8):
    """Closed-end coil along +y from y = 0 to y = length (mean Ø from SPRING_6)."""
    wire = (s["od"] - s["id"]) / 2
    rm = (s["od"] + s["id"]) / 4
    act = length - 2 * wire
    path = B.Helix(act / coils, act, rm)
    with B.BuildPart() as bp:
        with B.BuildLine():
            B.add(path)
        with B.BuildSketch(B.Plane(origin=path @ 0, z_dir=path % 0)):
            B.Circle(wire / 2)
        B.sweep()
    sp = B.Pos(0, 0, wire) * bp.part
    ring = B.Cylinder(s["od"] / 2, wire, align=MIN) - B.Cylinder(s["id"] / 2, wire + 1, align=MIN)
    sp += ring + B.Pos(0, 0, length - wire) * ring
    return B.Rot(-90, 0, 0) * sp


def springs(delta=0.0, p=P):
    d = derive(p)
    y_c = d["lm_y"][1] + delta
    length = d["rod_y"][1] - d["clamp_t"] - y_c
    r = None
    for s in (1, -1):
        c = B.Pos(s * p["rod_x"], y_c, 0) * spring_part(length)
        r = c if r is None else r + c
    return r


def stop_screws(p=P):
    d = derive(p)
    y0 = d["rod_y"][0]
    r = None
    for s in (1, -1):
        c = B.Pos(s * p["rod_x"], (y0 + d["lm_y"][0]) / 2, p["stop_z"]) * B.Rot(90, 0, 0) * B.Cylinder(1.5, d["lm_y"][0] - y0)
        r = c if r is None else r + c
    return r


# ---------------------------------------------------------------- decks, rail, solenoid mount

def deck(p=P):
    d = derive(p)
    dk = _box(*p["deck_x"], *p["deck_y"], d["deck_bot"], d["deck_top"])
    dk += _box(*p["tongue_x"], *p["feed_y"], d["deck_bot"], d["deck_bot"] + p["deck_t"] / 2)
    for s in (1, -1):                                               # rod frame screws
        fx = s * sum(p["frame_x"]) / 2
        for yy in (d["rod_y"][0] + d["clamp_t"] / 2, d["rod_y"][1] - d["clamp_t"] / 2, sum(d["rod_y"]) / 2):
            dk -= B.Pos(fx, yy, d["deck_bot"] - 1) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 2, align=MIN)
            dk -= B.Pos(fx, yy, d["deck_bot"] - 1) * B.Cylinder(M3["cbore"] / 2, 1 + 3, align=MIN)
    for x, y in G["foot_inserts"]:                                  # saddle B screws (B turned 180 deg)
        dk -= B.Pos(-x, d["b_y"] - y, d["deck_bot"] - 1) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 2, align=MIN)
        dk -= B.Pos(-x, d["b_y"] - y, d["deck_bot"] - 1) * B.Cylinder(M3["cbore"] / 2, 1 + 3, align=MIN)
    for xx in rail_screw_x(p):
        dk -= B.Pos(xx, 0, d["deck_bot"] - 1) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 2, align=MIN)
        dk -= B.Pos(xx, 0, d["deck_bot"] - 1) * B.Cylinder(M3["cbore"] / 2, 1 + 3, align=MIN)
    for yy in (-14.0, 14.0):                                        # lap joint with the feed deck: M3 + nut
        dk -= B.Pos(-95.0, yy, d["deck_bot"] - 1) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 2, align=MIN)
        dk -= B.Pos(-95.0, yy, d["deck_bot"] - 0.01) * B.Cylinder(M3["nut_af"] / 2 / math.cos(math.radians(30)) + 0.2, 2.6, align=MIN)
    for xx in (p["deck_x"][0] + 10, p["deck_x"][1] - 10):           # stand inserts underneath
        for yy in (p["deck_y"][0] + 7.5, p["deck_y"][1] - 7.5):
            dk -= B.Pos(xx, yy, d["deck_bot"]) * B.Cylinder(2.0, 3.5, align=MIN)
    return dk


def feed_deck(p=P):
    d = derive(p)
    fd = _box(*p["feed_x"], *p["feed_y"], d["deck_bot"], d["deck_top"])
    fd -= _box(p["tongue_x"][0], p["tongue_x"][1] + 1, p["feed_y"][0] - 1, p["feed_y"][1] + 1,
               d["deck_bot"] - 1, d["deck_bot"] + p["deck_t"] / 2 + 0.2)
    for yy in (-14.0, 14.0):
        fd -= B.Pos(-95.0, yy, d["deck_bot"]) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 1, align=MIN)
    for xx in sol_screw_x(p):
        for yy in (-10.0, 10.0):
            fd -= B.Pos(xx, yy, d["deck_top"] - INSERT_M3x6x5["depth"]) * B.Cylinder(INSERT_M3x6x5["hole"] / 2, INSERT_M3x6x5["depth"] + 0.01, align=MIN)
    return fd


def rail_screw_x(p=P):
    return (-70.0, -45.0)


def rail(p=P):
    """Breech rail: round axis on z = 0, sized for Ø17 + clearance; full U behind rail_full_x, a narrow
    floor strip in front (between the inner cheeks and under the tyres) up to layout's rail_floor_x1."""
    d = derive(p)
    rr = d["rail_r"]
    w = p["rail_wall"]
    fz1 = -rr
    fz0 = fz1 - p["rail_floor_t"]
    x0, xf, x1 = d["round_x"][0] - 1.0, p["rail_full_x"], L["rail_floor_x1"]
    r = _box(x0, xf, -rr - w, rr + w, d["deck_top"], 2.0)              # rear: block with a U on top
    r -= _box(x0 - 1, xf + 1, -rr, rr, fz1, 10.0)
    r += _box(xf - 0.01, x1, -p["rail_floor_w"], p["rail_floor_w"], d["deck_top"], fz1)   # front floor strip
    for xx in rail_screw_x(p):
        r -= B.Pos(xx, 0, d["deck_top"]) * B.Cylinder(INSERT_M3x6x5["hole"] / 2, INSERT_M3x6x5["depth"], align=MIN)
    return r


def sol_screw_x(p=P):
    x0, x1 = derive(p)["sol_x"]
    return (x0 - 2.0, x1 + 4.0)


def sol_cradle(p=P):
    """JF-0826B cradle on the feed deck: pocket for the frame (open top and rear), plunger hole in the
    front wall, plunger on the round axis. Frame 26 (x) x 25 (y) x 22 (z) (listing, measure)."""
    d = derive(p)
    fx, fy, fz = SOLENOID_JF0826B["frame"]
    cl = p["sol_clear"]
    x0, x1 = d["sol_x"]
    wall = 3.0
    zb = -fz / 2 - cl
    c = _box(x0 - 4.0, x1 + wall, -fy / 2 - cl - wall, fy / 2 + cl + wall, d["deck_top"], fz / 2 - 4.0)
    c -= _box(x0 - 5.0, x1 + cl, -fy / 2 - cl, fy / 2 + cl, zb, 20.0)
    c -= B.Pos(x1 + wall / 2, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(SOLENOID_JF0826B["plunger_d"] / 2 + 1.0, wall + 2)
    for xx in sol_screw_x(p):
        for yy in (-10.0, 10.0):
            c -= B.Pos(xx, yy, d["deck_top"] - 1) * B.Cylinder(M3["clear"] / 2, 60, align=MIN)
    for xx in (x0 + 4.0, x1 - 4.0):                                  # strap screws into inserts on the side walls
        for yy in (-(fy / 2 + cl + wall / 2), fy / 2 + cl + wall / 2):
            c -= B.Pos(xx, yy, fz / 2 - 4.0 - INSERT_M3x6x5["depth"]) * B.Cylinder(1.25, INSERT_M3x6x5["depth"] + 0.01, align=MIN)
    return c


def sol_strap(p=P):
    d = derive(p)
    fx, fy, fz = SOLENOID_JF0826B["frame"]
    cl = p["sol_clear"]
    x0, x1 = d["sol_x"]
    wall = 3.0
    t = p["sol_strap_t"]
    st = _box(x0 + 1.0, x1 - 1.0, -fy / 2 - cl - wall, fy / 2 + cl + wall, fz / 2 + cl, fz / 2 + cl + t)
    st += _box(x0 + 1.0, x1 - 1.0, -fy / 2 - cl - wall, -fy / 2 - cl, fz / 2 - 4.0, fz / 2 + cl + 0.01)
    st += _box(x0 + 1.0, x1 - 1.0, fy / 2 + cl, fy / 2 + cl + wall, fz / 2 - 4.0, fz / 2 + cl + 0.01)
    for xx in (x0 + 4.0, x1 - 4.0):
        for yy in (-(fy / 2 + cl + wall / 2), fy / 2 + cl + wall / 2):
            st -= B.Pos(xx, yy, fz / 2 - 5.0) * B.Cylinder(M3["clear"] / 2, 20, align=MIN)
    return st


def solenoid_dummy(p=P):
    d = derive(p)
    fx, fy, fz = SOLENOID_JF0826B["frame"]
    x0, x1 = d["sol_x"]
    s = _box(x0, x1, -fy / 2, fy / 2, -fz / 2, fz / 2)
    s += B.Pos(x1 + SOLENOID_JF0826B["plunger_out"] / 2, 0, 0) * B.Rot(0, 90, 0) * \
        B.Cylinder(SOLENOID_JF0826B["push_d"] / 2, SOLENOID_JF0826B["plunger_out"])       # push end (nut)
    tail = L["sol_tail"]
    s += B.Pos((tail + x0) / 2, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(SOLENOID_JF0826B["pull_d"] / 2, x0 - tail)   # spring end
    return s


def round_part(x_nose=None, p=P):
    """Round at rest in the rail (Ø17, nose at layout's nose_rest)."""
    d = derive(p)
    xn = d["round_x"][1] if x_nose is None else x_nose
    return B.Pos(xn - ROUND["len"] / 2, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(ROUND["d_max"] / 2, ROUND["len"])


def rail_stand(angle, p=P):
    """Stand under one long edge of the launcher deck: tall end at the front (+x) so the shot rises by
    `angle`; tall enough at the rear that the feed deck behind clears the table."""
    x0, x1 = p["deck_x"]
    h0 = 6.0 + (x0 - p["feed_x"][0]) * math.tan(math.radians(angle))
    h1 = h0 + (x1 - x0) * math.tan(math.radians(angle))
    with B.BuildPart() as bp:
        with B.BuildSketch(B.Plane.XZ):
            B.Polygon((x0, 0), (x1, 0), (x1, h1), (x0, h0), align=None)
        B.extrude(amount=7.5, both=True)
    r = bp.part
    for xx in (x0 + 10, x1 - 10):
        ztop = h0 + (xx - x0) * math.tan(math.radians(angle))
        r -= B.Pos(xx, 0, -1) * B.Cylinder(M3["clear"] / 2, ztop + 2, align=MIN)
        r -= B.Pos(xx, 0, -1) * B.Cylinder(M3["cbore"] / 2, ztop - 3 + 1, align=MIN)
    return r


def motor_dummy():
    m = B.Cylinder(MOTOR["base_d"] / 2, MOTOR["body_h"] - MOTOR["bell_len"], align=MIN)
    m += B.Pos(0, 0, MOTOR["body_h"] - MOTOR["bell_len"]) * B.Cylinder(MOTOR["bell_d"] / 2, MOTOR["bell_len"], align=MIN)
    m += B.Pos(0, 0, MOTOR["body_h"]) * B.Cylinder(2.5, MOTOR["shaft_len"], align=MIN)
    return m


def wheel_set():
    d = derive()
    w = W.build_hub() + W.build_tyre().moved(B.Location((0, 0, W.derive()["tyre_z0"]))) + \
        W.build_cap().moved(B.Location((0, 0, W.derive()["hub_h"])))
    return B.Pos(0, 0, d["hub_z_in_motor"]) * w


# ---------------------------------------------------------------- checks

def pin_alignment(g=G):
    worst = 0.0
    for r, angles in g["rows"].items():
        for th in angles:
            x0, z0 = _polar(r, g["pin_phi"])
            a = math.radians(th)
            xw, zw = x0 * math.cos(a) + z0 * math.sin(a), -x0 * math.sin(a) + z0 * math.cos(a)
            xs, zs = _polar(r, g["pin_phi"] - th)
            worst = max(worst, math.hypot(xw - xs, zw - zs))
    return worst


def ear_low_z(theta, g=G):
    zs = []
    regions = [(g["ear_r"], g["ear_phi"]), (g["web_r"], g["web_phi"])]
    for r, ph in _bolt_polar(g):
        regions.append(((r - g["pad_r"], r + g["pad_r"]), (ph - 8, ph + 8)))
    for radii, phis in regions:
        lo, hi = phis[0] - theta, phis[1] - theta
        for r in radii:
            for ph in (lo, hi) + ((0.0,) if lo < 0 < hi else ()):
                zs.append(_polar(r, ph)[1])
    return min(zs)


def checks(p=P, g=G):
    d = derive(p)
    B.wall_check("carrier's ear and pads above the deck at %d deg" % max(THETAS), ear_low_z(max(THETAS)) - d["deck_top"], 2.0)
    B.wall_check("saddle B band under the carrier arc", -(g["rc"] + g["rs_clear"]) - d["deck_top"], 4.0)
    B.wall_check("carriage A band under the carrier arc", -(g["rc"] + g["rs_clear"]) - d["carr_bot"], 4.0)
    for r, angles in g["rows"].items():
        a = sorted(angles)
        for k in range(len(a) - 1):
            gap = 2 * r * math.sin(math.radians((a[k + 1] - a[k]) / 2)) - g["pin_d"]
            B.wall_check("web between pin holes %d and %d deg (r %.0f)" % (a[k], a[k + 1], r), gap, 2.5)
    B.wall_check("pin holes inside the ear (outer row)", g["ear_r"][1] - max(g["rows"]) - g["pin_d"] / 2, 1.5)
    x, z = _polar(min(g["rows"]), g["pin_phi"])
    B.wall_check("pin holes under the ear top", g["ear_ztop"] - (z + g["pin_d"] / 2), 1.5)
    seat = -d["mid_above_base_face"]
    for x, z in g["bolts"]:
        B.wall_check("carrier wall over a clamp bolt", (seat - g["boss_h"]) - (z + M3["clear"] / 2), 2.5)
        B.wall_check("carrier wall under a clamp bolt", (z - M3["clear"] / 2) + math.sqrt(g["rc"] ** 2 - x ** 2), 2.5)
        cb_x = MOTOR["mount_r_square"] * math.cos(math.radians(45)) + M3["cbore"] / 2
        B.wall_check("clamp bolt clear of the motor screw counterbores (x)", abs(x) - M3["clear"] / 2 - cb_x, 1.0)
    grip = (g["cheek_y"][1] - g["head_channel"]) - g["inner_y"][0]
    B.wall_check("M3 x 50 through the whole nut (grip %.1f)" % grip, 50.0 - grip, 0.3)
    if pin_alignment(g) > 1e-6:
        raise B.VerifyError("carrier pin holes do not meet the saddle holes: %.4f mm" % pin_alignment(g))
    # squeeze (design D11c, from layout): springs never coil-bound, preload reached at the stop
    B.wall_check("springs not coil-bound at Ø17 + overtravel",
                 d["spring_len_stop"] - d["delta"][1] - L["slide_over"] - SPRING_6["solid_len"], 1.0)
    B.wall_check("wheel gap at the stop below the smallest round", ROUND["d_min"] - (p["c_stop"] - W.P["tyre_od"]), 1.0)
    B.wall_check("LM6UU tower clear of the saddle cheek (x)", p["tower_x"][0] - g["cheek_x"][1], 3.0)
    B.wall_check("launcher deck fits the A1 mini bed", 180.0 - max(p["deck_x"][1] - p["deck_x"][0], p["deck_y"][1] - p["deck_y"][0]), 0.0)
    B.wall_check("feed deck + tongue fit the bed", 180.0 - (p["feed_x"][1] - p["feed_x"][0]), 0.0)


def interference(parts, allowed):
    names = list(parts)
    bad = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if {names[i], names[j]} in allowed:
                continue
            v = (parts[names[i]] & parts[names[j]]).volume
            if v > 0.5:
                bad.append((names[i], names[j], round(v, 1)))
    return bad


def assembly(theta, delta, p=P):
    parts = {"deck": deck(p), "feed_deck": feed_deck(p), "frame_f": rod_frame(1, p), "frame_r": rod_frame(-1, p),
             "rods": rods(p), "stops": stop_screws(p), "rail": rail(p), "sol_cradle": sol_cradle(p),
             "sol_strap": sol_strap(p), "solenoid": solenoid_dummy(p), "round": round_part(p=p),
             "saddleB": seat_place("B", p) * saddle(derive(p)["deck_top"], p),
             "carriage": slide(delta) * carriage(p), "lm6uu": lm6uu(delta, p), "springs": springs(delta, p)}
    for sd in ("A", "B"):
        dl = delta if sd == "A" else 0.0
        m = motor_frame(sd, theta, dl, p)
        parts["carrier" + sd] = carrier_world(sd, theta, dl, p)
        parts["motor" + sd] = m * motor_dummy()
        parts["wheel" + sd] = m * wheel_set()
        parts["pin" + sd] = pin_world(sd, theta, dl, p)
        parts["bolts" + sd] = bolts_world(sd, theta, dl, p)
    return parts


ALLOWED = [{"carrier" + s, "motor" + s} for s in "AB"] + [{"motor" + s, "wheel" + s} for s in "AB"] +     [{"frame_f", "stops"}, {"frame_r", "stops"}]           # the stop screws thread into their tapped holes


def main():
    out = os.path.join(HERE, "out")
    os.makedirs(out, exist_ok=True)
    checks()
    d = derive()
    print("squeeze: delta %.1f..%.1f mm -> %.1f..%.1f N (F0 %.0f N, k %.1f N/mm, spring %.1f long at the stop)"
          % (*d["delta"], *d["force"], L["spring_f0"], d["k_tot"], d["spring_len_stop"]), flush=True)
    B.export_verified(deck(), os.path.join(out, "rig_deck.stl"), "rig_deck", step=True)
    B.export_verified(feed_deck(), os.path.join(out, "rig_feed_deck.stl"), "rig_feed_deck", step=True)
    B.export_verified(carriage(), os.path.join(out, "rig_carriage.stl"), "rig_carriage", step=True)
    B.export_verified(saddle(d["deck_top"]), os.path.join(out, "rig_saddle_B.stl"), "rig_saddle_B", step=True)
    B.export_verified(carrier(), os.path.join(out, "rig_carrier.stl"), "rig_carrier", step=True)
    B.export_verified(rod_frame(1), os.path.join(out, "rig_rod_frame_front.stl"), "rig_rod_frame_front", step=True)
    B.export_verified(rod_frame(-1), os.path.join(out, "rig_rod_frame_rear.stl"), "rig_rod_frame_rear", step=True)
    B.export_verified(rail(), os.path.join(out, "rig_rail.stl"), "rig_rail", step=True)
    B.export_verified(sol_cradle(), os.path.join(out, "rig_sol_cradle.stl"), "rig_sol_cradle", step=True)
    B.export_verified(sol_strap(), os.path.join(out, "rig_sol_strap.stl"), "rig_sol_strap", step=True)
    for ang in (15, 30):
        B.export_verified(rail_stand(ang), os.path.join(out, f"rig_stand_{ang}.stl"), f"stand_{ang}")
    for th in THETAS:
        for dl in (0.0, d["delta"][0], d["delta"][1], d["delta"][1] + L["slide_over"]):
            bad = interference(assembly(th, dl), ALLOWED)
            print("assembly theta=%d delta=%.1f: %s" % (th, dl, "CLEAN" if not bad else "OVERLAP %s" % bad), flush=True)
    asm = None
    for v in assembly(20, d["delta"][1]).values():
        asm = v if asm is None else asm + v
    B.export_step(asm, os.path.join(out, "rig_assembly_20deg.step"))
    print("rig: deck top %.1f, carriage floor %.1f, ear %.1f above the deck at %d deg"
          % (d["deck_top"], d["carr_bot"], ear_low_z(max(THETAS)) - d["deck_top"], max(THETAS)))


if __name__ == "__main__":
    main()
