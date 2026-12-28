"""TILT_DRIVE (design D12a, task 6.11): the same direct-drive cycloidal, its ring housing bolted to the
right CARRIAGE cheek (inner face); the output hub is the BARREL's right trunnion. The tilt stepper sits
outside the cheek on the reducer axis. The tilt wires cross at the left trunnion (D12c), not here.

Parts are built in the reducer frame (cycloidal.py) and placed by layout.tilt_reducer_to_carriage.
group() splits them by what they move with: fixed (carriage), output (tilt angle), ecc (eccentric angle).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cycloidal as C  # noqa: E402
import dummies as D  # noqa: E402
import layout as LAY  # noqa: E402
from purchased import BEARING_6812, BEARING_6806, BEARING_6804  # noqa: E402

B = C.B
L = LAY.derive()
COMPONENT = "TILT_DRIVE"


def group(ecc_deg=0.0, out_deg=None):
    """Parts in the reducer frame. ecc_deg: eccentric angle relative to the ring; out_deg defaults to
    the output angle that goes with it (-ecc / 15)."""
    out = C.output_angle(ecc_deg) if out_deg is None else out_deg
    ro, re = B.Rot(0, 0, out), B.Rot(0, 0, ecc_deg)
    fixed = {
        "housing": C.housing(), "retainer": C.retainer(),
        "b6812": B.Pos(0, 0, C.Z["main"][0]) * D.bearing(BEARING_6812),
        "stepper": B.Pos(0, 0, L["red_motor_face"]) * D.nema17_pancake(shaft_r=C.D_FLAT_X - 0.05),
    }
    for i, p in enumerate(C.ring_pins()):
        fixed["ring_pin%02d" % i] = p
    output = {"output_hub": ro * C.output_hub(), "b6804_up": B.Pos(0, 0, C.Z["up6804"][0]) * D.bearing(BEARING_6804)}
    for i, p in enumerate(C.out_pins()):
        output["out_pin%d" % i] = ro * p
    ecc = {"ecc_shaft": re * C.ecc_shaft(),
           "disc": C.disc_pose(ecc_deg) * C.disc(),
           "b6806": C.disc_pose(ecc_deg) * B.Pos(0, 0, C.Z["disc"][0]) * D.bearing(BEARING_6806)}
    return {"fixed": fixed, "output": output, "ecc": ecc}


PRINTED = {"housing": C.housing, "retainer": C.retainer, "disc": C.disc, "ecc_shaft": C.ecc_shaft,
           "output_hub": C.output_hub}


def checks():
    C.checks()


def main():
    checks()
    out = os.path.join(HERE, "out", "turret")
    os.makedirs(out, exist_ok=True)
    for name, fn in PRINTED.items():
        B.export_verified(fn(), os.path.join(out, "%s__%s.stl" % (COMPONENT, name)), "%s/%s" % (COMPONENT, name))
    print("%s: OK" % COMPONENT)


if __name__ == "__main__":
    main()
