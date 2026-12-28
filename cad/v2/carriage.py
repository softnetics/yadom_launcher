"""CARRIAGE (designs D11 + D12, task 6.11): the gun carriage that pans. Carriage frame = world at pan 0.

- bed: plate on PAN_DRIVE's output hub (4 x M3 at r 21), with the pan homing cam underneath and the
  tilt homing switch post on top.
- skirt: ring under the bed, the turning outer wall of the pan ribbon channel (D12b); its tab clamps the
  ribbon's moving end, which goes up through the bed.
- cheek_R / cheek_L: gun-carriage side plates (disc r 52 round the trunnion + a leg to the bed). The
  right cheek is TILT_DRIVE's ground plate (housing on the inner face, stepper outside on the axis); the
  left cheek holds the 6806 for the barrel's hollow left stub, through which the tilt wires pass (D12c).
- cable_clamp: on the left cheek's outer face, the carriage-side clamp of the tilt wires.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cycloidal as C  # noqa: E402
import dummies as D  # noqa: E402
import features as F  # noqa: E402
import layout as LAY  # noqa: E402
import tilt_drive as TD  # noqa: E402
from purchased import BEARING_6806, SWITCH_SS  # noqa: E402

B = C.B
MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)
L = LAY.derive()
COMPONENT = "CARRIAGE"

ZB0, ZB1 = L["z_turntable"]                  # bed bottom (on the output hub face) and top
ZT = L["z_trunnion"]
CY0, CY1 = L["cheek_y"]                      # cheek inner / outer |y|
BED_X = (-46.0, 50.0)              # rear edge clears the cascabel at +40
BED_Y = 85.0
CHEEK_X = (-60.0, 32.0)
FOOT_W = 12.0                                # cheek foot flange, inward from the cheek
FOOT_T = 5.0
FOOT_SCREWS = [-38.0, -8.0, 24.0]
ZD = L["z_deck"]
SK_R0, SK_R1 = L["chan_out_r"], L["chan_out_r"] + L["skirt_t"]
SK_Z = (ZD + 1.0, ZB0)
SK_SCREW_DEG = (70.0, 110.0, 250.0, 290.0)   # where the bed covers the skirt
SK_BOSS = (SK_R1, SK_R1 + 6.0, ZB0 - 8.0)    # outer bosses, top 8 mm only (above the pan switch roller)
TAB_R = (SK_R0 - L["ribbon_t"] - 0.5 - 6.0, SK_R0 - L["ribbon_t"] - 0.5)   # ribbon pinched between tab and skirt
BRG_Y = (CY0, CY0 + BEARING_6806["w"])       # left 6806, pushed in from the inner face to the lip
LIP_Y = (BRG_Y[1], BRG_Y[1] + 1.5)
# --- hidden lead runs (design D13c) ---
SLOT_Z = (ZB1 + FOOT_T + 0.5, ZB1 + FOOT_T + 5.5)     # lead slots through both cheeks, just above the foot
SLOT_R_X = (6.0, 18.0)                         # right cheek: tilt stepper leads in from the chute
SLOT_L_X = (-6.0, 6.0)                         # left cheek: barrel bundle out to the stub clamp
CAN_IN = 20.6                                  # tilt stepper can: inner half size round the 40 x 40 block
CAN_DEPTH = 25.0 + 8.0                         # block + lead bend room behind it (bend r 5 x OD)
CAN_W = 2.0
COVER_L = (29.0, CY1 + 10.0)                   # left cheek cover: half width round the 6806 boss r 26; inner face y
CONN_BOX = (33.0, 50.0, -66.0, -42.0, 14.0)    # ribbon connector box on the bed (x0, x1, y0, y1, height)
STRIP = [(2.0, 33.0, -60.0, -48.0), (2.0, 14.0, -60.0, 61.5), (-6.0, 14.0, 49.5, 61.5),   # (x0, x1, y0, y1); crosses ahead of
         # the trunnion, where the barrel stays above z 139 at every tilt (behind it the receiver drops to 119 at +40)
         (6.0, 33.0, -61.5, -50.0), (30.0, 36.0, -42.0, -26.0)]
STRIP_H, STRIP_IN = 6.0, (4.0, 1.0)            # strip height; inner channel height and wall


def xbox(x0, x1, y0, y1, z0, z1):
    return B.Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * B.Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def ycyl(r, y0, y1, x=0.0, z=ZT):
    return B.Pos(x, y0, z) * B.Rot(-90, 0, 0) * B.Cylinder(r, y1 - y0, align=MIN)


def ribbon_xy(r):
    a = math.radians(L["ribbon_deg"])
    return r * math.cos(a), r * math.sin(a)


def skirt():
    """Ring under the bed (printed top down), 4 screws down through the bed into its top bosses, and the
    tab that pins the ribbon's moving end against the inner face."""
    z0, z1 = SK_Z
    s = B.Pos(0, 0, z0) * B.Cylinder(SK_R1, z1 - z0, align=MIN) - B.Pos(0, 0, z0 - 1) * B.Cylinder(SK_R0, z1 - z0 + 2, align=MIN)
    for a in SK_SCREW_DEG:
        r = (SK_BOSS[0] + SK_BOSS[1]) / 2
        x, y = r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
        s += B.Pos(x, y, SK_BOSS[2]) * B.Cylinder(4.5, z1 - SK_BOSS[2], align=MIN)
        s -= F.insert((x, y, z1), into=(0, 0, -1), kind={"hole": 4.0, "depth": 5.0})
    r0, r1 = TAB_R
    tab = B.Pos((r0 + r1) / 2, 0, z0) * B.Box(r1 - r0, 22.0, L["ribbon_h"] + 2.0, align=MIN)
    tab += B.Pos((r0 + SK_R0) / 2 + 3.0, 0, z0) * B.Box(SK_R0 - r0 - 6.0 + 0.01, 22.0, 3.0, align=MIN)
    tab = tab + B.Pos((r1 + SK_R0) / 2, 0, z0) * B.Box(SK_R0 - r1 + 0.02, 22.0, 3.0, align=MIN)   # floor under the ribbon
    tab += B.Pos(r0 + 2.0, 0, z0) * B.Box(4.0, 8.0, z1 - z0, align=MIN)                     # stem up to the bed
    s += B.Rot(0, 0, L["ribbon_deg"]) * tab
    return s


def tilt_switch_pose():
    """Switch placed so its roller top meets the receiver floor underside at tilt_home_touch."""
    th = math.radians(L["tilt_home_touch"])
    xb, zb = L["tilt_switch_x"], L["floor_z"][0]
    xc = xb * math.cos(th) - zb * math.sin(th)
    zc = ZT + xb * math.sin(th) + zb * math.cos(th)
    roll_dx, roll_top = SWITCH_SS["body"][0] / 2 - 3.0, SWITCH_SS["body"][2] + 3.0 + 2.4
    return xc - roll_dx, zc - roll_top, (xc, zc)


def pan_flag_deg():
    """Cam centre angle on the bed: the switch roller sits roll_dx along the tangent from the switch centre
    (toward decreasing angle), and the cam's leading edge reaches it at pan = -pan_home_trip."""
    roll_dx = SWITCH_SS["body"][0] / 2 - 3.0
    roller_deg = L["pan_switch_deg"] - math.degrees(math.atan2(roll_dx, L["pan_switch_r"]))
    return roller_deg + L["pan_home_trip"] + L["pan_flag_arc"] / 2


def bed():
    x0, x1 = BED_X
    b = xbox(x0, x1, -BED_Y, BED_Y, ZB0, ZB1)
    b = B.safe_fillet(b, B.vertical_edges(b), 20.0)
    for a in (45, 135, 225, 315):
        x, y = C.HUB_INSERT_R * math.cos(math.radians(a)), C.HUB_INSERT_R * math.sin(math.radians(a))
        b -= F.screw((x, y, ZB1), length=ZB1 - ZB0 + 1, head_depth=3.0)
    for a in SK_SCREW_DEG:
        x, y = (SK_BOSS[0] + SK_BOSS[1]) / 2 * math.cos(math.radians(a)), (SK_BOSS[0] + SK_BOSS[1]) / 2 * math.sin(math.radians(a))
        b -= F.screw((x, y, ZB1), length=ZB1 - ZB0 + 1, head_depth=2.5)
    rx, ry = ribbon_xy(SK_R0 - L["ribbon_t"] / 2 - 0.25)                           # ribbon up through the bed
    b -= B.Pos(rx, ry, ZB0 - 1) * B.Rot(0, 0, L["ribbon_deg"]) * B.Box(L["ribbon_t"] + 1.0, L["ribbon_h"] + 2.0, ZB1 - ZB0 + 2, align=MIN)
    for s in (-1, 1):
        for x in FOOT_SCREWS:
            b -= F.insert((x, s * (CY0 - FOOT_W / 2), ZB1), into=(0, 0, -1), kind={"hole": 4.0, "depth": 4.5})
    sx, _, _ = tilt_switch_pose()
    for x, y in post_screws(sx):
        b -= F.insert((x, y, ZB1), into=(0, 0, -1), kind={"hole": 4.0, "depth": 4.5})
    for a in cam_screw_angles():
        x, y = L["pan_switch_r"] * math.cos(math.radians(a)), L["pan_switch_r"] * math.sin(math.radians(a))
        b -= F.screw((x, y, ZB1), length=ZB1 - ZB0 + 1, head_depth=2.5)
    return b


STOP_Y = 22.0          # tilt hard stop pads at y +-STOP_Y under the receiver floor


def stop_top(deg, xb=None):
    """(x, z) of the receiver floor underside point xb at tilt deg (carriage frame)."""
    th = math.radians(deg)
    xb = L["tilt_switch_x"] if xb is None else xb
    zb = L["floor_z"][0]
    return xb * math.cos(th) - zb * math.sin(th), ZT + xb * math.sin(th) + zb * math.cos(th)


def post_screws(sx):
    return [(sx - 10.0, 0.0), (sx + 10.0, 0.0)]


def switch_post():
    """Tilt switch post + the two hard-stop pads (low stop at tilt_stop): one part, screwed to the bed."""
    sx, sz, _ = tilt_switch_pose()
    p = xbox(sx - 14.0, sx + 14.0, -5.0, 5.0, ZB1, sz)
    xs, _ = stop_top(L["tilt_stop"])
    _, zs = stop_top(L["tilt_stop"], L["tilt_switch_x"] - 5.2)     # flat pad top meets the tilted floor at its rear edge
    for sgn in (-1, 1):
        p += xbox(xs - 5.0, xs + 5.0, sgn * STOP_Y - 4.0, sgn * STOP_Y + 4.0, ZB1, zs)
        p += xbox(xs - 5.0, xs + 5.0, min(0, sgn * STOP_Y), max(0, sgn * STOP_Y), ZB1, ZB1 + 6.0)
    for dx in (-4.0, 4.0):
        p -= F.self_tap((sx + dx, 0, sz), depth=8.0)
    for x, y in post_screws(sx):
        p -= F.screw((x, y, ZB1 + 6.0), length=7.0, head_depth=0.0, head=False)
        p -= B.Pos(x, y, ZB1 + 6.0) * B.Cylinder(3.3, sz - ZB1, align=MIN)          # driver access
    return p


def cam_screw_angles():
    return [pan_flag_deg() - 3.0, pan_flag_deg() + 3.0]


def pan_cam():
    """Pan homing cam: arc under the bed at the base switch radius, screwed on from below."""
    r, half, w = L["pan_switch_r"], L["pan_flag_arc"] / 2, 3.5
    roller_top = L["z_deck"] + 13.0 + SWITCH_SS["body"][2] + 3.0 + 2.4
    z0 = roller_top - 1.0
    pts = []
    for k in range(13):
        a = math.radians(pan_flag_deg() - half + 2 * half * k / 12)
        pts.append(((r + w) * math.cos(a), (r + w) * math.sin(a)))
    for k in range(13):
        a = math.radians(pan_flag_deg() + half - 2 * half * k / 12)
        pts.append(((r - w) * math.cos(a), (r - w) * math.sin(a)))
    cam = C.prism(pts, z0, ZB0)
    for a in cam_screw_angles():                     # screws come down through the bed: the roller face stays whole
        x, y = r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
        cam -= F.insert((x, y, ZB0), into=(0, 0, -1), kind={"hole": 4.0, "depth": 5.0})
    return cam


def cheek_profile():
    """Side plate outline in (x, z)."""
    pts = [(BED_X[0], ZB1), (CHEEK_X[1], ZB1), (CHEEK_X[1], ZT - 20.0), (CHEEK_X[0], ZT), (CHEEK_X[0], ZB1 + 40.0)]
    return pts


def cheek(side):
    """side -1: right (TILT_DRIVE ground plate), +1: left."""
    y0, y1 = (CY0, CY1) if side > 0 else (-CY1, -CY0)
    disc = ycyl(L["cheek_r"], y0, y1)
    poly = cheek_profile()
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    poly = poly if area > 0 else poly[::-1]
    leg = B.Pos(0, y0, 0) * B.Rot(90, 0, 0) * B.extrude(B.Polygon(*[(x, z) for x, z in poly], align=None), amount=-(y1 - y0))
    c = disc + leg
    fy0, fy1 = (CY0 - FOOT_W, CY0 + 0.01) if side > 0 else (-CY0 - 0.01, -CY0 + FOOT_W)
    c += xbox(BED_X[0], CHEEK_X[1], fy0, fy1, ZB1, ZB1 + FOOT_T)
    for x in FOOT_SCREWS:
        c -= F.screw((x, side * (CY0 - FOOT_W / 2), ZB1 + FOOT_T), length=FOOT_T + 1, head_depth=1.5)
    sx0, sx1 = SLOT_R_X if side < 0 else SLOT_L_X
    c -= xbox(sx0, sx1, y0 - 1, y1 + 1, *SLOT_Z)                                   # lead slot (D13c)
    for x, z in cover_screws(side):
        c -= F.self_tap((x, side * CY1, z), into=(0, -side, 0), depth=5.0)
    if side < 0:
        c -= LAY.tilt_reducer_to_carriage(L) * C.ground_cuts()
    else:
        ro = BEARING_6806["od"] / 2
        c += ycyl(ro + 5.0, CY1 - 0.01, LIP_Y[1])                                   # seat boss + lip
        c -= ycyl(ro + 0.05, BRG_Y[0] - 1, BRG_Y[1])                                # 6806 seat
        c -= ycyl(BEARING_6806["outer_id"] / 2, BRG_Y[1] - 0.01, LIP_Y[1] + 1)       # lip: holds the outer ring only
        for x, z in clamp_screws():
            c -= F.insert((x, CY1, z), into=(0, -1, 0), kind={"hole": 4.0, "depth": 4.0})
    return c


def cover_screws(side):
    """Screws holding the right stepper can / the left cover on the cheek's outer face."""
    if side < 0:
        return [(-(CAN_IN + CAN_W + 4.0), ZT), (CAN_IN + CAN_W + 4.0, ZT)]
    return [(-(COVER_L[0] - 5.0), SLOT_Z[1] + 6.0), (COVER_L[0] - 5.0, SLOT_Z[1] + 6.0)]


def motor_can():
    """Can over the tilt stepper (outside the right cheek) with the chute that turns its rear-face leads down the
    cheek to the lead slot; 2 tabs screwed into the cheek."""
    yf = -CY1                                                     # cheek outer face
    ya = yf - CAN_DEPTH                                           # inner back face
    w = CAN_IN + CAN_W
    can = xbox(-w, w, ya - CAN_W, yf, ZT - w, ZT + w) - xbox(-CAN_IN, CAN_IN, ya, yf + 1, ZT - CAN_IN, ZT + CAN_IN)
    x0, x1 = SLOT_R_X
    chute = xbox(x0 - CAN_W, x1 + CAN_W, yf - 6.0 - CAN_W, yf, SLOT_Z[0] - CAN_W, ZT - CAN_IN + 0.01)
    chute -= xbox(x0, x1, yf - 6.0, yf + 1, SLOT_Z[0], ZT - CAN_IN + 1)
    can = can + chute
    can -= xbox(x0, x1, yf - 6.0, yf + 1, ZT - CAN_IN - CAN_W - 1, ZT - CAN_IN + 1)   # can floor open into the chute
    for x, z in cover_screws(-1):
        tab = xbox(x - 5.0, x + 5.0, yf - 3.0, yf, z - 6.0, z + 6.0)
        can += tab - F.screw((x, yf - 3.0, z), into=(0, 1, 0), length=4.0, head_depth=0.0)
    return can


def cheek_cover():
    """Cover on the left cheek's outer face over the 6806 boss, the stub end and the tilt clamp, down to the lead
    slot; screwed through two inner posts into the cheek."""
    yf, yi = CY1, COVER_L[1]
    hw = COVER_L[0]
    z0, z1 = SLOT_Z[0] - CAN_W, ZT + hw
    cov = xbox(-hw - CAN_W, hw + CAN_W, yf, yi + CAN_W, z0, z1 + CAN_W)
    cov -= xbox(-hw, hw, yf - 1, yi, z0 + CAN_W, z1)
    cov -= xbox(SLOT_L_X[0], SLOT_L_X[1], yf - 1, yi, z0 - 1, z0 + CAN_W + 0.01)   # slot side open at the bottom
    for x, z in cover_screws(1):
        cov += xbox(x - 4.0, x + 4.0, yf, yi + 0.01, z - 4.0, z + 4.0)
        cov -= F.screw((x, yi + CAN_W, z), into=(0, -1, 0), length=yi + CAN_W - yf + 1, head_depth=2.0)
    return cov


def connector_box():
    """Box on the bed over the ribbon's top end: the ribbon's carriage connector, the tilt stepper and switch
    leads plug in here; open toward the strips."""
    x0, x1, y0, y1, h = CONN_BOX
    b = xbox(x0, x1, y0, y1, ZB1, ZB1 + h) - xbox(x0 - 1, x1 - 1.5, y0 + 1.5, y1 - 1.5, ZB1 - 1, ZB1 + h - 1.5)
    return b & bed_outline(ZB1 - 1, ZB1 + h + 1)


def bed_outline(z0, z1):
    x0, x1 = BED_X
    o = xbox(x0, x1, -BED_Y, BED_Y, z0, z1)
    return B.safe_fillet(o, B.vertical_edges(o), 20.0)


def bed_strip():
    """Cover strip on the bed top: a channel (printed top down) from the connector box to both cheeks' lead slots
    and the tilt switch post."""
    hi, wall = STRIP_IN
    s = None
    for x0, x1, y0, y1 in STRIP:
        o = xbox(x0, x1, y0, y1, ZB1, ZB1 + STRIP_H)
        s = o if s is None else s + o
    for x0, x1, y0, y1 in STRIP:
        s -= xbox(x0 + wall, x1 - wall, y0 + wall, y1 - wall, ZB1 - 1, ZB1 + hi)
    x0, x1, y0, y1, _ = CONN_BOX
    s -= xbox(x0 - 0.5, x1 + 1, y0 - 0.5, y1 + 0.5, ZB1 - 1, ZB1 + 20)
    s -= xbox(SLOT_L_X[0], SLOT_L_X[1] + 1, 49.5 + wall, CY0, ZB1 - 1, ZB1 + hi)       # open at the left foot
    return s


def clamp_screws():
    return [(-7.0, ZT - 38.0), (7.0, ZT - 38.0)]


def cable_clamp():
    """Tilt wires: carriage-side clamp on the left cheek's outer face, below the bearing (zip-tie slot)."""
    c = xbox(-12.0, 12.0, CY1, CY1 + 6.0, ZT - 44.0, ZT - 32.0)
    c -= xbox(-3.0, 3.0, CY1 + 1.5, CY1 + 4.5, ZT - 45.0, ZT - 31.0)
    for x, z in clamp_screws():
        c -= F.screw((x, CY1 + 6.0, z), into=(0, -1, 0), length=7.0, head_depth=2.0)
    return c


def printed():
    return {k: f() for k, f in PRINTED.items()}


def bought():
    sx, sz, _ = tilt_switch_pose()
    return {"b6806_L": ycyl(BEARING_6806["od"] / 2, *BRG_Y) - ycyl(BEARING_6806["id"] / 2, BRG_Y[0] - 1, BRG_Y[1] + 1),
            "tilt_switch": B.Pos(sx, 0, sz) * D.switch()}


PRINTED = {"bed": bed, "skirt": skirt, "cheek_R": lambda: cheek(-1), "cheek_L": lambda: cheek(1),
           "switch_post": switch_post, "pan_cam": pan_cam, "cable_clamp": cable_clamp, "motor_can": motor_can,
           "cheek_cover": cheek_cover, "connector_box": connector_box, "bed_strip": bed_strip}


def checks():
    B.wall_check("bed fits the A1 mini bed (x)", 180.0 - (BED_X[1] - BED_X[0]), 2.0)
    B.wall_check("bed fits the A1 mini bed (y)", 180.0 - 2 * BED_Y, 2.0)
    B.wall_check("cheek disc covers the housing bolts", L["cheek_r"] - C.INS_R - 3.0, 4.0)
    B.wall_check("cheek disc round the 6806 boss", L["cheek_r"] - BEARING_6806["od"] / 2 - 5.0, 20.0)
    boss_half = math.degrees(4.5 / ((SK_BOSS[0] + SK_BOSS[1]) / 2))
    gap = min(abs((pan_flag_deg() - a + 180) % 360 - 180) for a in SK_SCREW_DEG) - L["pan_flag_arc"] / 2 - boss_half
    B.wall_check("pan cam clear of the skirt bosses (deg)", gap, 1.0)
    B.wall_check("pan cam inside the bed edge (y)", BED_Y - (L["pan_switch_r"] + 3.5), 0.4)
    B.wall_check("skirt bosses above the pan switch roller",
                 SK_BOSS[2] - (ZD + 13.0 + SWITCH_SS["body"][2] + 3.0 + 2.4), 2.0)
    B.wall_check("skirt fits the A1 mini bed", 180.0 - 2 * (SK_BOSS[1] + 4.5), 2.0)
    B.wall_check("ribbon hole in the bed clear of the left cheek foot (y)",
                 (CY0 - FOOT_W) - abs(ribbon_xy(SK_R0)[1]) - L["ribbon_h"] / 2 * abs(math.cos(math.radians(L["ribbon_deg"]))), 1.0)
    rx, ry = ribbon_xy(SK_R0)
    B.wall_check("ribbon slot under the connector box", min(rx - CONN_BOX[0], ry - CONN_BOX[2], CONN_BOX[3] - ry), 5.0)
    B.wall_check("connector box clear of the right cheek foot (x)", CONN_BOX[0] - CHEEK_X[1], 0.5)
    B.wall_check("cheek cover clear of the 6806 boss (half width)", COVER_L[0] - (BEARING_6806["od"] / 2 + 5.0), 2.0)
    B.wall_check("cheek cover clear of the tilt clamp (y)", COVER_L[1] - (CY1 + 6.0), 2.0)
    print("carriage: trunnion z %.1f, tilt switch roller at x %.1f z %.1f (touch %.1f deg), pan cam at %.1f deg" %
          (ZT, *tilt_switch_pose()[2], L["tilt_home_touch"], pan_flag_deg()))


def main():
    checks()
    out = os.path.join(HERE, "out", "turret")
    os.makedirs(out, exist_ok=True)
    for name, fn in PRINTED.items():
        B.export_verified(fn(), os.path.join(out, "%s__%s.stl" % (COMPONENT, name)), "%s/%s" % (COMPONENT, name))
    print("%s: OK" % COMPONENT)


if __name__ == "__main__":
    main()
