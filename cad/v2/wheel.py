"""Flywheel: printed hub (PLA+/PETG) + solid TPU 95A tyre (Chalawan3D) + side cap.

Mechanism (agreed 2026-12-18): the hub is centred by a cup around the motor bell (Ø26.9),
not by the shaft. The M5 prop nut only clamps the hub axially, through a clearance hole.
The tyre is keyed into 8 axial grooves on the hub rim, held by a lip on the motor side and
by the cap, screwed with 3x M3 into M3x3x4 inserts in the hub plate.

Hub frame: z = 0 at the hub bottom (motor side), axis = z. The bell top seats at z = bore_depth.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B
from purchased import MOTOR, M3, M5, INSERT_M3x3x4

P = {
    "tyre_od": 45.0,
    "tyre_t": 4.5,          # radial thickness of the TPU tyre
    "tyre_w": 12.0,         # tyre width = wheel width
    "tyre_squeeze": 0.2,    # tyre bore smaller than the hub rim (diametral interference)
    "keys": 8,
    "key_w": 2.0,
    "key_h": 1.0,
    "key_clear": 0.05,
    "lip": 1.5,             # hub lip on the motor side, radial overhang and thickness
    "bore_fit": 0.10,       # diametral clearance on the bell (coupon tunes it)
    "bore_depth": 8.0,      # how far the cup slides over the bell
    "plate_t": 5.5,         # hub plate above the bell top
    "cap_t": 2.0,
    "cap_id": 12.0,         # clears the M5 nylock (across corners 9.2) and washer
    "screw_r": 10.0,        # cap screws / inserts
    "chamfer": 0.5,
}


def derive(p=P):
    d = dict(p)
    d["rim_r"] = p["tyre_od"] / 2 - p["tyre_t"]           # hub rim radius under the tyre
    d["bore_d"] = MOTOR["bell_d"] + p["bore_fit"]
    d["hub_h"] = p["bore_depth"] + p["plate_t"]
    d["lip_r"] = d["rim_r"] + p["lip"]
    d["tyre_z0"] = p["lip"]                                 # tyre sits on the lip
    d["tyre_z1"] = d["tyre_z0"] + p["tyre_w"]
    d["wheel_mid_z"] = (d["tyre_z0"] + d["tyre_z1"]) / 2    # tyre centre plane, hub frame
    # tyre centre plane measured from the bell top (motor frame): bell top is at z = bore_depth
    d["mid_above_bell_top"] = d["wheel_mid_z"] - p["bore_depth"]
    # nut stack on the shaft: plate + washer + nut must sit on the thread and inside the shaft
    d["nut_start"] = p["plate_t"] + M5["washer_t"]
    d["nut_end"] = d["nut_start"] + M5["nut_h"]
    d["thread_start"] = MOTOR["shaft_len"] - MOTOR["thread_len"]
    return d


def build_hub(p=P):
    d = derive(p)
    hub = B.Cylinder(d["rim_r"], d["hub_h"], align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    hub += B.Cylinder(d["lip_r"], p["lip"], align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    # key grooves on the rim, open at the top (tyre slides on from the cap side)
    for i in range(p["keys"]):
        a = 360.0 * i / p["keys"]
        g = B.Pos(d["rim_r"] - p["key_h"] / 2, 0, d["tyre_z0"] + d["hub_h"] / 2) * \
            B.Box(p["key_h"] + 0.02, p["key_w"], d["hub_h"])
        hub -= B.Rot(0, 0, a) * g
    hub -= B.Cylinder(d["bore_d"] / 2, p["bore_depth"], align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    hub -= B.Cylinder(M5["clear"] / 2, d["hub_h"] + 1, align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    for i in range(3):
        a = math.radians(120 * i + 30)
        hub -= B.Pos(p["screw_r"] * math.cos(a), p["screw_r"] * math.sin(a), d["hub_h"] - INSERT_M3x3x4["depth"]) * \
            B.Cylinder(INSERT_M3x3x4["hole"] / 2, INSERT_M3x3x4["depth"] + 0.01,
                       align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    return hub


def build_tyre(p=P):
    d = derive(p)
    ri = d["rim_r"] - p["tyre_squeeze"] / 2
    tyre = B.Cylinder(p["tyre_od"] / 2, p["tyre_w"], align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    tyre -= B.Cylinder(ri, p["tyre_w"] + 1, align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    kh = p["key_h"] - p["key_clear"]
    kw = p["key_w"] - 2 * p["key_clear"]
    for i in range(p["keys"]):
        a = 360.0 * i / p["keys"]
        k = B.Pos(ri - kh / 2 + 0.01, 0, p["tyre_w"] / 2) * B.Box(kh + 0.02, kw, p["tyre_w"])
        tyre += B.Rot(0, 0, a) * k
    tyre = B.safe_chamfer(tyre, B.outer_of(B.top_edges(tyre)) + B.outer_of(B.bottom_edges(tyre)), p["chamfer"])
    return tyre


def build_cap(p=P):
    d = derive(p)
    cap = B.Cylinder(d["lip_r"], p["cap_t"], align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    cap -= B.Cylinder(p["cap_id"] / 2, p["cap_t"] + 1, align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    for i in range(3):
        a = math.radians(120 * i + 30)
        cap -= B.Pos(p["screw_r"] * math.cos(a), p["screw_r"] * math.sin(a), 0) * \
            B.Cylinder(M3["clear"] / 2, p["cap_t"] + 1, align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
    return cap


def build_fit_coupon(p=P, fits=(0.0, 0.1, 0.2, 0.3)):
    """Four 4 mm rings, bores bell_d + fit, side by side with 1-4 notches: print, try on the bell."""
    out = None
    for i, f in enumerate(fits):
        r = B.Cylinder(MOTOR["bell_d"] / 2 + 3, 4, align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
        r -= B.Cylinder((MOTOR["bell_d"] + f) / 2, 5, align=(B.Align.CENTER, B.Align.CENTER, B.Align.MIN))
        for n in range(i + 1):
            a = math.radians(90 + 12 * n)
            rr = MOTOR["bell_d"] / 2 + 3
            r -= B.Pos(rr * math.cos(a), rr * math.sin(a), 2) * B.Box(1.2, 1.2, 5)
        r = B.Pos(i * (MOTOR["bell_d"] + 8), 0, 0) * r
        out = r if out is None else out + r
    return out


def checks(p=P):
    d = derive(p)
    B.wall_check("hub rim wall under the key grooves", d["rim_r"] - p["key_h"] - d["bore_d"] / 2, 2.0)
    B.wall_check("plate floor under the inserts", p["plate_t"] - INSERT_M3x3x4["depth"], 1.5)
    B.wall_check("cap screw head clear of the cap bore", p["screw_r"] - M3["head_d"] / 2 - p["cap_id"] / 2, 0.5)
    B.wall_check("tyre solid under the keys", p["tyre_t"] - p["key_h"], 3.0)
    B.wall_check("nut fully on the thread", d["nut_start"] - d["thread_start"], 0.5)
    B.wall_check("shaft past the nut", MOTOR["shaft_len"] - d["nut_end"], 1.0)


def main():
    out = os.path.join(HERE, "out")
    os.makedirs(out, exist_ok=True)
    checks()
    d = derive()
    hub = build_hub()
    B.export_verified(hub, os.path.join(out, "wheel_hub.stl"), "wheel_hub", step=True)
    tyre = build_tyre()
    B.export_verified(tyre, os.path.join(out, "wheel_tyre_tpu.stl"), "wheel_tyre_tpu", step=True)
    cap = build_cap()
    B.export_verified(cap, os.path.join(out, "wheel_cap.stl"), "wheel_cap", step=True)
    coupon = build_fit_coupon()
    B.export_verified(coupon, os.path.join(out, "bell_fit_coupon.stl"), "bell_fit_coupon")
    print("wheel: tyre centre %.2f mm above the bell top; hub Ø%.1f; nut on thread %.1f-%.1f of %.1f"
          % (d["mid_above_bell_top"], 2 * d["rim_r"], d["nut_start"], d["nut_end"], MOTOR["shaft_len"]))


if __name__ == "__main__":
    main()
