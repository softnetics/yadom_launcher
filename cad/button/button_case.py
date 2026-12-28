#!/usr/bin/env python3
"""button_case -- table button enclosure, concept (not printed yet).

A short cylinder, three printed parts plus a separate switch plate:
  base         cup: battery on the floor; XIAO upside down (components and USB-C facing down,
               soldered header pins pointing up), its back end on foam tape on the battery, the USB
               end in a cradle; USB-C flush in a flat on the right wall through a U slot open at the
               top (the board drops straight in, the lid's skirt closes the top of the slot); LED
               hole in the front wall (facing the presser); two posts with M3x3x4 heat-set inserts
  switch plate drops onto the posts after the board is in (it spans the battery, so it can't be
               part of the base), 2x M3x6 ISO 7380 button heads sunk flush in counterbores; carries
               the tact switch (thin 1.5 plate, legs bent over underneath, fences either side),
               thick only around the counterbores, two ribs underneath for stiffness, and a stop
               under the edge for the board's back edge when the USB plug pushes it in
  lid          skirt + top plate + guide tube for the cap, all above the pin tips; twist lock: three
               lugs inside the skirt run a J path in the base lip (down, turn right 15 deg, drop, turn
               back left): locked under a 2.5 separator, so a twist alone or a pull alone can't open it
  cap          slides in the guide tube, a 45 deg cone stops it in the tube's bottom chamfer; a plunger
               presses the switch.
               Goes into the lid from below before the lid goes on.

Frame: origin at the bottom centre. x right (USB side, as the presser sees it), y away from the
presser (LED wall is -y), z up. Millimetres.
Run: python cad/button/button_case.py -> cad/button/out/*.stl
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
import brep as B  # noqa: E402

PARAMS = {
    # bought parts (datasheet / typical; measure before printing)
    "bat_w": 30.0, "bat_l": 38.0, "bat_t": 6.0,     # LiPo 603040, measured 42 long with the PCM
    "pcm_l": 4.0,                                   # protection board + leads at the +y end
    "pcb_l": 21.0, "pcb_w": 17.8, "pcb_t": 1.0,     # XIAO
    "under_h": 3.5,          # below the (upside-down) PCB to the battery: the U.FL plug (2.4 mated) is on the
                             # chip side, so it faces the battery; its cable runs out under the board
    "shield_h": 1.6,
    "usb_w": 8.94, "usb_h": 3.16, "usb_l": 7.35, "usb_over": 1.76,  # USB-C receptacle, overhang past the PCB edge (measured)
    "hdr_h": 2.5, "pin_h": 6.0, "pin_pitch": 2.54, "pin_rows": 15.24, "pins": 7,   # soldered male header
    "wire_clear": 2.5,       # above the pin tips for wires soldered on them
    # 6x6 tact switch in hand ("ES 50" under it): body 6 square, 4.6 tall to the plunger top, round
    # plunger 3.5 dia, 4 legs 3.5 long (measured). Body height and leg pitch are the standard 6x6 THT
    # values (body 3.5, legs 0.7 wide on 6.5 x 4.5, PCB holes 1.0): legs 6.5 apart are joined inside,
    # the press connects across the 4.5 pitch. No positioning bosses.
    "sw": 6.0, "sw_tol": 0.2, "sw_body": 3.5,
    "sw_plunger": 3.5, "sw_h": 4.6,
    "sw_leg_l": 3.5, "sw_leg_w": 0.7, "sw_leg_long": 6.5, "sw_leg_short": 4.5, "sw_leg_hole": 1.3,
    "fence_t": 1.0, "fence_h": 1.2,                 # walls either side of the switch body (legs hold the other axis)
    "led_d": 5.0, "led_flange": 5.8, "led_flange_t": 1.0, "led_l": 8.0,   # 5 mm LED, 8 tall with its rim;
                             # pushed in from inside, rim on the wall's inner face, the dome stands out
    "led_below": 4.0,        # LED centre below the seam
    "ant_w": 38.0, "ant_h": 18.0, "ant_t": 0.3,     # FPC antenna from the S3 kit (measured), curved
                                                    # along the lid's inner wall on the left (-x), away from the battery
    "ant_margin": 0.5, "ant_lip_gap": 3.0,          # above the seam / below the top; lip cut-out past each end
    # enclosure
    "r_out": 30.0, "wall": 2.5, "floor": 1.5,
    "flat_in": 1.0,          # the right wall is cut flat this far in, so the port face sits flush
    "wall_flat": 1.5,        # wall behind the flat
    "usb_gap": 0.3,          # around the receptacle in the slot
    "lip_t": 1.0, "lip_fit": 0.15,
    "lip_in": 1.0,           # the lip is thickened inward by this (2.0 total) for the twist-lock paths,
                             # with a 45 deg chamfer under it so it prints without support
    # twist lock, a J path in the lip for each lug (lid angles; the lid goes on at its locked angle):
    # drop down the notch onto the separator, turn right (clockwise seen from above) along the upper
    # channel, drop through the slot into the lower channel, turn back left: the lug ends under the
    # separator, right next to where it is joined to the full-height lip. Uneven spacing = one way on.
    "lug_ang": (55.0, 100.0, 285.0), "lug_w": 5.0, "lug_h": 2.0, "lug_z": 0.1, "lug_clear": 0.3,
    "twist": 15.0,           # degrees of each turn
    "chan_clear": 0.3,       # above the lug in each channel
    "sep_t": 2.5,            # separator between the channels: holds the lid when it is pulled up
    "band_t": 1.5,           # lip above the upper channel
    "lip_flat_deg": 24.0,    # lip cut either side of the USB flat (header plastic sits at 19 deg)
    "post_d": 7.0, "post_x": -19.5, "post_y": 6.0,
    "ins_od": 4.0, "ins_len": 3.0,                  # M3x3x4 heat-set insert (thread x length x OD)
    "ins_d": 3.5, "ins_depth": 4.0,                 # its hole: OD 4 -> 3.5, length + 1
    "m3_clear": 3.4, "head_d": 5.7, "head_h": 1.65,  # ISO 7380 M3 button head
    "cb_d": 6.2, "cb_depth": 1.9,
    "plate_t": 1.5,          # thin plate: the switch legs come through and are bent under it
    "boss_t": 3.5,           # thick only around the two counterbores
    "rib_w": 1.6, "rib_h": 4.0, "rib_y": 8.5,       # two ribs underneath stiffen the 1.5 plate (cantilever from the posts)
    "plate_gap": 0.5,        # plate underside above the seam
    "top_t": 2.0, "cap_proud": 3.0, "cap_clear": 0.3, "cap_wall": 1.5, "cap_top": 2.0,
    "tube_wall": 2.5, "tube_len": 8.0, "flange": 1.5, "flange_t": 1.0,   # flange: 45 deg stop, cone on
                             # the cap into a matching chamfer at the tube's bottom (prints without support)
    "plunger_d": 6.0,
}


def derive(P):
    d = dict(P)
    d["r_in"] = P["r_out"] - P["wall"]
    d["x_flat"] = P["r_out"] - P["flat_in"]
    d["bat_y0"] = -(P["bat_l"] + P["pcm_l"]) / 2
    d["bat_z1"] = P["floor"] + P["bat_t"]
    d["pcb_z0"] = d["bat_z1"] + P["under_h"]               # component side, facing down
    d["pcb_z1"] = d["pcb_z0"] + P["pcb_t"]
    d["usb_x1"] = d["x_flat"]                              # flush with the flat
    d["pcb_x1"] = d["usb_x1"] - P["usb_over"]
    d["pcb_x0"] = d["pcb_x1"] - P["pcb_l"]
    d["pcb_xc"] = (d["pcb_x0"] + d["pcb_x1"]) / 2
    d["usb_z0"] = d["pcb_z0"] - P["usb_h"]
    d["seam"] = d["pcb_z1"] + P["usb_gap"]                 # base rim: the lid skirt closes the slot top
    d["hdr_z1"] = d["pcb_z1"] + P["hdr_h"]
    d["pin_z1"] = d["hdr_z1"] + P["pin_h"]
    d["post_z1"] = d["seam"] + P["plate_gap"]
    d["plate_z1"] = d["post_z1"] + P["plate_t"]
    d["boss_z1"] = d["post_z1"] + P["boss_t"]
    d["hdr_x0"] = d["pcb_xc"] - P["pins"] * P["pin_pitch"] / 2
    d["sw_top"] = d["plate_z1"] + P["sw_h"]
    d["cap_r"] = 20.0
    d["tube_ri"] = d["cap_r"] + P["cap_clear"]
    d["tube_z0"] = d["pin_z1"] + P["wire_clear"] + P["flange_t"]   # cap flange stays above the wires
    # the lid is as tall as the antenna needs (its wall is the only place far enough from the battery)
    d["ant_z0"] = d["seam"] + P["ant_margin"]
    need = d["ant_z0"] + P["ant_h"] + P["ant_margin"]
    d["top_z0"] = max(d["tube_z0"] + P["tube_len"] - P["top_t"], math.ceil(need * 10 - 1e-6) / 10 + 0.1)
    d["top_z1"] = d["top_z0"] + P["top_t"]
    d["cap_z1"] = d["top_z1"] + P["cap_proud"]
    d["led_z"] = d["seam"] - P["led_below"]
    d["skirt_ri"] = d["r_in"] + P["lip_t"] + P["lip_fit"]
    d["ant_r"] = d["skirt_ri"] - P["ant_t"]
    d["ant_deg"] = P["ant_w"] / d["skirt_ri"] * 180 / 3.141592653589793
    # twist lock (z levels in the base)
    d["lip_ri"] = d["r_in"] - P["lip_in"]
    d["r_lip"] = (d["lip_ri"] + d["r_in"] + P["lip_t"]) / 2
    d["lug_deg"] = P["lug_w"] / d["r_lip"] * 180 / math.pi
    d["lug_cdeg"] = P["lug_clear"] / d["r_lip"] * 180 / math.pi
    d["lug_z0"] = d["seam"] + P["lug_z"]                    # lid seated
    d["lug_z1"] = d["lug_z0"] + P["lug_h"]
    d["lo_z1"] = d["lug_z1"] + P["chan_clear"]              # lower channel: seam .. lo_z1
    d["sep_z1"] = d["lo_z1"] + P["sep_t"]                   # separator: lo_z1 .. sep_z1
    d["lift"] = d["sep_z1"] - d["lug_z0"]                   # lid raised this much on the upper level
    d["up_z1"] = d["sep_z1"] + P["lug_h"] + P["chan_clear"]  # upper channel: sep_z1 .. up_z1
    d["lip_z1"] = d["up_z1"] + P["band_t"]
    d["lip_h"] = d["lip_z1"] - d["seam"]
    # lip sectors cut away (degrees, start < end); the lid turns to -twist and back
    T = P["twist"]
    a_ant = (d["ant_deg"] + 2 * P["ant_lip_gap"] / d["skirt_ri"] * 180 / math.pi) / 2
    d["lip_cuts"] = [("flat", -P["lip_flat_deg"] - T, P["lip_flat_deg"]), ("antenna", 180 - a_ant - T, 180 + a_ant)]
    h = d["lug_deg"] / 2 + d["lug_cdeg"]
    for i, a in enumerate(P["lug_ang"]):
        d["lip_cuts"].append((f"lug {i + 1} path", a - T - h, a + h))
    return d


D = derive(PARAMS)


def checks():
    """dimensions the bounding box can't see (never lower a minimum to pass: fix the geometry)"""
    P = PARAMS
    B.wall_check("outer wall", P["wall"], 2.0)
    B.wall_check("floor", P["floor"], 1.2)
    B.wall_check("wall behind the USB flat", D["x_flat"] - D["r_in"], 1.2)
    B.wall_check("wall beside the USB slot", P["usb_over"] - 0.2, 1.0)   # 1.0 = the shell minimum for these prints
    B.wall_check("lid skirt", P["r_out"] - D["skirt_ri"], 1.2)
    B.wall_check("alignment lip", P["lip_t"], 1.0)
    B.wall_check("plastic around the insert", (P["post_d"] - P["ins_od"]) / 2, 1.5)
    B.wall_check("insert hole longer than the insert", P["ins_depth"] - P["ins_len"], 0.5)
    B.wall_check("post below the insert hole", D["post_z1"] - P["ins_depth"] - P["floor"], 1.0)
    B.wall_check("boss under the screw head", P["boss_t"] - P["cb_depth"], 1.5)
    B.wall_check("counterbore deeper than the head", P["cb_depth"] - P["head_h"], 0.2)
    B.wall_check("counterbore around the head", (P["cb_d"] - P["head_d"]) / 2, 0.2)
    B.wall_check("thin plate", P["plate_t"], 1.2)
    B.wall_check("between the leg holes", P["sw_leg_short"] - P["sw_leg_hole"], 0.8)
    B.wall_check("plunger under the cap's plunger", P["plunger_d"] / 2 - P["sw_plunger"] / 2, 0.0)
    B.wall_check("switch legs out under the plate (to bend over)", P["sw_leg_l"] - P["plate_t"], 1.5)
    B.wall_check("ribs above the battery", D["post_z1"] - P["rib_h"] - D["bat_z1"], 1.0)
    B.wall_check("ribs beside the switch legs", P["rib_y"] - P["rib_w"] / 2 - (P["sw_leg_long"] / 2 + 0.65), 0.5)
    B.wall_check("lid top", P["top_t"], 1.6)
    B.wall_check("guide tube wall", P["tube_wall"], 1.2)
    B.wall_check("cap wall", P["cap_wall"], 1.2)
    B.wall_check("cap top", P["cap_top"], 1.6)
    B.wall_check("cap stop: 45 deg bearing on the tube", P["flange"] - P["cap_clear"], 0.8)
    B.wall_check("tube edge beside its chamfer", P["tube_wall"] - P["flange"], 0.8)
    B.wall_check("cap flange above the pin tips", D["tube_z0"] - P["flange_t"] - D["pin_z1"], 2.0)
    B.wall_check("LED hole below the rim", D["seam"] - D["led_z"] - P["led_d"] / 2 - 0.1, 1.2)
    B.wall_check("antenna below the lid top", D["top_z0"] - D["ant_z0"] - P["ant_h"], P["ant_margin"])
    B.wall_check("antenna clear of the posts", D["ant_r"] - (abs(P["post_x"]) + P["post_d"] / 2), 2.0)
    B.wall_check("antenna clear of the cap guide", D["ant_r"] - (D["tube_ri"] + P["tube_wall"]), 2.0)
    B.wall_check("shield can above the battery (foam)", P["under_h"] - P["shield_h"], 1.0)
    B.wall_check("U.FL plug above the battery", P["under_h"] - 2.4, 1.0)
    B.wall_check("twist lock: lip thickness", P["lip_t"] + P["lip_in"], 2.0)
    B.wall_check("twist lock: separator", P["sep_t"], 2.5)
    B.wall_check("twist lock: band over the upper channel", P["band_t"], 1.5)
    B.wall_check("twist lock: lug height", P["lug_h"], 2.0)
    B.wall_check("twist lock: lug reach into the lip", D["skirt_ri"] - (D["lip_ri"] + 0.3), 1.8)
    B.wall_check("twist lock: notch clear of the drop slot",
                 math.radians(P["twist"] - D["lug_deg"] - 2 * D["lug_cdeg"]) * D["r_lip"], 1.5)
    B.wall_check("lip clear of the switch plate corner", D["lip_ri"] - math.hypot(
        P["post_x"] - P["post_d"] / 2 - 0.5, P["post_y"] + P["post_d"] / 2 + 0.5), 0.8)
    # lip left standing between neighbouring cut sectors (measured along the lip)
    cuts = sorted(((a % 360, (a % 360) + (b - a), n) for n, a, b in D["lip_cuts"]))
    r_lip = D["r_lip"]
    for (a0, a1, n0), (b0, b1, n1) in zip(cuts, cuts[1:] + [(cuts[0][0] + 360, cuts[0][1] + 360, cuts[0][2])]):
        B.wall_check(f"lip between {n0} and {n1}", math.radians(b0 - a1) * r_lip, 3.0)


def box(x0, x1, y0, y1, z0, z1):
    return B.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * B.Box(x1 - x0, y1 - y0, z1 - z0)


def cyl(r, z0, z1, x=0.0, y=0.0):
    return B.Pos(x, y, (z0 + z1) / 2) * B.Cylinder(r, z1 - z0)


def arc(r_out, r_in, deg, z0, z1, centre=180.0):
    """ring segment of `deg` centred on the angle `centre` (180 = the left wall, -x)"""
    s = B.Cylinder(r_out, z1 - z0, arc_size=deg, align=None)
    if r_in > 0:
        s = s - B.Pos(0, 0, -1) * B.Cylinder(r_in, z1 - z0 + 2, arc_size=deg + 1, align=None)
    return B.Pos(0, 0, z0) * B.Rot(0, 0, centre - deg / 2) * s   # align=None: the pie starts at the axis, z from 0


def flat_cut(z0, z1):
    """everything right of the flat on the USB wall"""
    return box(D["x_flat"], D["r_out"] + 1, -D["r_out"], D["r_out"], z0 - 1, z1 + 1)


def base():
    P = PARAMS
    s = cyl(P["r_out"], 0, D["seam"]) - cyl(D["r_in"], P["floor"], D["seam"] + 1)
    # lip inside the rim (the lid skirt slides over it), thickened inward for the twist-lock paths,
    # 45 deg chamfer under the inward part
    lip = cyl(D["r_in"] + P["lip_t"], D["seam"], D["lip_z1"]) - cyl(D["lip_ri"], D["seam"] - 1, D["lip_z1"] + 1)
    lip = lip + (cyl(D["r_in"] + 0.01, D["seam"] - P["lip_in"], D["seam"]) -
                 B.Pos(0, 0, D["seam"] - P["lip_in"] / 2) * B.Cone(D["r_in"], D["lip_ri"], P["lip_in"]))
    # sectors where the lid's thick flat wall and the antenna pass while the lid turns
    for n, a0, a1 in D["lip_cuts"][:2]:
        lip = lip - arc(P["r_out"] + 1, 0, a1 - a0, D["seam"] - P["lip_in"] - 1, D["lip_z1"] + 1, (a0 + a1) / 2)
    # twist-lock J path per lug (locked at angle a): notch at a down to the separator, upper channel
    # a-twist .. a, drop slot at a-twist, lower channel a-twist .. a
    T = P["twist"]
    h = D["lug_deg"] / 2 + D["lug_cdeg"]
    ri = D["lip_ri"] - 1
    for a in P["lug_ang"]:
        lip = lip - arc(P["r_out"] + 1, ri, 2 * h, D["sep_z1"], D["lip_z1"] + 1, a)            # notch
        lip = lip - arc(P["r_out"] + 1, ri, T + 2 * h, D["sep_z1"], D["up_z1"], a - T / 2)    # upper channel
        lip = lip - arc(P["r_out"] + 1, ri, 2 * h, D["seam"], D["up_z1"], a - T)              # drop slot
        lip = lip - arc(P["r_out"] + 1, ri, T + 2 * h, D["seam"], D["lo_z1"], a - T / 2)      # lower channel
    s = s + lip
    s = s - flat_cut(0, D["seam"] + D["lip_h"])
    # cradle under the USB receptacle (the board's front end rests on it)
    s = s + box(D["usb_x1"] - P["usb_l"], D["x_flat"], -P["usb_w"] / 2 - 1, P["usb_w"] / 2 + 1, P["floor"], D["usb_z0"])
    # switch-plate posts with M3x3x4 heat-set inserts
    for sy in (-1, 1):
        s = s + cyl(P["post_d"] / 2, P["floor"], D["post_z1"], P["post_x"], sy * P["post_y"])
        s = s - cyl(P["ins_d"] / 2, D["post_z1"] - P["ins_depth"], D["post_z1"] + 1, P["post_x"], sy * P["post_y"])
    # pocket in the wall's inner face for the board's corners: with the port flush, the PCB edge sits
    # usb_over behind the flat, so the wall beside the slot is usb_over - 0.2 thick there
    s = s - box(15.0, D["pcb_x1"] + 0.2, -P["pcb_w"] / 2 - 0.3, P["pcb_w"] / 2 + 0.3,
                D["pcb_z0"] - 0.3, D["seam"] + D["lip_h"] + 1)
    # USB U slot, open at the top
    g = P["usb_gap"]
    s = s - box(D["x_flat"] - 4, P["r_out"] + 1, -P["usb_w"] / 2 - g, P["usb_w"] / 2 + g,
                D["usb_z0"], D["seam"] + D["lip_h"] + 1)
    # LED hole, front wall
    s = s - (B.Pos(0, -D["r_in"] - P["wall"] / 2, D["led_z"]) * B.Rot(90, 0, 0) *
             B.Cylinder(P["led_d"] / 2 + 0.1, P["wall"] + 2))
    return s


def switch_plate():
    P = PARAMS
    x0, x1 = P["post_x"] - P["post_d"] / 2 - 0.5, D["hdr_x0"] - 0.3       # over the PCB's back end, short of the header
    yw = P["post_y"] + P["post_d"] / 2 + 0.5
    s = box(x0, x1, -yw, yw, D["post_z1"], D["plate_z1"])
    # thick rectangle only where the screw heads sink in
    bx = P["cb_d"] / 2 + 1.2
    s = s + box(P["post_x"] - bx, P["post_x"] + bx, -yw, yw, D["post_z1"], D["boss_z1"])
    # two ribs underneath, from the posts to the board end
    for sy in (-1, 1):
        y = sy * P["rib_y"]
        s = s + box(P["post_x"] + P["post_d"] / 2 + 0.5, D["pcb_x0"] - 0.2, y - P["rib_w"] / 2, y + P["rib_w"] / 2,
                    D["post_z1"] - P["rib_h"], D["post_z1"])
    # stop under the edge: the board's back edge lands on it when the USB plug pushes it in (0.2 gap)
    s = s + box(D["pcb_x0"] - 1.6, D["pcb_x0"] - 0.2, -P["rib_y"] - P["rib_w"] / 2, P["rib_y"] + P["rib_w"] / 2,
                D["pcb_z0"] + 0.2, D["post_z1"])
    # fence either side of the switch body (x); the legs in their holes locate it in y
    h = P["sw"] / 2 + P["sw_tol"] + 0.1      # body is 6 +-0.2
    for sx in (-1, 1):
        s = s + box(sx * h if sx > 0 else -(h + P["fence_t"]),
                    (h + P["fence_t"]) if sx > 0 else -h,
                    -4, 4, D["plate_z1"], D["plate_z1"] + P["fence_h"])
    for sy in (-1, 1):
        x, y = P["post_x"], sy * P["post_y"]
        s = s - cyl(P["m3_clear"] / 2, D["post_z1"] - 1, D["boss_z1"] + 1, x, y)
        s = s - cyl(P["cb_d"] / 2, D["boss_z1"] - P["cb_depth"], D["boss_z1"] + 1, x, y)
    for x, y in sw_legs():                   # PCB hole 1.0, printed 1.3
        s = s - cyl(P["sw_leg_hole"] / 2, D["post_z1"] - 1, D["plate_z1"] + 1, x, y)
    return s


def lid():
    P = PARAMS
    s = cyl(P["r_out"], D["seam"], D["top_z1"]) - cyl(D["skirt_ri"], D["seam"] - 1, D["top_z0"])
    s = s + (cyl(D["tube_ri"] + P["tube_wall"], D["tube_z0"], D["top_z1"]))
    s = s - cyl(D["tube_ri"], D["tube_z0"] - 1, D["top_z1"] + 1)
    f = P["flange"]   # 45 deg chamfer at the tube's bottom: the cap's cone stops in it
    s = s - B.Pos(0, 0, D["tube_z0"] + (f - 1) / 2) * B.Cone(D["tube_ri"] + f + 1, D["tube_ri"], f + 1)
    # full wall behind the flat (the skirt alone would be too thin there)
    s = s + (cyl(P["r_out"], D["seam"], D["top_z0"]) &
             box(D["x_flat"] - P["wall_flat"], P["r_out"], -P["r_out"], P["r_out"], D["seam"], D["top_z0"]))
    s = s - flat_cut(D["seam"], D["top_z1"])
    # twist-lock lugs on the skirt's inner face, reaching into the base lip's windows
    for a in P["lug_ang"]:
        s = s + arc(D["skirt_ri"] + 0.3, D["lip_ri"] + 0.3, D["lug_deg"], D["lug_z0"], D["lug_z1"], a)
    return s


def turn_check(lid_s, base_s):
    """the lid's way on, every step of the J: down the notches onto the separators, turn right,
    drop through the slots, turn back left to the locked angle"""
    P = PARAMS
    T = P["twist"]
    up = D["lift"] + 0.05
    bad = []
    poses = [(0.0, dz) for dz in (D["lip_h"] + 2.5, (D["lip_h"] + 2.5 + up) / 2, up)]
    poses += [(-T * k / 6, up) for k in range(1, 7)]
    poses += [(-T, up / 2), (-T, 0.0)]
    poses += [(-T + T * k / 6, 0.0) for k in range(1, 6)]
    for ang, dz in poses:
        v = ((B.Pos(0, 0, dz) * B.Rot(0, 0, ang) * lid_s) & base_s).volume
        if v > 0.01:
            bad.append(f"lid at {ang:.1f} deg, {dz:.1f} up x base: {v:.2f} mm3")
    return bad


def cap():
    P = PARAMS
    r = D["cap_r"]
    z0 = D["tube_z0"] - P["flange_t"]
    # 45 deg cone stop, 0.05 off the tube's chamfer at rest (prints top-down without support)
    zc1 = D["tube_z0"] + P["flange"] + P["cap_clear"] - 0.05
    s = cyl(r, z0, D["cap_z1"]) + B.Pos(0, 0, (z0 + zc1) / 2) * B.Cone(r + zc1 - z0, r, zc1 - z0)
    s = s - cyl(r - P["cap_wall"], z0 - 1, D["cap_z1"] - P["cap_top"])
    s = s + cyl(P["plunger_d"] / 2, D["sw_top"], D["cap_z1"] - P["cap_top"] + 0.1)
    return s


# ---------------------------------------------------------------- bought parts (for the view only)
def battery():
    P = PARAMS
    y0 = D["bat_y0"]
    return (box(-P["bat_w"] / 2, P["bat_w"] / 2, y0, y0 + P["bat_l"], P["floor"], D["bat_z1"]) +
            box(-P["bat_w"] / 2 + 2, P["bat_w"] / 2 - 2, y0 + P["bat_l"], y0 + P["bat_l"] + P["pcm_l"],
                P["floor"] + 1, D["bat_z1"] - 1))


def pin_xy():
    P = PARAMS
    for i in range(P["pins"]):
        x = D["pcb_xc"] + (i - (P["pins"] - 1) / 2) * P["pin_pitch"]
        for sy in (-1, 1):
            yield x, sy * P["pin_rows"] / 2


def xiao():
    """upside down: shield can below the PCB, header plastic + pins above"""
    P = PARAMS
    w = P["pcb_w"] / 2
    s = box(D["pcb_x0"], D["pcb_x1"], -w, w, D["pcb_z0"], D["pcb_z1"])
    s = s + box(D["pcb_x0"] + 2.5, D["pcb_x0"] + 12.5, -5.5, 5.5, D["pcb_z0"] - P["shield_h"], D["pcb_z0"])
    half = P["pins"] * P["pin_pitch"] / 2
    for sy in (-1, 1):
        s = s + box(D["pcb_xc"] - half, D["pcb_xc"] + half, sy * P["pin_rows"] / 2 - 1.25,
                    sy * P["pin_rows"] / 2 + 1.25, D["pcb_z1"], D["hdr_z1"])
    for x, y in pin_xy():
        s = s + box(x - 0.32, x + 0.32, y - 0.32, y + 0.32, D["hdr_z1"], D["pin_z1"])
    return s


def antenna():
    return arc(D["skirt_ri"], D["ant_r"], D["ant_deg"], D["ant_z0"], D["ant_z0"] + PARAMS["ant_h"])


def foam():
    """double-sided foam tape between the battery and the shield can (clear of the U.FL plug)"""
    return box(D["pcb_x0"] + 4.0, D["pcb_x0"] + 11.0, -3, 3, D["bat_z1"], D["pcb_z0"] - PARAMS["shield_h"])


def usb():
    P = PARAMS
    return box(D["usb_x1"] - P["usb_l"], D["usb_x1"], -P["usb_w"] / 2, P["usb_w"] / 2, D["usb_z0"], D["pcb_z0"])


def plug():
    zc = D["usb_z0"] + PARAMS["usb_h"] / 2
    x = D["usb_x1"]
    return (box(x - 6.5, x, -4.15, 4.15, zc - 1.25, zc + 1.25) +
            box(x, x + 18, -6.0, 6.0, zc - 3.25, zc + 3.25) + (B.Pos(x + 26, 0, zc) * B.Rot(0, 90, 0) * B.Cylinder(2.0, 16)))


def sw_legs():
    """turned so the 6.5 pitch runs front-back (y): the two legs on one side, 4.5 apart, are a
    switched pair, and both front legs (y -) are the far side from the board's rib"""
    P = PARAMS
    for sx in (-1, 1):
        for sy in (-1, 1):
            yield sx * P["sw_leg_short"] / 2, sy * P["sw_leg_long"] / 2


def switch():
    P = PARAMS
    h = P["sw"] / 2
    z = D["plate_z1"]
    q = P["sw_plunger"] / 2
    s = box(-h, h, -h, h, z, z + P["sw_body"]) + cyl(q, z + P["sw_body"], D["sw_top"])
    w = P["sw_leg_w"] / 2
    for x, y in sw_legs():
        s = s + box(x - w, x + w, y - 0.15, y + 0.15, z - P["sw_leg_l"], z)
    return s


def led():
    """rim against the wall's inner face (the flat-wall approximation of the curved face), body out
    through the hole, round dome on the end"""
    P = PARAMS
    y_in = -D["r_in"] + 0.15                 # the curved face is 0.15 further in at the hole's edge
    ft, r = P["led_flange_t"], P["led_d"] / 2
    body = P["led_l"] - ft - r               # straight part between the rim and the dome
    s = B.Pos(0, y_in + ft / 2, D["led_z"]) * B.Rot(90, 0, 0) * B.Cylinder(P["led_flange"] / 2, ft)
    s = s + B.Pos(0, y_in - body / 2, D["led_z"]) * B.Rot(90, 0, 0) * B.Cylinder(r, body)
    s = s + B.Pos(0, y_in - body, D["led_z"]) * B.Sphere(r)
    return s


def screws():
    P = PARAMS
    s = None
    z_head = D["boss_z1"] - P["cb_depth"]
    for sy in (-1, 1):
        x, y = P["post_x"], sy * P["post_y"]
        part = cyl(1.5, z_head - 6, z_head, x, y) + cyl(P["head_d"] / 2, z_head, z_head + P["head_h"], x, y)
        s = part if s is None else s + part
    return s


def inserts():
    P = PARAMS
    s = None
    for sy in (-1, 1):
        x, y = P["post_x"], sy * P["post_y"]
        part = cyl(P["ins_od"] / 2, D["post_z1"] - P["ins_len"], D["post_z1"], x, y) - cyl(1.5, D["post_z1"] - 5, D["post_z1"] + 1, x, y)
        s = part if s is None else s + part
    return s


# name -> (builder, label, group, colour, printed, explode (mm))
PARTS = {
    "base":    (base, "ฐาน (ถ้วย)", "พิมพ์", "#5f86b8", True, (0, 0, 0)),
    "plate":   (switch_plate, "แผ่นยึดสวิตช์", "พิมพ์", "#d27a4f", True, (0, 0, 26)),
    "lid":     (lid, "ฝา", "พิมพ์", "#e9e6df", True, (0, 0, 56)),
    "cap":     (cap, "ปุ่มกด", "พิมพ์", "#e8b923", True, (0, 0, 74)),
    "battery": (battery, "แบต LiPo 603040", "ของซื้อ", "#7a68c9", False, (-38, 0, 0)),
    "antenna": (antenna, "เสาอากาศแผ่น 38×18 (โค้งตามฝา)", "ของซื้อ", "#b8862e", False, (-26, 0, 56)),
    "foam":    (foam, "เทปโฟมสองหน้า ~2 มม. (ใต้ shield)", "ของซื้อ", "#f0f0ea", False, (0, 0, 6)),
    "xiao":    (xiao, "XIAO (กลับหัว ขา pin ชี้ขึ้น)", "ของซื้อ", "#2b2d33", False, (0, 0, 14)),
    "usb":     (usb, "USB-C บนบอร์ด", "ของซื้อ", "#c7ccd4", False, (0, 0, 14)),
    "switch":  (switch, "tact switch 6×6×4.6", "ของซื้อ", "#3a3d44", False, (0, 0, 36)),
    "led":     (led, "LED 5 มม. (หัวยื่นออกนอกผนัง)", "ของซื้อ", "#e0453a", False, (0, -14, 0)),
    "inserts": (inserts, "heat-set insert M3×3×4 ×2", "ของซื้อ", "#c9a24f", False, (0, 0, 10)),
    "screws":  (screws, "สกรู M3x6 หัวกลม ISO 7380 ×2", "ของซื้อ", "#9aa0a8", False, (0, 0, 42)),
    "plug":    (plug, "สาย USB-C (เสียบอยู่)", "ของซื้อ", "#444850", False, (30, 0, 14)),
}


def check(shapes):
    """pairs that must not overlap (printed vs everything at rest)"""
    bad = []
    names = list(shapes)
    allowed = {frozenset(p) for p in [("xiao", "usb"), ("lid", "antenna"), ("plate", "screws"), ("base", "screws"),
                                       ("base", "led"), ("switch", "plate"), ("usb", "plug"),
                                       ("base", "inserts"), ("screws", "inserts")]}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if frozenset((a, b)) in allowed:
                continue
            v = (shapes[a] & shapes[b]).volume
            if v > 0.01:
                bad.append(f"{a} x {b}: {v:.2f} mm3")
    return bad


def main():
    checks()
    out = os.path.join(HERE, "out")
    os.makedirs(out, exist_ok=True)
    shapes = {n: spec[0]() for n, spec in PARTS.items()}
    for n, s in shapes.items():
        path = os.path.join(out, n + ".stl")
        if PARTS[n][4]:
            B.export_verified(s, path, n)
        else:
            B.export_stl(s, path, tolerance=0.02, angular_tolerance=0.2)
    for n in ("base", "plate", "lid", "cap"):
        print(f"  {n}: {B.solid_count(shapes[n])} solid(s)")
    bad = check(shapes) + turn_check(shapes["lid"], shapes["base"])
    print("button: " + ("CLEAN" if not bad else "CLASH\n  " + "\n  ".join(bad)))
    print(f"  size: OD {2 * PARAMS['r_out']:.0f} mm, height {D['cap_z1']:.1f} mm (cap top), seam z {D['seam']:.2f}, "
          f"pin tips z {D['pin_z1']:.2f}")
    if os.path.exists(os.path.join(HERE, "bake_hnt.py")):     # our own viewer, not in the repository
        from bake_hnt import bake
        bake(out, PARTS)


if __name__ == "__main__":
    main()
