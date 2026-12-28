"""Harness plan (design D13d, task 7.12): every wire run as straight segments along the surfaces it is tied to,
built from the CAD datums. World frame, pan 0, tilt at its default (barrel runs do not change with tilt: the tilt
joint only twists the bundle inside the left stub; the pan joint is the ribbon's U-loop in its channel).

Cut length = path + joint allowance + END_ALLOW at each cut end (strip, crimp, strain relief). A bought lead (the
steppers' 300 mm) is checked instead: its path to the first connector + one END_ALLOW must leave >= 30 mm spare.
Runs: `python harness.py` prints the table and writes hardware/HARNESS.md.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as LAY  # noqa: E402
import base as BS  # noqa: E402
import carriage as CA  # noqa: E402
import barrel as BR  # noqa: E402
from purchased import ESC_4IN1  # noqa: E402

B = BS.B
L = LAY.derive()
END_ALLOW = 25.0
STEPPER_LEAD = 300.0         # Teco DSH40EX24A leads (maker drawing: 305 min; the user's pair: 300)
TWIST_ALLOW = 10.0           # tilt: twist only, over the stub length
Z_RUN = BS.Z_DECK0 - 6.0     # base runs ride under the deck in the tie anchors
ZB = CA.ZB1 + 2.0            # carriage runs in the bed strip
ZT = L["z_trunnion"]


def length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def runs():
    motor_bottom = L["z_deck"] + L["red_motor_bottom"]
    tx, ty = BS.BOARDS["tmc_pan"][:2]
    ttx, tty = BS.BOARDS["tmc_tilt"][:2]
    xx, xy = BS.BOARDS["xiao"][:2]
    mx, my = BS.BOARDS["mosfet"][:2]
    zt = BS.Z_FLOOR + BS.TRAY_T + 12.0                              # header pins on the tray boards
    win = BS.SEAM                                                   # through the seam window
    rbx, rby = BS.ribbon_xy(L["chan_in_r"] + L["ribbon_t"] / 2)
    rc = (-120.0, -40.0, zt)                                        # tray end of the ribbon (10-pin connector)
    sx, sy = BS.switch_xy()
    cx0, cx1, cy0, cy1, ch = CA.CONN_BOX
    box = ((cx0 + cx1) / 2, (cy0 + cy1) / 2, CA.ZB1 + 6.0)          # carriage connector, in the connector box
    tabx, taby = CA.ribbon_xy(CA.TAB_R[0])
    can_y = -L["cheek_y"][1] - CA.CAN_DEPTH + 4.0
    chute_x = sum(CA.SLOT_R_X) / 2
    slot_z = sum(CA.SLOT_Z) / 2
    esc = (0.0, (BR.ESC_Y[0] + BR.ESC_Y[1]) / 2, ZT)                 # ESC pads, barrel at default tilt (on the axis)
    stub_end = (0.0, BR.STUB_Y1, ZT)
    clamp = (0.0, L["cheek_y"][1] + 3.0, ZT - 38.0)
    psu_dc = (BS.PSU_X[0] + 4.5, BS.pin_y(6), L["psu_top"] - 3.0)
    psu_ac = (BS.PSU_X[0] + 4.5, BS.pin_y(2), L["psu_top"] - 3.0)
    inlet = (BS.X_REAR + 40.0, BS.INLET_Y, BS.INLET_Z)
    r = []
    r.append(dict(name="pan stepper", wires="4 x AWG24 (bought lead)", lead=STEPPER_LEAD,
                  frm="pan stepper rear face", to="TMC2209 pan (tray, row A)",
                  path=[(0, 0, motor_bottom), (0, 0, motor_bottom - 4), (0, -26, motor_bottom - 4), (0, -26, Z_RUN),
                        (-30, -30, Z_RUN), (-65, -30, Z_RUN), (win, -30, Z_RUN), (tx + 12, ty, zt), (tx, ty, zt)],
                  via="out of the rear face, up beside the motor, under the deck (anchors y -30), window, row A"))
    r.append(dict(name="pan ribbon, base tail", wires="10-way ribbon 2.5 x 14", allow=0.0,
                  frm="deck slot (ribbon clamp)", to="tray connector (10-pin)",
                  path=[(rbx, rby, BS.Z_DECK0), (rbx, rby, Z_RUN), (-30, -30, Z_RUN), (-65, -30, Z_RUN), (win, -30, Z_RUN),
                        (rc[0] + 15, rc[1], zt), rc],
                  via="down through the deck, with the stepper run under the deck, window, tray"))
    r.append(dict(name="pan ribbon, channel", wires="10-way ribbon 2.5 x 14", allow=0.0, fixed=L["ribbon_len"],
                  frm="deck clamp", to="skirt tab", path=[], via="U-loop in the channel r %.0f..%.0f (D12b)" %
                  (L["chan_in_r"], L["chan_out_r"])))
    r.append(dict(name="pan ribbon, carriage tail", wires="10-way ribbon 2.5 x 14", allow=0.0,
                  frm="skirt tab", to="connector box (bed)",
                  path=[(tabx, taby, CA.SK_Z[0] + 2), (tabx, taby, CA.ZB1), box], via="up through the bed slot"))
    r.append(dict(name="pan switch", wires="2 x AWG26", allow=0.0, frm="pan switch (deck)", to="XIAO (tray, row B)",
                  path=[(sx, sy, L["z_deck"] + BS.SWITCH_POST_H), (sx, sy, Z_RUN), (25, -55, Z_RUN), (-30, -60, Z_RUN),
                        (-65, -60, Z_RUN), (win, -60, Z_RUN), (xx + 12, xy, zt), (xx, xy, zt)],
                  via="down the post and the deck, anchors y -55/-60, window"))
    r.append(dict(name="12 V to the tray", wires="2 x AWG18", allow=0.0, frm="PSU +V / -V (pins 4-7)", to="tray power rail",
                  path=[psu_dc, (BS.TRAY_X[1] - 2, psu_dc[1], zt - 6), (tx + 8, psu_dc[1], zt - 6)],
                  via="straight across into the bay (D13a)"))
    r.append(dict(name="mains", wires="L, N, PE: 0.75 mm2 VSF", allow=0.0, frm="AC inlet (fused)", to="PSU pins 1-3",
                  path=[inlet, (BS.SEAM, psu_ac[1], psu_ac[2]), psu_ac], via="inside the mains hood"))
    r.append(dict(name="tilt stepper", wires="4 x AWG24 (bought lead)", lead=STEPPER_LEAD,
                  frm="tilt stepper rear face", to="connector box (bed)",
                  path=[(0, -L["cheek_y"][1] - 25.0, ZT), (0, can_y, ZT), (chute_x, can_y, ZT - CA.CAN_IN + 2),
                        (chute_x, -L["cheek_y"][1] - 3.0, ZT - CA.CAN_IN - 2), (chute_x, -L["cheek_y"][1] - 3.0, slot_z),
                        (chute_x, -L["cheek_y"][0] + CA.FOOT_W, slot_z), (20, -55, ZB), (box[0], box[1], ZB), box],
                  via="can, chute down the right cheek, cheek slot, bed strip"))
    r.append(dict(name="tilt switch", wires="2 x AWG26", allow=0.0, frm="tilt switch (post)", to="connector box",
                  path=[CA.tilt_switch_pose()[:1] + (0.0,) + CA.tilt_switch_pose()[1:2], (33, -26, ZB + 20), (33, -26, ZB),
                        (33, -42, ZB), box], via="down the post's -y face, strip"))
    r.append(dict(name="barrel bundle", wires="12 V, GND AWG20 + DShot x2, solenoid low AWG24", allow=TWIST_ALLOW,
                  frm="connector box", to="ESC box (ESC pads, solenoid)",
                  path=[box, (8, box[1], ZB), (8, 55, ZB), (0, 55, ZB), (0, L["cheek_y"][0] - 2, slot_z),
                        (0, L["cheek_y"][1] + 3, slot_z), clamp, (0, BR.STUB_Y1 + 3, ZT - 10), stub_end, esc],
                  via="bed strip, left cheek slot, under the left cover to the clamp, through the stub (twist)"))
    r.append(dict(name="solenoid", wires="2 x AWG20", allow=0.0, frm="ESC box", to="JF-0826B",
                  path=[esc, (0, L["wall_y"] - 4, ZT), (-10, 0, ZT + 10)], via="inside the receiver"))
    return r


def table():
    rows = []
    for r in runs():
        p = r.get("fixed", length(r["path"]))
        if "lead" in r:
            need = p + END_ALLOW
            rows.append((r["name"], r["wires"], r["frm"], r["to"], r["via"], p, "lead %.0f, spare %.0f" % (r["lead"], r["lead"] - need),
                         r["lead"] - need))
        else:
            cut = p + r["allow"] + (0.0 if "fixed" in r else 2 * END_ALLOW)
            rows.append((r["name"], r["wires"], r["frm"], r["to"], r["via"], p, "cut %.0f" % (5 * math.ceil(cut / 5)), None))
    return rows


def checks():
    for name, *_, spare in table():
        if spare is not None:
            B.wall_check("%s lead spare (mm)" % name, spare, 30.0)
    print("harness: OK")


def write_md(path):
    rows = table()
    out = ["# Harness (generated by `cad/v2/harness.py`, layout %s)" % LAY.REVISION, "",
           "Cut length = CAD path + joint allowance + %.0f mm at each cut end. Steppers keep their %.0f mm leads; the "
           "spare is folded once and zip-tied: pan stepper at the last deck anchor before the window, tilt stepper inside the "
           "connector box. Pan joint = the ribbon's U-loop (its channel length is fixed by "
           "D12b); tilt joint = twist inside the left stub (+%.0f mm)." % (END_ALLOW, STEPPER_LEAD, TWIST_ALLOW), "",
           "| Run | Wires | From | To | Route | Path mm | Length |", "|---|---|---|---|---|---|---|"]
    for name, wires, frm, to, via, p, ln, _ in rows:
        out.append("| %s | %s | %s | %s | %s | %.0f | %s |" % (name, wires, frm, to, via, p, ln))
    out += ["", "Pan ribbon total: base tail + channel + carriage tail + 2 x %.0f." % END_ALLOW,
            "Motor phase leads (2207, ESC to motors, inside the barrel): measure the bought motors' leads.", ""]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))
    print("harness table: %s" % path)


if __name__ == "__main__":
    for row in table():
        print("%-26s path %5.0f  %s" % (row[0], row[5], row[6]))
    checks()
    write_md(os.path.join(HERE, "..", "..", "hardware", "HARNESS.md"))
