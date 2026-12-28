"""Master layout of the rebuilt shooter, rev D3: the cannon (OpenSpec rebuild-bldc-shooter, designs D11 + D12).

The only place the turret's datums are typed. Every part module imports L = derive() and builds from
it; bought-part sizes come from purchased.py. Run this file for the datum summary and the checks.

Components (design D11, one module each, every part named COMPONENT/part):
  BASE        base.py        fixed: Mean Well (long side along x) + AC inlet, boards, pan switch, ribbon deck clamp
  PAN_DRIVE   pan_drive.py   direct-drive cycloidal (pan stepper on the axis under the deck), output turns the carriage
  CARRIAGE    carriage.py    bed, skirt (outer wall of the pan ribbon channel), cheeks, left 6806, tilt switch
  TILT_DRIVE  tilt_drive.py  the same cycloidal on the right cheek, stepper outside on the axis, output = right trunnion
  BARREL      barrel.py      receiver, right trunnion, left trunnion stub + ESC box, cosmetic shroud / tube / cascabel
    LAUNCHER  launcher.py    two fixed skew-20 seats, tyre D at gap 13.52 (no springs, no slide)
    FEED      feed.py        breech rail, gravity hopper (10), JF-0826B pusher

Frames (CLAUDE.md conventions):
- World {0}: bottom centre of the base, x front, y left, z up. Pan + = left (about +z).
- Carriage frame: world rotated by pan about z. Carriage parts are built at pan = 0.
- Reducer frame (cycloidal.py): axis z, z = 0 on the ground face (the face the ring housing bolts
  to), output toward +z, the stepper toward -z on the axis. reducer_to_carriage / pan_to_world place it.
- Barrel frame: origin on the trunnion axis where the muzzle line crosses it, X along the muzzle
  (forward), Y = world y, Z up at tilt 0. Tilt + = nose up (API sign). barrel_to_world(pan, tilt).
- Launcher frame: the barrel frame shifted to the nip (X = x_nip). Launcher and feed parts use it.

Revision "D3" (2026-12-22). EST = bought size or mass still to be measured (purchased.py).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B  # noqa: E402
from purchased import (ROUND, MOTOR, PSU_LRS150, AC_INLET, NEMA17_PANCAKE, SOLENOID_JF0826B,  # noqa: E402
                       WIRE, RIBBON_SLEEVE_T, BEARING_6806)
import wheel as W  # noqa: E402

REVISION = "D4 2026-12-22"

P = {
    # ---------------- BASE: rounded-square case, one shell (printed deck down) + one floor ----------
    "base_w": 176.0,              # width (y) and the front case's length (x): each case fits the A1 mini bed (180)
    "bay_len": 66.0,              # rear electronics bay behind the PSU's terminal end (D13a): tray 56 deep + 2 walls + wires
    "base_corner_r": 30.0,
    "base_wall": 3.0, "base_floor_t": 3.0, "deck_t": 6.0,
    "psu_clear": 8.0,             # PSU top to the pan motor body: room for the 4 leads out of its rear face (bend r 5 x OD + OD)
    # ---------------- cycloidal reducer (pan and tilt use the same size, ruling R1) ----------------
    "cyc_lobes": 15,              # 16 ring pins, ratio 15 (ring fixed, output via pins)
    "cyc_ring_r": 38.0, "cyc_e": 1.2, "cyc_out_r": 26.4, "cyc_out_n": 8,
    "cyc_profile_clear": 0.05, "cyc_ring_bore_clear": 0.8,
    "ecc_hub_d": 16.0,            # eccentric hub round the motor shaft (D bore Ø5 + M3 set screw in an insert)
    "spigot_od": 30.0,            # housing spigot into the ground plate; its bore takes the motor's Ø22 boss
    # ---------------- PAN ----------------
    "pan_work": 110.0, "pan_home_trip": 114.0, "pan_flag_arc": 25.0,
    "pan_switch_deg": -33.0, "pan_switch_r": 81.0,   # outside the ribbon skirt (D12b)
    # ---------------- pan ribbon channel (D12b) ----------------
    "chan_out_r": 72.0,           # skirt inner face (the channel's outer wall turns with the carriage)
    "skirt_t": 3.0,
    "ribbon_deg": -50.0,          # both ribbon clamps at this angle (pan 0), on the tilt-stepper side (D13b)
    "ribbon_clear": 3.0,          # ribbon top below the bed
    # ---------------- CARRIAGE ----------------
    "turntable_r": 88.0, "turntable_t": 6.0,
    "cheek_t": 6.0,
    "trunnion_above_table": 72.0, # trunnion axis above the turntable top (barrel rear clears at +40)
    # ---------------- BARREL ----------------
    "x_nip": 102.0,               # nip ahead of the trunnion: launcher + shroud clear the r 52 cheek discs
    "wall_y": 34.0,               # receiver wall outer faces at +-wall_y (trunnion flanges)
    "wall_t": 6.0,
    "floor_z": (-38.0, -34.0),    # receiver floor (barrel frame), under the launcher base plate at the front
    "receiver_x": (-60.0, 80.0),  # receiver floor runs under the launcher base plate (lap joint)
    "tilt_min": 10.0, "tilt_max": 40.0, "tilt_default": 25.0,
    "tilt_home_touch": 7.5,       # receiver floor touches the switch roller here; 1.7 mm clear at +10, 1.4 mm overtravel at the stop
    "tilt_switch_x": 40.0,        # contact point on the floor underside (barrel frame X)
    "tilt_stop": 5.8,             # low hard stop (pads on the carriage): unpowered the barrel rests here
    "bias_min": 0.03,             # N.m nose-down at every tilt and fill (design D11d)
    # ---------------- LAUNCHER (launcher frame: origin at the nip) ----------------
    "skew": 20.0,                 # deg, fixed (user 2026-12-21; sim D2)
    "tyre_squeeze": 1.09,         # tyre D: 20 N on Ø15.7 (tools/tyre_nl.py, rig v39) -> c = 45 + 15.7 - 2 x 1.09 = 58.52
    "lb_plate_z": (-34.0, -30.0), # launcher base plate (same level as the receiver floor)
    "lb_x": (-40.0, 40.0),
    # ---------------- left trunnion (D12c, barrel frame) ----------------
    "stub_wall": 4.0,             # printed hollow stub in the left cheek's 6806
    "esc_box_wall": 2.5, "esc_box_clear": 2.0, "esc_standoff": 4.0,
    # ---------------- FEED (launcher frame) ----------------
    "nose_rest": -13.0,           # round nose at rest (against the plunger)
    "rail_clear": 0.4,            # radial clearance on Ø17 in the rail / hopper
    "hopper_n": 10,
    "hopper_wall": 2.0,
    "hopper_front_z": 10.5,       # front wall lower edge: above round 1 (8.5), below round 2's centre
    "hopper_side_cut": (-26.0, 14.0),  # side walls start at z 14 forward of x -26 (tilted tyres)
    "rail_floor_x1": -12.0,       # rail floor front end
    # ---------------- cosmetics (barrel frame) ----------------
    "shroud_y": 86.0, "shroud_z": (-42.0, 26.0), "shroud_back": 48.0, "shroud_front": 52.0,
    "cheek_r": 52.0, "holding_nm": 0.118,    # cheek disc radius; DSH40EX24A holding 1200 gf.cm at 1.0 A (maker datasheet)
    "btube_len": 60.0, "btube_id": 34.0, "btube_od": (41.0, 38.0), "muzzle_od": 46.0,   # cosmetic barrel tube
}


def derive(p=P):
    d = dict(p)
    w = W.derive()
    d["tyre_r"] = w["tyre_od"] / 2 if "tyre_od" in w else W.P["tyre_od"] / 2
    # ---------- BASE ----------
    d["psu_top"] = p["base_floor_t"] + PSU_LRS150["h"]
    # reducer stack below the ground face (reducer frame): ground plate, then the stepper on the axis
    d["red_motor_face"] = -p["deck_t"]                          # motor flange against the plate underside
    d["red_motor_bottom"] = d["red_motor_face"] - NEMA17_PANCAKE["body_len"]
    d["red_boss_top"] = d["red_motor_face"] + NEMA17_PANCAKE["boss_h"]
    d["red_shaft_top"] = d["red_motor_face"] + NEMA17_PANCAKE["shaft_len_max"]      # tip, longest reading
    d["red_shaft_top_min"] = d["red_motor_face"] + NEMA17_PANCAKE["shaft_len"]      # tip, shortest reading
    d["red_flat_z0"] = d["red_shaft_top"] - NEMA17_PANCAKE["flat_len"]              # D-flat start on both readings
    d["z_deck"] = math.ceil(d["psu_top"] + p["psu_clear"] - d["red_motor_bottom"])
    d["base_h"] = d["z_deck"]
    # reducer stack above the ground (reducer frame), see cycloidal.py
    d["red_top"] = 39.5                                         # output hub face
    d["red_housing_top"] = 38.0
    d["ratio"] = p["cyc_lobes"]
    # ---------- CARRIAGE ----------
    d["z_turntable"] = (d["z_deck"] + d["red_top"], d["z_deck"] + d["red_top"] + p["turntable_t"])
    d["z_trunnion"] = d["z_turntable"][1] + p["trunnion_above_table"]
    d["cheek_in_y"] = p["wall_y"] + d["red_top"]                # ground face of the tilt reducer
    d["cheek_y"] = (d["cheek_in_y"], d["cheek_in_y"] + p["cheek_t"])
    # ---------- pan ribbon channel ----------
    rib = WIRE["pan_bundle"]
    d["ribbon_t"] = max(od for _, od in rib.values()) + 2 * RIBBON_SLEEVE_T
    d["ribbon_h"] = sum(n * od for n, od in rib.values()) + 2 * RIBBON_SLEEVE_T
    d["chan_in_r"] = 47.0                                       # = cycloidal HOUSING_R (the fixed inner wall)
    d["uturn_r"] = (p["chan_out_r"] - d["chan_in_r"] - d["ribbon_t"]) / 2
    d["ribbon_len"] = round(math.pi * (d["chan_in_r"] + p["chan_out_r"]) + math.pi * d["uturn_r"] + 40.0)
    # ---------- LAUNCHER ----------
    d["c_stop"] = 2 * d["tyre_r"] + ROUND["d_min"] - 2 * p["tyre_squeeze"]
    d["wheel_y"] = d["c_stop"] / 2
    d["gap_stop"] = d["c_stop"] - 2 * d["tyre_r"]
    # grab: the tyre gap equals the round diameter at x = -sqrt(R^2 - (c/2 - d/2)^2) from the nip
    d["grab"] = tuple(-math.sqrt(d["tyre_r"] ** 2 - (d["c_stop"] / 2 - dd / 2) ** 2)
                      for dd in (ROUND["d_min"], ROUND["d_max"]))
    # ---------- FEED ----------
    d["round_rest"] = (p["nose_rest"] - ROUND["len"], p["nose_rest"])
    d["plunger_rest"] = d["round_rest"][0]
    d["hopper_in_x"] = (d["round_rest"][0] - 1.0, p["nose_rest"] + 1.0)
    d["hopper_in_y"] = ROUND["d_max"] / 2 + p["rail_clear"]
    d["hopper_top"] = -ROUND["d_max"] / 2 + p["hopper_n"] * ROUND["d_max"] + 12.0
    d["push_to_grab"] = tuple(g - p["nose_rest"] for g in d["grab"])
    d["sol_face"] = d["plunger_rest"] - SOLENOID_JF0826B["plunger_out"]
    d["sol_x"] = (d["sol_face"] - SOLENOID_JF0826B["frame"][0], d["sol_face"])
    d["sol_tail"] = d["sol_x"][0] - SOLENOID_JF0826B["pull_out"]          # spring end, behind the frame
    tilt_hi = math.radians(p["tilt_max"])
    d["drop_ms"] = 1000 * math.sqrt(2 * ROUND["d_max"] / (9.81e3 * math.cos(tilt_hi)))
    # ---------- cables ----------
    d["pan_conductors"] = WIRE["pan_bundle"]
    d["tilt_conductors"] = WIRE["tilt_bundle"]
    d["pan_bundle_d"] = bundle_d(WIRE["pan_bundle"])
    d["tilt_bundle_d"] = bundle_d(WIRE["tilt_bundle"])
    # ---------- left trunnion stub (6806 in the left cheek) ----------
    d["stub_od"] = BEARING_6806["id"]
    d["stub_id"] = d["stub_od"] - 2 * p["stub_wall"]
    return d


def bundle_d(bundle, fill=0.6):
    """Bundle Ø for a list of (count, wire OD) at a packing fill of 0.6."""
    a = sum(n * math.pi * od ** 2 / 4 for n, od in bundle.values())
    return 2 * math.sqrt(a / fill / math.pi)


# ------------------------------------------------------------------ frame maps
def carriage_to_world(pan):
    return B.Rot(0, 0, pan)


def pan_reducer_to_world(L):
    """Reducer frame of PAN_DRIVE in the world (pan = 0 for the turning parts)."""
    return B.Pos(0, 0, L["z_deck"])


def tilt_reducer_to_carriage(L):
    """Reducer frame of TILT_DRIVE in the carriage frame: ground face on the right cheek's inner face
    (y = -cheek_in_y), axis +y (toward the barrel), x = world x."""
    return B.Location(B.Plane(origin=(0, -L["cheek_in_y"], L["z_trunnion"]), x_dir=(1, 0, 0), z_dir=(0, 1, 0)))


def barrel_to_carriage(L, tilt):
    return B.Pos(0, 0, L["z_trunnion"]) * B.Rot(0, -tilt, 0)


def barrel_to_world(L, pan, tilt):
    return carriage_to_world(pan) * barrel_to_carriage(L, tilt)


def launcher_to_barrel(L):
    return B.Pos(L["x_nip"], 0, 0)


# ------------------------------------------------------------------ report
def summary(L=None):
    L = L or derive()
    lines = [
        ("layout", REVISION),
        ("base", "%.0f x %.0f (front case %.0f + rear bay %.0f), deck top z %.0f (PSU long side along x, terminals facing the bay; "
         "PSU top %.0f + %.0f, pan motor bottom %.1f below the deck)" %
         (L["base_w"] + L["bay_len"], L["base_w"], L["base_w"], L["bay_len"], L["z_deck"], L["psu_top"], L["psu_clear"],
          -L["red_motor_bottom"])),
        ("pan", "direct-drive cycloidal 1:%d, ring R%.0f, e %.1f; turntable z %.1f..%.1f" %
         (L["ratio"], L["cyc_ring_r"], L["cyc_e"], *L["z_turntable"])),
        ("trunnion", "z %.1f, cheeks y +-%.1f..%.1f, barrel walls +-%.0f" %
         (L["z_trunnion"], *L["cheek_y"], L["wall_y"])),
        ("launcher", "nip %.0f ahead of the trunnion, skew %.0f deg, fixed seats c %.2f (gap %.2f, tyre D squeeze %.2f on Ø15.7)" %
         (L["x_nip"], L["skew"], L["c_stop"], L["gap_stop"], L["tyre_squeeze"])),
        ("feed", "nose rest %.0f, grab %.1f (Ø15.7) / %.1f (Ø17): push %.1f / %.1f of the %.0f mm stroke" %
         (L["nose_rest"], *L["grab"], *L["push_to_grab"], SOLENOID_JF0826B["stroke"])),
        ("hopper", "%d rounds, top z %.0f above the round axis, next round drops in %.0f ms at +%.0f deg" %
         (L["hopper_n"], L["hopper_top"], L["drop_ms"], L["tilt_max"])),
        ("solenoid", "frame X %.0f..%.0f, tail %.0f (launcher frame)" % (*L["sol_x"], L["sol_tail"])),
        ("cables", "pan: %d conductors as a %.1f x %.1f ribbon, U-loop r %.1f in the channel r %.0f..%.0f (length %.0f); "
         "tilt: %d through the left stub Ø%.0f/%.0f (bundle Ø%.1f)" %
         (sum(n for n, _ in L["pan_conductors"].values()), L["ribbon_t"], L["ribbon_h"], L["uturn_r"], L["chan_in_r"],
          L["chan_out_r"], L["ribbon_len"], sum(n for n, _ in L["tilt_conductors"].values()), L["stub_od"], L["stub_id"],
          L["tilt_bundle_d"])),
        ("hopper!", "OPEN (D12f): the single column is too tall, a lower hopper is still to be designed"),
    ]
    return lines


def checks(L=None):
    L = L or derive()
    B.wall_check("push to the grab (Ø17 nose) leaves stroke margin",
                 SOLENOID_JF0826B["stroke"] - max(L["push_to_grab"]), 2.0)
    B.wall_check("round at rest clear of the tyres (Ø17 grab - rest nose)", min(L["grab"]) - L["nose_rest"], 3.0)
    B.wall_check("tyre gap below the smallest round", ROUND["d_min"] - L["gap_stop"], 1.0)
    B.wall_check("pan conductors <= 10", 10 - sum(n for n, _ in L["pan_conductors"].values()), 0)
    B.wall_check("tilt conductors <= 6", 6 - sum(n for n, _ in L["tilt_conductors"].values()), 0)
    B.wall_check("ribbon U-turn radius >= 4 x its thickness", L["uturn_r"] - 4 * L["ribbon_t"], 0.0)
    B.wall_check("ribbon under the bed", L["red_top"] - L["ribbon_h"] - L["ribbon_clear"], 0.0)
    B.wall_check("tilt bundle through the left stub (diametral)", L["stub_id"] - L["tilt_bundle_d"], 6.0)
    B.wall_check("pan motor shaft reaches into the eccentric cam (z)", L["red_shaft_top_min"] - 9.0, 4.0)
    B.wall_check("front case fits the A1 mini bed", 180.0 - L["base_w"], 2.0)
    B.wall_check("rear bay fits the A1 mini bed", 180.0 - max(L["bay_len"], L["base_w"]), 2.0)
    print("layout: OK")


if __name__ == "__main__":
    for k, v in summary():
        print("%-9s %s" % (k, v))
    checks()
