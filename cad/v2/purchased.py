"""Bought and on-hand parts for the rebuild: the only place their sizes are typed.

Every part file imports from here. Sources and trust level per value are in
hardware/DIMENSIONS.md; values marked EST are to be measured on arrival.
"""

# iFlight XING-E Pro 2207 1800KV (FPVTHAI drawing)
MOTOR = {
    "bell_d": 26.9,        # rotating bell, +-0.05 (drawing)
    "bell_len": 13.9,      # rotating part length (drawing)
    "body_h": 19.6,        # base face to bell top, +-0.2 (drawing)
    "base_d": 28.5,        # stationary base, "Motor Dimension 28.5x19.7mm" (FPVTHAI spec list)
    "shaft_len": 13.5,     # M5 prop shaft above the bell top (drawing)
    "thread_len": 9.0,     # threaded part at the shaft's outer end (drawing)
    "mount_r_circle": 8.0,     # drawing: 4x M3 on a 16 circle
    "mount_r_square": 11.314,  # spec text: 16x16 square (half diagonal)
    "base_clear_d": 10.0,  # clearance under the base face for the shaft end / circlip, EST
}

ROUND = {"d_min": 15.7, "d_max": 17.0, "len": 65.0, "mass_max": 0.012,
         "band_from_end": 21.0, "band_len": 12.0}   # Ø17 band 12 wide, 21 from one end (user measured 2026-12-21); body Ø15.7

M3 = {"clear": 3.4, "head_d": 5.5, "cbore": 6.2, "nut_af": 5.5}
M4 = {"clear": 4.4, "nut_af": 7.0, "nut_h": 3.2}
M5 = {"clear": 5.5, "nut_af": 8.0, "nut_h": 5.0, "washer_t": 1.0}
INSERT_M3x3x4 = {"hole": 4.0, "depth": 3.5}   # project standard: whole-number shop parts
INSERT_M3x6x5 = {"hole": 4.0, "depth": 6.0}
BEARING_624 = {"id": 4.0, "od": 13.0, "w": 5.0}  # pivot of the spring arm (Zonemaker 624-2RS)

# --- Turret parts, 2026-12-21 (hardware/DIMENSIONS.md) ---
NEMA17_PANCAKE = {"flange": 40.0, "bolt_sq": 31.0, "boss_d": 22.0, "boss_h": 2.5, "shaft_d": 5.0,
                  "body_len": 25.0}   # Teco DSH40EX24A, measured 2026-12-22: block 40x40x25, round boss 2.5 thick (boss Ø22 from the maker drawing)
BEARING_608 = {"id": 8.0, "od": 22.0, "w": 7.0}      # tilt hinge (Zonemaker A275)
BEARING_6804 = {"id": 20.0, "od": 32.0, "w": 7.0}    # pan cycloidal
BEARING_6806 = {"id": 30.0, "od": 42.0, "w": 7.0}    # pan cycloidal, hollow bore
SHAFT_8 = {"d": 8.0, "len": 100.0}                   # Zonemaker R009, tolerance class not stated
DOWEL_4 = {"d": 4.0, "len_ring": 20.0, "len_out": 16.0}  # measure the real diameter
PE_LINE = {"d": 0.45, "break_n": 355.0}              # SUMO SOBA PE 7.0
CAPSTAN = {"sleeve_d": 8.0, "arc_r": 60.0, "preload_n": 20.0}  # design D5b; ratio 14.25 at the line centre
PSU_LRS150 = {"l": 159.0, "w": 97.0, "h": 30.0,      # Mean Well drawing, Case 241A, tol +-1
              "bottom_m3_x": (24.0, 102.0), "bottom_m3_y": 32.0, "bottom_screw_max": 3.0,
              "side_m3_x": (22.0, 139.0, 139.0), "side_screw_max": 5.0, "term_pitch": 9.5}
# Mean Well LRS-150 drawing, case 241A, top view with the terminals on the left: bottom M3 holes at 24 and 102 from the
# terminal end, both 32 from the LED edge; terminal pins 1..7 from the edge away from the LED (pitch 9.5), pin 1 centre
# 16 from that edge (read off the drawing at its scale, +-1). Pins 1 AC/L, 2 AC/N, 3 FG, 4-5 -V, 6-7 +V.
PSU_LRS150["pin1_from_top"] = 16.0
PSU_LRS150["term_depth"] = 12.0        # terminal block from the end face (drawing: screws at 4.5 + barrier), EST +-2
AC_INLET = {"body_w": 50.0, "body_h": 30.0, "depth": 40.0}  # EST envelope: measure the AC-01
SOLENOID_JF0826B = {"frame": (26.0, 25.0, 22.0), "plunger_d": 7.4, "len": 57.0, "stroke": 10.0}
SWITCH_SS = {"body": (19.8, 6.4, 10.2)}               # Omron SS family clone; measure holes
XIAO_S3 = {"pcb": (21.0, 17.8)}
STEPSTICK = {"pcb": (15.24, 20.32), "row_gap": 12.7}

# --- Full CAD draft, 2026-12-21 (cad/v2/layout.py) ---
BEARING_6812 = {"id": 60.0, "od": 78.0, "w": 10.0}   # pan main bearing (user's call 2026-12-21), ISO 15
BEARING_6804["inner_od"] = 24.5   # inner-ring shoulder Ø, typical for 6804 (shoulders must stay inside it)
BEARING_6806["inner_od"] = 34.5
BEARING_6812["inner_od"] = 64.5
BEARING_6812["outer_id"] = 73.0
BEARING_6806["outer_id"] = 38.0
BEARING_6804["outer_id"] = 28.5
BEARING_608["outer_id"] = 19.0
DOWEL_4["len"] = 16.0          # ring and output pins both Ø4 x 16 in the draft (4x20 no longer needed)
MG90S = {"body": (22.8, 12.2, 22.7), "ear_span": 32.2, "ear_t": 2.5, "ear_z": 12.26, "horn_z": 35.0,
         "spline_off": 6.0}   # measured on the first build (cad/pusher.py)
ESC_4IN1 = {"board": (42.0, 42.0, 8.0), "holes": 30.5}   # EST: measure the SpeedyBee board
# Mounted turned round (user, 2026-12-22): energised, the plunger is drawn in, so the plunger end with the spring pulls in 10 mm and
# the other end (hex nut + acorn nut on the rear plate) pushes out 10 mm. That push end faces the round. Photo sizes at rest:
SOLENOID_JF0826B["plunger_out"] = 5.0    # push end (nut + acorn) beyond its plate at rest; this end faces the round
SOLENOID_JF0826B["push_d"] = 8.1         # envelope of the push end: M4 hex nut across corners (acorn Ø7)
SOLENOID_JF0826B["pull_out"] = 18.0      # spring end (plunger, spring, washer, eye) beyond its plate at rest; points away from the round
SOLENOID_JF0826B["pull_d"] = 13.0        # envelope of the spring end: washer / spring
# Leads (2 black, about 150-190 mm) leave the coil through one of the two open 26 x 25 faces of the frame (z faces here), 6-10 mm
# from the nut (push end) plate; coil Ø19 so |y| < 9.5. Read from the Arduitronics photos 2026-12-22. Range used in CAD: x 1.5-12 from
# that plate, |y| < 9.5, 10 mm of free room off that face. Mount with that face UP, under a strap with an opening there.
SOLENOID_JF0826B["lead_exit"] = {"x_from_push_plate": (1.5, 12.0), "y": 9.5, "room": 10.0, "od": 1.8}
MINI560 = {"board": (20.0, 15.0, 5.0)}  # EST
MP1584 = {"board": (22.0, 17.0, 4.0)}
XY_MOS = {"board": (34.0, 17.0, 10.0)}
NEMA17_PANCAKE["shaft_len"] = 20.5       # measured 2026-12-22; read either from the block face or from the boss top, so the
NEMA17_PANCAKE["shaft_len_max"] = 20.5 + 2.5   # CAD takes both: tip 20.5..23.0 from the block face
NEMA17_PANCAKE["flat_len"] = 6.0         # measured: D-flat runs 6 mm back from the shaft tip
NEMA17_PANCAKE["screw_depth"] = 4.5      # M3 thread depth in the block (maker drawing DSH40EX-AB)
NEMA17_PANCAKE["lead_od"] = 1.2          # UL1061 AWG24 leads (maker drawing), 4 out of the rear face: white, red, blue, yellow
MOTOR_SCREW_M3_LEN = 15.0                # M3 x 15 socket head: 4 mm into the 4.5 deep block threads
SILICONE_18AWG_OD = 2.3                  # EST, measure
TILT_BUNDLE_OD = 6.0                     # 2 x 20 AWG + 5 x 24 AWG bundle, EST
M5_AXLE = {"d": 5.0, "len": 80.0}        # drum axle, ISO 4014 M5 x 80 hex bolt

# masses (kg) for the cradle balance; EST = guess until weighed
MASS = {"motor_2207": 0.0338, "nema17_pancake": 0.14, "esc": 0.015, "solenoid": 0.035, "mg90s": 0.0134,
        "round": ROUND["mass_max"], "b608": 0.012, "b6806": 0.020, "b6804": 0.011, "b6812": 0.06,
        "b624": 0.003, "psu": 0.42, "shaft8_per_mm": 0.000395, "m5_axle": 0.013}
PLA_DENSITY = 1.24e-6      # kg/mm^3
PLA_FILL = 0.6             # EST: 3 walls + 15 % infill, fraction of solid

# --- Rev D2 (design D11), 2026-12-21 ---
ROD_6 = {"d": 6.0}                                   # Ø6 hardened linear rod (3D-printer stock), cut to length
LM6UU = {"id": 6.0, "od": 12.0, "len": 19.0}         # standard LM6UU linear bushing (JIS series)
SPRING_6 = {"id": 6.5, "od": 9.5, "k": 0.5, "free_len": 42.0, "solid_len": 10.0}  # 20 N preload at 22 mm   # EST: pick a Thai-shop spring
WIRE = {"pan_bundle": {"power 20AWG": (2, 1.9), "signal 24AWG": (8, 1.2)},          # OD EST (silicone)
        "tilt_bundle": {"power 20AWG": (2, 1.9), "signal 24AWG": (3, 1.2)}}
# pan: 12V, GND | DShot x2, solenoid low side, tilt stepper x4, tilt switch (GND shared)
# tilt trunnion: 12V, GND | DShot x2, solenoid low side
MASS.update({"lm6uu": 0.008, "rod6_per_mm": 0.000222, "spring": 0.002, "hub_tyre": 0.012})  # EST
COUNTERWEIGHT = {"d": 30.0, "len": 35.0, "density": 7.85e-6}   # steel round bar Ø30 x 35 (cut at a Thai metal shop), 0.19 kg

# --- Rig v38 (2026-12-22): wheel gap set by one bidirectional lead screw, no springs or bushings ---
LEADSCREW_T8_LR = {"d": 8.0, "pitch": 2.0, "len": 100.0}   # T8x2 single-start, RH half + LH half; EST: find a Thai listing
NUT_T8 = {"body_d": 10.2, "len": 15.0, "flange_d": 22.0, "flange_t": 3.5, "pcd": 16.0, "hole": 3.5}  # brass flange nut, RH + LH; EST (common listing size), measure
COLLAR_8 = {"id": 8.0, "od": 16.0, "w": 8.0}               # shaft collar with set screw; EST, measure
GAP_GAUGE_D = 13.5                                         # drill-bit shank used to set the tyre gap


# --- Rev D3 (design D12), 2026-12-22 ---
NEMA17_PANCAKE["flat_depth"] = 0.5       # EST: D-flat depth on the Ø5 shaft
SET_SCREW_M3 = {"len": 4.0, "key": 1.5}  # M3 x 4 cup-point set screw (ISO 4029), 1.5 mm hex key
RIBBON_SLEEVE_T = 0.3                    # EST: heat-shrink / kapton wrap per side around the flat pan ribbon
