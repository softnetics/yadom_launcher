"""Bought parts as simple solids for the assembly check and the viewer. Sizes only from purchased.py.
Each builder returns the part in its own frame (documented per function)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B  # noqa: E402
from purchased import (NEMA17_PANCAKE, PSU_LRS150, AC_INLET, SOLENOID_JF0826B, MG90S, ESC_4IN1,  # noqa: E402
                       SWITCH_SS, XIAO_S3, STEPSTICK, MINI560, MP1584, XY_MOS, ROUND, DOWEL_4)

MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)


def bearing(b):
    """Ring, axis z, bottom face at z = 0."""
    return B.Cylinder(b["od"] / 2, b["w"], align=MIN) - B.Cylinder(b["id"] / 2, b["w"] + 1, align=MIN)


def pin(length=DOWEL_4["len"], d=DOWEL_4["d"]):
    """Axis z, from z = 0."""
    return B.Cylinder(d / 2, length, align=MIN)


def nema17_pancake(shaft_r=None):
    """Flange face at z = 0, body toward -z, boss + shaft toward +z. shaft_r: draw the shaft thinner (the
    D-flat side of a direct-drive reducer, so the fixed stator's shaft never meets the turning D bore)."""
    f = NEMA17_PANCAKE["flange"]
    body = B.Pos(0, 0, -NEMA17_PANCAKE["body_len"] / 2) * B.Box(f, f, NEMA17_PANCAKE["body_len"])
    body = B.safe_fillet(body, B.vertical_edges(body), 4.0)
    body += B.Cylinder(NEMA17_PANCAKE["boss_d"] / 2, NEMA17_PANCAKE["boss_h"], align=MIN)
    body += B.Cylinder(shaft_r or NEMA17_PANCAKE["shaft_d"] / 2, NEMA17_PANCAKE["shaft_len_max"], align=MIN)
    return body


def psu():
    """Corner (0, 0, 0), long axis along +y, terminal end at y = l."""
    return B.Pos(PSU_LRS150["w"] / 2, PSU_LRS150["l"] / 2, PSU_LRS150["h"] / 2) * \
        B.Box(PSU_LRS150["w"], PSU_LRS150["l"], PSU_LRS150["h"])


def ac_inlet():
    """Panel face at x = 0, body toward +x, centred on y, z."""
    return B.Pos(AC_INLET["depth"] / 2, 0, 0) * B.Box(AC_INLET["depth"], AC_INLET["body_h"], AC_INLET["body_w"])


def solenoid():
    """Frame front face at x = 0, frame toward -x, axis x, at rest. Push end (nut) toward +x, spring end toward -x."""
    sj = SOLENOID_JF0826B
    fx, fy, fz = sj["frame"]
    s = B.Pos(-fx / 2, 0, 0) * B.Box(fx, fy, fz)
    s += B.Rot(0, 90, 0) * B.Cylinder(sj["push_d"] / 2, sj["plunger_out"], align=MIN)
    s += B.Pos(-fx, 0, 0) * B.Rot(0, -90, 0) * B.Cylinder(sj["pull_d"] / 2, sj["pull_out"], align=MIN)
    return s


def mg90s():
    """Body bottom at z = 0, output spline at (spline_off from one end) on top."""
    bx, by, bz = MG90S["body"]
    s = B.Pos(0, 0, bz / 2) * B.Box(bx, by, bz)
    s += B.Pos(0, 0, MG90S["ear_z"] + MG90S["ear_t"] / 2) * B.Box(MG90S["ear_span"], by, MG90S["ear_t"])
    s += B.Pos(-bx / 2 + MG90S["spline_off"], 0, bz) * B.Cylinder(3.0, MG90S["horn_z"] - bz, align=MIN)
    return s


def board(size, z_parts=0.0):
    """PCB lying flat, bottom at z = 0, centred."""
    x, y, h = size if len(size) == 3 else (*size, 1.6)
    return B.Pos(0, 0, (h + z_parts) / 2) * B.Box(x, y, h + z_parts)


def esc():
    return board(ESC_4IN1["board"])


def switch():
    """Body centred on x (length along x), base on z = 0, roller side at +z: lever up to +6."""
    bx, by, bz = SWITCH_SS["body"]
    s = B.Pos(0, 0, bz / 2) * B.Box(bx, by, bz)
    s += B.Pos(bx / 2 - 3, 0, bz + 3) * B.Rot(90, 0, 0) * B.Cylinder(2.4, 4.0)
    return s


def round_():
    """Yadom along +x from x = 0, Ø max."""
    return B.Rot(0, 90, 0) * B.Cylinder(ROUND["d_max"] / 2, ROUND["len"], align=MIN)


def xiao():
    return board((*XIAO_S3["pcb"], 3.5))


def stepstick():
    return board((*STEPSTICK["pcb"], 1.6), z_parts=11.0)   # heatsink EST


def buck5():
    return board(MINI560["board"])


def buck6():
    return board(MP1584["board"])


def mosfet():
    return board(XY_MOS["board"])
