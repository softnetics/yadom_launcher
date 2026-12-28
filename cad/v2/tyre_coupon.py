"""Spoked TPU tyre candidates (FEA: tools/tyre_fea.py, docs/spikes/tyre_fea.html) and a PLA test hub.

The same outer size as the solid tyre in wheel.py (OD 45, width 12), but on a smaller hub rim (r 16) so the
tyre has 6.5 mm of radial room: an inner band (1.0) keyed onto the hub, N straight spokes leaning by `lean`,
and an outer band (1.5) that touches the round. Geometry matches tools/tyre_fea.shape_spoked exactly.

Test hub (PLA): rim r 16 with the 8 key grooves, a lip on one side, a Ø5.5 bore for an M5 bolt as the axle.
Test: see the print set README (weights on the axle, the tyre standing on a flat and on a real round).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B
from purchased import M5
import wheel as WH

MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)

T = {
    "od": WH.P["tyre_od"], "w": WH.P["tyre_w"],
    "r_in": 16.0, "t_in": 1.0, "t_out": 1.5,
    "keys": WH.P["keys"], "key_w": WH.P["key_w"], "key_h": WH.P["key_h"], "key_clear": WH.P["key_clear"],
    "squeeze": WH.P["tyre_squeeze"], "chamfer": 0.5, "overlap": 0.3,
}

# candidates from the FEA sweep (label: N spokes, spoke thickness, lean deg)
CANDIDATES = {
    "A": (12, 0.8, 45.0),   # softest: 47 N on the Ø17 band at 20 N on Ø15.7; spokes 2 lines of a 0.4 nozzle
    "B": (12, 1.2, 30.0),   # 51 N; 3 lines, easier to print
    "C": (20, 1.2, 45.0),   # 52 N; more spokes, 3 % ripple
    # D: the pick of the large-deflection sweep (tools/tyre_nl.py, docs/spikes/tyre_nl_sweep_rank.json). Fine mesh:
    # 20 N on Ø15.7 at 1.09 mm, Ø17 band 41 N, ripple 6 %, spokes touch at 2.25 mm (0.5 mm past the band), still
    # reaches 20 N if TPU E is 20 instead of 26 MPa. Mount with the spokes trailing the spin (outer end behind the
    # inner end): slip drag then relieves the squeeze (15 / 32 N) instead of adding to it (28 / 61 N). The two wheels
    # spin opposite ways, so one tyre goes on flipped over.
    "D": (24, 1.2, 45.0),
}
ROOT_FILLET = {"D": 0.4}   # spoke roots rounded: the sweep's 28-34 % peak strain sits in those corners

HUB = {"lip": 1.5, "lip_r": 1.5, "bore": M5["clear"]}

# Tyre D on the motor (rig v38): hub rim r 16. Where the hub cups over the bell (z < bore_depth) the rim wall is only
# 16 - 13.5 = 2.5, so the key grooves run only in the solid top (z bore_depth..hub_h) and tyre D's keys only in its
# top KEY_LEN_D (the cap side). That makes the tyre one-sided, so wheel A gets a mirrored print (D_L) instead of a
# flipped D_R: both have the keyed face up and the spokes trailing their wheel's spin (A spins CCW from above, B CW).
KEY_LEN_D = WH.P["plate_t"] - 0.3


def tyre(n, ts, lean_deg, t=T, root_fillet=0.0, key_len=None):
    """key_len: keys only in the top key_len of the width (None: full width)."""
    r_in, r_out = t["r_in"], t["od"] / 2
    r0, r1 = r_in + t["t_in"], r_out - t["t_out"]
    ri = r_in - t["squeeze"] / 2
    w = t["w"]
    body = B.Cylinder(r_out, w, align=MIN) - B.Cylinder(r1, w + 1, align=MIN)                # outer band
    body += B.Cylinder(r0, w, align=MIN) - B.Cylinder(ri, w + 1, align=MIN)                    # inner band
    dphi = math.atan2((r1 - r0) * math.tan(math.radians(lean_deg)), r1)
    # the spoke box's square end meets the band at the lean angle: sink it deep enough that no end corner shows
    ov = t["overlap"] + ts / 2 * math.tan(math.radians(lean_deg))
    for k in range(n):
        ph = 2 * math.pi * k / n
        ax, ay = (r0 - ov) * math.cos(ph), (r0 - ov) * math.sin(ph)
        bx, by = (r1 + ov) * math.cos(ph + dphi), (r1 + ov) * math.sin(ph + dphi)
        L = math.hypot(bx - ax, by - ay)
        ang = math.degrees(math.atan2(by - ay, bx - ax))
        body += B.Pos((ax + bx) / 2, (ay + by) / 2, w / 2) * B.Rot(0, 0, ang) * B.Box(L, ts, w)
    if root_fillet:
        roots = [e for e in B.vertical_edges(body)
                 if min(abs(math.hypot(e.center().X, e.center().Y) - r) for r in (r0, r1)) < 0.05]
        body = B.safe_fillet(body, roots, root_fillet, "spoke roots")
    kh = t["key_h"] - t["key_clear"]
    kw = t["key_w"] - 2 * t["key_clear"]
    for i in range(t["keys"]):
        a = 360.0 * i / t["keys"]
        kl = w if key_len is None else key_len
        body += B.Rot(0, 0, a) * (B.Pos(ri - kh / 2 + 0.01, 0, w - kl / 2) * B.Box(kh + 0.02, kw, kl))
    body = B.safe_chamfer(body, B.outer_of(B.top_edges(body)) + B.outer_of(B.bottom_edges(body)), t["chamfer"])
    return body


def test_hub(t=T, h=HUB):
    r = t["r_in"]
    hh = t["w"] + h["lip"] + 1.0
    hub = B.Cylinder(r, hh, align=MIN) + B.Cylinder(r + h["lip_r"], h["lip"], align=MIN)
    for i in range(t["keys"]):
        a = 360.0 * i / t["keys"]
        hub -= B.Rot(0, 0, a) * (B.Pos(r - t["key_h"] / 2, 0, h["lip"] + hh / 2) * B.Box(t["key_h"] + 0.02, t["key_w"], hh))
    hub -= B.Cylinder(h["bore"] / 2, hh + 1, align=MIN)
    return hub


def tyre_d(hand="R"):
    """Tyre D for the motor hub: R spokes lead CCW (fits wheel B, spinning CW), L = its mirror (wheel A)."""
    n, ts, lean = CANDIDATES["D"]
    t = tyre(n, ts, lean, root_fillet=ROOT_FILLET["D"], key_len=KEY_LEN_D)
    return t if hand == "R" else t.mirror(B.Plane.XZ)


def hub_d_params():
    return dict(WH.P, tyre_t=WH.P["tyre_od"] / 2 - T["r_in"])


def hub_d():
    """wheel.build_hub on a rim of r 16, key grooves only above the bell (z >= bore_depth)."""
    p = hub_d_params()
    d = WH.derive(p)
    hub = B.Cylinder(d["rim_r"], d["hub_h"], align=MIN) + B.Cylinder(d["lip_r"], p["lip"], align=MIN)
    z0 = p["bore_depth"]
    for i in range(p["keys"]):
        a = 360.0 * i / p["keys"]
        hub -= B.Rot(0, 0, a) * (B.Pos(d["rim_r"] - p["key_h"] / 2, 0, z0 + (d["hub_h"] - z0) / 2 + 0.5) *
                                 B.Box(p["key_h"] + 0.02, p["key_w"], d["hub_h"] - z0 + 1))
    hub -= B.Cylinder(d["bore_d"] / 2, p["bore_depth"], align=MIN)
    hub -= B.Cylinder(M5["clear"] / 2, d["hub_h"] + 1, align=MIN)
    for i in range(3):
        a = math.radians(120 * i + 30)
        hub -= B.Pos(p["screw_r"] * math.cos(a), p["screw_r"] * math.sin(a), d["hub_h"] - WH.INSERT_M3x3x4["depth"]) *             B.Cylinder(WH.INSERT_M3x3x4["hole"] / 2, WH.INSERT_M3x3x4["depth"] + 0.01, align=MIN)
    return hub


def cap_d():
    return WH.build_cap(hub_d_params())


def checks(t=T):
    r_out = t["od"] / 2
    B.wall_check("spoke room between the bands", (r_out - t["t_out"]) - (t["r_in"] + t["t_in"]), 3.0)
    for lab, (n, ts, lean) in CANDIDATES.items():
        r0 = t["r_in"] + t["t_in"]
        gap = 2 * math.pi * r0 / n * math.cos(math.radians(lean)) - ts
        B.wall_check("tyre %s: gap between spokes at the inner band" % lab, gap, 1.5)
        B.wall_check("tyre %s: spoke at least 2 lines of a 0.4 nozzle" % lab, ts, 0.8)
    B.wall_check("hub rim wall under the key grooves", t["r_in"] - t["key_h"] - HUB["bore"] / 2, 3.0)
    hd = WH.derive(hub_d_params())
    B.wall_check("hub D: cup wall around the bell", hd["rim_r"] - hd["bore_d"] / 2, 2.0)
    B.wall_check("hub D: tyre keys end above the cup (tyre z)", (t["w"] - KEY_LEN_D) - (WH.P["bore_depth"] - hd["tyre_z0"]), 0.2)
    B.wall_check("hub D: key length", KEY_LEN_D, 4.0)


def main():
    out = os.path.join(HERE, "out", "tyres")
    os.makedirs(out, exist_ok=True)
    checks()
    for lab, (n, ts, lean) in CANDIDATES.items():
        name = "tyre_%s_N%d_t%.1f_lean%.0f" % (lab, n, ts, lean)
        B.export_verified(tyre(n, ts, lean, root_fillet=ROOT_FILLET.get(lab, 0.0)), os.path.join(out, name + ".stl"),
                          name, step=True)
    B.export_verified(test_hub(), os.path.join(out, "tyre_test_hub.stl"), "tyre_test_hub", step=True)
    for hand in "RL":
        name = "tyre_D%s_N24_t1.2_lean45_topkeys" % hand
        B.export_verified(tyre_d(hand), os.path.join(out, name + ".stl"), name, step=True)
    B.export_verified(hub_d(), os.path.join(out, "hub_D_r16.stl"), "hub_D_r16", step=True)
    B.export_verified(cap_d(), os.path.join(out, "cap_D_r16.stl"), "cap_D_r16", step=True)


if __name__ == "__main__":
    main()
