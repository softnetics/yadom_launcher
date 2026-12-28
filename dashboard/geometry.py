"""Office frame <-> shooter frame.

Office: metres from the origin picked on the plan, x to the right of the image, y up the image.
Shooter (main/aim.h): x ahead, y + left, z up, from its base. heading_deg is the angle of the
shooter's +x from office +x, counter-clockwise. Buttons carry their desk height above the floor;
the shooter wants z = desk_h - base_h.
"""
import math
from dataclasses import dataclass


@dataclass
class Pose:
    x: float
    y: float
    heading_deg: float
    base_h: float


def office_to_shooter(x, y, desk_h, pose):
    h = math.radians(pose.heading_deg)
    dx, dy = x - pose.x, y - pose.y
    return (dx * math.cos(h) + dy * math.sin(h),
            -dx * math.sin(h) + dy * math.cos(h),
            desk_h - pose.base_h)


def shooter_to_office(xs, ys, zs, pose):
    h = math.radians(pose.heading_deg)
    return (pose.x + xs * math.cos(h) - ys * math.sin(h),
            pose.y + xs * math.sin(h) + ys * math.cos(h),
            zs + pose.base_h)


# Muzzle height above the base at home pose: AIM_PAN_Z + AIM_TILT_Z in main/config.h.
MUZZLE_H = 0.0955
PAN_LIMIT = 90.0
TILT_UP_MAX = 45.0
TILT_DOWN_MAX = 15.0   # the shooter sits above the monitors: never point lower than this


def sight_aim(xs, ys, zs):
    """Point straight at a target in the shooter frame, for before the ballistic model is fitted.
    -> (pan deg, + left; tilt deg, + nose up as in the shooter's API; inside the pan range)."""
    pan = math.degrees(math.atan2(ys, xs))
    tilt = math.degrees(math.atan2(zs - MUZZLE_H, math.hypot(xs, ys)))
    inside = abs(pan) <= PAN_LIMIT
    return (max(-PAN_LIMIT, min(PAN_LIMIT, pan)),
            max(-TILT_DOWN_MAX, min(TILT_UP_MAX, tilt)),
            inside)


def scale_from_points(p1, p2, metres):
    """Metres per pixel from two clicked points a known distance apart."""
    d = math.dist(p1, p2)
    if d == 0 or metres <= 0:
        raise ValueError("need two different points and a distance > 0")
    return metres / d
