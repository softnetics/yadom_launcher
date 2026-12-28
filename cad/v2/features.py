"""Shared feature set (design D8, task 5.2): every insert hole, screw hole, pin bore and bolt pattern
in the rebuild comes from here, sized from the shop parts in purchased.py. Plus the mirror helper
for symmetric parts and its 0.01 mm check.

All tools return a solid to subtract (or add), placed with its opening at `at` and running along the
unit vector `into` (the direction into the material).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B  # noqa: E402
from purchased import M3, M4, M5, INSERT_M3x3x4, INSERT_M3x6x5, DOWEL_4  # noqa: E402

MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)
PRESS = 0.0       # dowel / shaft bores: nominal Ø, printed undersize is taken up by the press
SLIP = 0.10       # diametral clearance for a bearing outer ring seated by hand + clamp


def _place(solid, at, into):
    """Solid built along +z from z = 0 -> opening at `at`, axis along `into`."""
    pl = B.Plane(origin=at, z_dir=into)
    return pl.location * solid


def cyl(d, length, at=(0, 0, 0), into=(0, 0, -1), back=0.0):
    """Plain cylinder Ø d, `length` into the material, starting `back` mm outside the surface."""
    return _place(B.Pos(0, 0, -back) * B.Cylinder(d / 2, length + back, align=MIN), at, into)


def insert(at, into=(0, 0, -1), kind=INSERT_M3x6x5, through=False):
    """Heat-set insert hole (memory cad-standard-parts): Ø hole x depth, +1 mm opening clearance."""
    return cyl(kind["hole"], (60.0 if through else kind["depth"]), at, into, back=1.0)


def screw(at, into=(0, 0, -1), length=60.0, size=M3, head=True, head_depth=None):
    """Clearance hole for a socket-head screw, with a counterbore of `head_depth` (default 3.5 for M3)."""
    s = cyl(size["clear"], length, at, into, back=1.0)
    if head:
        hd = head_depth if head_depth is not None else 3.5
        s += cyl(size.get("cbore", size["clear"] + 3.0), hd, at, into, back=40.0)
    return s


def self_tap(at, into=(0, 0, -1), depth=10.0):
    """M3 screw straight into plastic (pilot Ø2.5)."""
    return cyl(2.5, depth, at, into, back=1.0)


def nut_trap(at, into=(0, 0, -1), size=M3, depth=None):
    af = size["nut_af"] + 0.3
    h = depth if depth is not None else 2.8
    hexa = B.extrude(B.RegularPolygon(af / math.sqrt(3), 6), amount=h + 1)
    return _place(B.Pos(0, 0, -1) * hexa, at, into)


def pin_bore(at, into=(0, 0, -1), depth=8.0, d=DOWEL_4["d"]):
    """Steel dowel (Ø4) pressed into a printed bore: nominal Ø, depth = engaged length."""
    return cyl(d + PRESS, depth, at, into, back=0.5)


def bearing_seat(bearing, at, into=(0, 0, -1), fit=SLIP, extra=0.0):
    """Seat for a bearing outer ring: Ø OD + fit, width deep (+extra)."""
    return cyl(bearing["od"] + fit, bearing["w"] + extra, at, into, back=0.5)


def bolt_circle(n, r, start_deg=0.0):
    return [(r * math.cos(math.radians(start_deg + 360.0 * i / n)),
             r * math.sin(math.radians(start_deg + 360.0 * i / n))) for i in range(n)]


def rect_pattern(dx, dy, cx=0.0, cy=0.0):
    return [(cx + sx * dx / 2, cy + sy * dy / 2) for sx in (-1, 1) for sy in (-1, 1)]


# ---------------------------------------------------------------- mirror
def mirror_y(half):
    """Mirror about the layout plane y = 0 (world XZ plane)."""
    return B.mirror(half, about=B.Plane.XZ)


def mirrored(half):
    """Symmetric part: one half (y >= 0) plus its mirror, fused."""
    return half + mirror_y(half)


def symmetry_error(part, plane=B.Plane.XZ):
    """Volume of the symmetric difference between a part and its mirror (mm^3) and the bbox
    mismatch (mm). A symmetric part gives ~0 for both."""
    m = B.mirror(part, about=plane)
    dv = (part - m).volume + (m - part).volume
    b0, b1 = part.bounding_box(), m.bounding_box()
    db = max(abs(b0.min.X - b1.min.X), abs(b0.min.Y - b1.min.Y), abs(b0.min.Z - b1.min.Z),
             abs(b0.max.X - b1.max.X), abs(b0.max.Y - b1.max.Y), abs(b0.max.Z - b1.max.Z))
    return dv, db


def check_symmetric(name, part, vol_tol=1e-3, len_tol=0.01):
    dv, db = symmetry_error(part)
    if dv > vol_tol or db > len_tol:
        raise B.VerifyError(f"{name}: not symmetric about y = 0 (sym. diff {dv:.4f} mm^3, bbox {db:.4f} mm)")
    return dv, db


def self_test():
    """Task 5.2 check: a test part built with the shared features and the mirror helper matches its
    own mirror within 0.01 mm, and two uses of one insert give the same feature."""
    half = B.Pos(20, 15, 5) * B.Box(40, 30, 10)
    for x, y in [(8, 8), (32, 8), (20, 24)]:
        half -= insert((x, y, 10))
    half -= screw((20, 15, 10), length=10)
    half -= pin_bore((10, 22, 0), into=(0, 0, 1), depth=6)
    part = mirrored(half)
    dv, db = check_symmetric("feature self-test", part)
    a = insert((0, 0, 0)).volume
    b = insert((50, -7, 3), into=(1, 0, 0)).volume
    if abs(a - b) > 1e-6:
        raise B.VerifyError("insert feature differs between two uses")
    if B.solid_count(part) != 1:
        raise B.VerifyError("self-test part is not one solid")
    print("features: self-test symmetric (sym. diff %.2e mm^3, bbox %.2e mm), insert feature identical" % (dv, db))


if __name__ == "__main__":
    self_test()
