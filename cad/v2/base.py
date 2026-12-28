"""BASE (designs D11a, D12, D13a, task 6.12): the fixed case. World frame.

One rounded-rectangle outline, 176 wide (y), x from -154 to +88, printed as two cases bolted at the seam x = -88
(each fits the A1 mini bed; walls + deck printed deck-down, each on its own floor plate):
- FRONT (`shell`, `floor`): the old 176 x 176 case round the pan axis. Inside: the Mean Well LRS-150-12 flat on the
  floor, centred in y, long side along x, terminals at the rear facing the bay through a window in the rear wall. The
  pan stepper hangs on the reducer axis under the deck (PAN_DRIVE). On the deck: the pan homing switch outside the
  ribbon skirt and the ribbon's fixed clamp beside the reducer housing (D12b, D13b). Under the deck: tie anchors that
  hold every base run on its way to the bay (D13c).
- BAY (`bay`, `bay_floor`): the electronics bay. The board tray (XIAO, 2 x TMC2209, 5 V buck, solenoid MOSFET) sits
  in its -y half straight across from the PSU's DC pins 4-7; the mains hood on the +y half encloses the AC inlet
  (rear wall, standing on end), its leads and the PSU's AC pins 1-3 (Mean Well drawing). XIAO USB through the rear wall.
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
from purchased import PSU_LRS150, AC_INLET, SWITCH_SS, XIAO_S3, STEPSTICK, MINI560, XY_MOS  # noqa: E402

B = C.B
MIN = (B.Align.CENTER, B.Align.CENTER, B.Align.MIN)
L = LAY.derive()
COMPONENT = "BASE"

W2 = L["base_w"] / 2
WALL = L["base_wall"]
X_REAR = -W2 - L["bay_len"]                                # back face of the bay
SEAM = -W2                                                 # front case / bay joint
Z_FLOOR = L["base_floor_t"]
Z_DECK0, Z_DECK1 = L["z_deck"] - L["deck_t"], L["z_deck"]
PSU_Y = (-PSU_LRS150["w"] / 2, PSU_LRS150["w"] / 2)        # centred across y
PSU_X = (-PSU_LRS150["l"] / 2, PSU_LRS150["l"] / 2)        # long side along x, terminal end at -x (facing the bay)
TERM_X = PSU_X[0] + PSU_LRS150["term_depth"]               # inner end of the terminal block


def pin_y(n):
    """World y of PSU terminal pin n (1..7): drawing top view, terminals on the left = world -x, so drawing +y = world +y."""
    return PSU_Y[1] - PSU_LRS150["pin1_from_top"] - (n - 1) * PSU_LRS150["term_pitch"]


HOOD_Y0 = (pin_y(3) + pin_y(4)) / 2 - 1.0                  # hood wall between pin 3 (FG) and pin 4 (-V)
HOOD_Y = (HOOD_Y0, HOOD_Y0 + 2.0 + AC_INLET["body_h"] + 2 * 10.0 + 2.0)   # inlet + 10 each side for its leads
HOOD_W = 2.0
INLET_Y = (HOOD_Y[0] + HOOD_Y[1]) / 2
INLET_Z = Z_FLOOR + 3.0 + AC_INLET["body_w"] / 2           # inlet stands on end in the rear wall
HOOD_X = (X_REAR + WALL + 0.4, TERM_X + 2.0)               # from the rear wall over the AC pins
HOOD_Z = (L["psu_top"] + 5.0, INLET_Z + AC_INLET["body_w"] / 2 + 4.0)    # over the PSU / in the bay
WINDOW = (-66.0, 66.0, Z_FLOOR, Z_DECK0 - 5.0)             # seam window (y0, y1, z0, z1)
SEAM_SCREWS = [(sy * 75.0, z) for sy in (-1, 1) for z in (Z_FLOOR + 10.0, Z_DECK0 - 7.0)]
BOSSES = [(sx * (W2 - 13.0), sy * (W2 - 13.0)) for sx in (-1, 1) for sy in (-1, 1)]
BAY_BOSSES = [(x, sy * (W2 - 13.0)) for x in (X_REAR + 13.0, SEAM - WALL - 6.0) for sy in (-1, 1)]
TRAY_X = (X_REAR + WALL + 1.0, SEAM - WALL - 1.0)
TRAY_Y = (-W2 + WALL + 2.0, HOOD_Y[0] - 1.0)
TRAY_T = 3.0
ROW_A, ROW_B = SEAM - WALL - 14.0, X_REAR + WALL + 14.0     # row A faces the DC pins, row B along the rear wall
BOARDS = {   # name: (x centre, y centre, size along x, size along y, height incl. parts)
    "tmc_pan": (ROW_A, -10.0, STEPSTICK["pcb"][1], STEPSTICK["pcb"][0], 12.6),
    "tmc_tilt": (ROW_A, -31.0, STEPSTICK["pcb"][1], STEPSTICK["pcb"][0], 12.6),
    "buck5": (ROW_A, -55.0, MINI560["board"][1], MINI560["board"][0], MINI560["board"][2]),
    "mosfet": (ROW_B + 1.0, -16.0, XY_MOS["board"][1], XY_MOS["board"][0], XY_MOS["board"][2]),
    "xiao": (X_REAR + WALL + 2.5 + XIAO_S3["pcb"][0] / 2, -60.0, XIAO_S3["pcb"][0], XIAO_S3["pcb"][1], 4.0),
}
TRAY_SCREWS = [(TRAY_X[0] + 5.0, -42.0), (-120.0, TRAY_Y[0] + 5.0), (-121.0, TRAY_Y[1] - 4.0), (TRAY_X[1] - 3.5, -42.0)]   # in the gaps between boards
HOOD_SCREWS = [(X_REAR + 20.0, HOOD_Y[1] - 4.0), (SEAM - WALL - 8.0, HOOD_Y[1] - 4.0)]
# deck-underside tie anchors (x, y): pan stepper and ribbon runs along y -30 / -45, pan switch run along y -60 (D13c)
ANCHORS = [(-30.0, -30.0), (-65.0, -30.0), (25.0, -55.0), (-30.0, -60.0), (-65.0, -60.0)]
SWITCH_POST_H = 13.0


def footprint(inset, z0, z1, x0=None, x1=None):
    """Whole outline (x X_REAR..W2, y +-W2) inset by `inset`, cut to x0..x1 when given."""
    xa, xb = X_REAR + inset, W2 - inset
    box = B.Pos((xa + xb) / 2, 0, z0) * B.Box(xb - xa, 2 * (W2 - inset), z1 - z0, align=MIN)
    box = B.safe_fillet(box, B.vertical_edges(box), max(L["base_corner_r"] - inset, 1.0))
    if x0 is not None or x1 is not None:
        lo = X_REAR - 10 if x0 is None else x0
        hi = W2 + 10 if x1 is None else x1
        box = box & (B.Pos((lo + hi) / 2, 0, z0 - 1) * B.Box(hi - lo, 2 * W2 + 20, z1 - z0 + 2, align=MIN))
    return box


def xbox(x0, x1, y0, y1, z0, z1):
    return B.Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * B.Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def switch_xy():
    a = math.radians(L["pan_switch_deg"])
    return L["pan_switch_r"] * math.cos(a), L["pan_switch_r"] * math.sin(a)


def switch_place(z):
    """Switch-local frame (length along x, roller toward decreasing pan angle) at the switch centre."""
    sx, sy = switch_xy()
    return B.Pos(sx, sy, z) * B.Rot(0, 0, L["pan_switch_deg"] - 90.0)


def psu_hole_xy():
    """PSU bottom M3 holes (Mean Well drawing): along x from the terminal end, across y from the LED edge (-y)."""
    return [(PSU_X[0] + x, PSU_Y[0] + PSU_LRS150["bottom_m3_y"]) for x in PSU_LRS150["bottom_m3_x"]]


def boss_keepout(bosses=None):
    k = None
    for x, y in (bosses or BOSSES + BAY_BOSSES):
        c = B.Pos(x, y, -1) * B.Cylinder(5.6, 200, align=MIN)
        k = c if k is None else k + c
    return k


def ribbon_xy(r):
    a = math.radians(L["ribbon_deg"])
    return r * math.cos(a), r * math.sin(a)


RIB_CLAMP = (L["chan_in_r"] + L["ribbon_t"] + 0.5, L["chan_in_r"] + L["ribbon_t"] + 8.5)   # radial span of the deck clamp


def seam_window():
    y0, y1, z0, z1 = WINDOW
    return xbox(SEAM - WALL - 1, SEAM + WALL + 1, y0, y1, z0 - 1, z1)


def tie_anchor(x, y):
    """Block on the deck underside with a 4 x 2 slot for a zip tie (along x)."""
    a = xbox(x - 5, x + 5, y - 6, y + 6, Z_DECK0 - 7.0, Z_DECK0 + 0.01)
    return a - xbox(x - 6, x + 6, y - 2.0, y + 2.0, Z_DECK0 - 5.0, Z_DECK0 - 3.0)


def shell():
    """Front case: walls + deck, rear wall at the seam with the window; printed deck-down."""
    s = footprint(0, Z_FLOOR, Z_DECK1, x0=SEAM) - footprint(WALL, Z_FLOOR - 1, Z_DECK0, x0=SEAM + WALL)
    for x, y in BOSSES:
        s += B.Pos(x, y, Z_FLOOR) * B.Cylinder(5.0, Z_DECK0 - Z_FLOOR + 0.01, align=MIN)
        s -= F.insert((x, y, Z_FLOOR), into=(0, 0, 1))
    for x, y in ANCHORS:
        s += tie_anchor(x, y)
    s = s & footprint(0, Z_FLOOR - 1, Z_DECK1 + 1, x0=SEAM)
    s -= seam_window()
    for y, z in SEAM_SCREWS:                                                     # M3 x 10 from inside into the bay
        s -= F.screw((SEAM + WALL, y, z), into=(-1, 0, 0), length=WALL + 1, head_depth=0.0)
    s -= B.Pos(0, 0, Z_DECK1) * C.ground_cuts()
    for dx in (-8.0, 8.0):
        s -= switch_place(Z_DECK1) * F.insert((dx, 0, 0), into=(0, 0, -1), kind={"hole": 4.0, "depth": 4.0})
    s -= switch_place(Z_DECK1 + 1) * F.cyl(4.0, L["deck_t"] + 2)                # pan switch leads down
    # pan ribbon: down through the deck beside the housing, clamp screwed into the deck (D12b)
    a = L["ribbon_deg"]
    rx, ry = ribbon_xy(L["chan_in_r"] + L["ribbon_t"] / 2 + 0.25)
    s -= B.Pos(rx, ry, Z_DECK0 - 1) * B.Rot(0, 0, a) * B.Box(L["ribbon_t"] + 1.0, L["ribbon_h"] + 2.0, L["deck_t"] + 2, align=MIN)
    for dt in (-7.0, 7.0):
        cx, cy = ribbon_xy((RIB_CLAMP[0] + RIB_CLAMP[1]) / 2)
        t = math.radians(a + 90)
        s -= F.insert((cx + dt * math.cos(t), cy + dt * math.sin(t), Z_DECK1), into=(0, 0, -1), kind={"hole": 4.0, "depth": 4.0})
    return s


def bay():
    """Rear case: walls + deck, front wall at the seam with the window, AC inlet + USB in the rear wall."""
    s = footprint(0, Z_FLOOR, Z_DECK1, x1=SEAM) - footprint(WALL, Z_FLOOR - 1, Z_DECK0, x1=SEAM - WALL)
    for x, y in BAY_BOSSES:
        s += B.Pos(x, y, Z_FLOOR) * B.Cylinder(5.0, Z_DECK0 - Z_FLOOR + 0.01, align=MIN)
        s -= F.insert((x, y, Z_FLOOR), into=(0, 0, 1))
    for y, z in SEAM_SCREWS:
        s += B.Pos(SEAM - WALL + 0.01, y, z) * B.Rot(0, -90, 0) * B.Cylinder(4.5, 6.0, align=MIN)
    s = s & footprint(0, Z_FLOOR - 1, Z_DECK1 + 1, x1=SEAM)
    s -= seam_window()
    for y, z in SEAM_SCREWS:
        s -= F.insert((SEAM, y, z), into=(-1, 0, 0))
    s -= B.Pos(X_REAR - 1, INLET_Y, INLET_Z) * B.Box(WALL + 2, AC_INLET["body_h"] + 0.6, AC_INLET["body_w"] + 0.6,
                                                    align=(B.Align.MIN, B.Align.CENTER, B.Align.CENTER))
    xc, yc = BOARDS["xiao"][:2]
    s -= xbox(X_REAR - 1, X_REAR + WALL + 1, yc - 6.0, yc + 6.0, Z_FLOOR + TRAY_T + 1.0, Z_FLOOR + TRAY_T + 9.0)   # USB
    for y in (-40.0, -20.0):                                                      # vents over the drivers
        s -= xbox(ROW_A - 12, ROW_A + 12, y - 1.5, y + 1.5, Z_DECK0 - 1, Z_DECK1 + 1)
    return s


def ribbon_clamp():
    """Deck clamp: the ribbon stands between this block's inner face and the housing (gap = ribbon + 0.5,
    take up with 0.5 mm foam); 2 x M3 into deck inserts. Tangential width 22, 16 tall."""
    r0, r1 = RIB_CLAMP
    blk = B.Pos((r0 + r1) / 2, 0, Z_DECK1) * B.Box(r1 - r0, 22.0, L["ribbon_h"] + 2.0, align=MIN)
    for dt in (-7.0, 7.0):
        blk -= F.screw(((r0 + r1) / 2, dt, Z_DECK1 + L["ribbon_h"] + 2.0), length=L["ribbon_h"] + 3, head_depth=3.0)
    return B.Rot(0, 0, L["ribbon_deg"]) * blk


def switch_post():
    """Separate post (keeps the shell's deck face flat for printing), screwed into the deck; Ø4 lead hole."""
    p = B.Pos(0, 0, 0) * B.Box(SWITCH_SS["body"][0] + 6.0, 8.0, SWITCH_POST_H, align=MIN)
    for dx in (-8.0, 8.0):
        p -= F.screw((dx, 0, SWITCH_POST_H), length=SWITCH_POST_H + 1, head_depth=3.0)
    for dx in (-4.75, 4.75):
        p -= F.self_tap((dx, 0, SWITCH_POST_H), depth=6.0)
    p -= F.cyl(4.0, SWITCH_POST_H + 2, at=(0, 0, SWITCH_POST_H + 1))
    return switch_place(Z_DECK1) * p


def mains_hood():
    """Hood (2 walls, top, open at the bottom) over the AC inlet's back, its leads and the PSU's AC pins 1-3.
    Tall in the bay (round the standing inlet), low over the PSU; it reaches through the seam window."""
    (x0, x1), (y0, y1), (zl, zh) = HOOD_X, HOOD_Y, HOOD_Z
    xs = SEAM - WALL - 0.5                                                        # tall part ends at the bay's front wall
    hood = xbox(x0, xs, y0, y1, Z_FLOOR, zh) + xbox(xs - 0.01, x1, y0, y1, Z_FLOOR, zl)
    hood -= xbox(x0 - 1, xs - HOOD_W, y0 + HOOD_W, y1 - HOOD_W, Z_FLOOR - 1, zh - HOOD_W)
    hood -= xbox(xs - HOOD_W - 0.01, x1 - HOOD_W, y0 + HOOD_W, y1 - HOOD_W, Z_FLOOR - 1, zl - HOOD_W)
    hood -= xbox(PSU_X[0] - 0.5, PSU_X[1], PSU_Y[0] - 0.5, PSU_Y[1] + 0.5, Z_FLOOR - 1, L["psu_top"] + 0.5)
    hood -= xbox(SEAM - WALL - 0.5, SEAM + WALL + 0.5, y0 - 1, y1 + 1, WINDOW[3] - 0.01, zh + 1)   # under the window top
    for x, y in HOOD_SCREWS:
        hood += xbox(x - 4, x + 4, y - 4 + HOOD_W, y1 - HOOD_W + 0.01, Z_FLOOR, Z_FLOOR + 8.0)
        hood -= F.self_tap((x, y, Z_FLOOR), into=(0, 0, 1), depth=7.0)
    return (hood & footprint(WALL + 0.4, -1, 200)) - boss_keepout()


def floor():
    """Front floor plate."""
    f = footprint(0, 0, Z_FLOOR, x0=SEAM)
    for x, y in BOSSES:
        f -= F.screw((x, y, 0), into=(0, 0, 1), length=Z_FLOOR + 1, head_depth=2.0)
    for x, y in psu_hole_xy():
        f -= F.screw((x, y, 0), into=(0, 0, 1), length=Z_FLOOR + 1, head_depth=1.5)
    return f


def bay_floor():
    f = footprint(0, 0, Z_FLOOR, x1=SEAM)
    for x, y in BAY_BOSSES:
        f -= F.screw((x, y, 0), into=(0, 0, 1), length=Z_FLOOR + 1, head_depth=2.0)
    for x, y in TRAY_SCREWS + HOOD_SCREWS:
        f -= F.screw((x, y, 0), into=(0, 0, 1), length=Z_FLOOR + 1, head_depth=1.5)
    return f


def board_tray():
    x0, x1 = TRAY_X
    y0, y1 = TRAY_Y
    t = xbox(x0, x1, y0, y1, Z_FLOOR, Z_FLOOR + TRAY_T)
    t = B.safe_fillet(t, B.vertical_edges(t), 4.0)
    t = (t & footprint(WALL + 0.4, -1, 200)) - boss_keepout()
    for xc, yc, sx, sy, _ in BOARDS.values():
        t -= B.Pos(xc, yc, Z_FLOOR + TRAY_T - 1.0) * B.Box(sx + 0.6, sy + 0.6, 1.01, align=MIN)
    for x, y in TRAY_SCREWS:
        t -= F.insert((x, y, Z_FLOOR), into=(0, 0, 1), kind={"hole": 4.0, "depth": 2.5})
    return t


def bought():
    g = {"psu": B.Pos(PSU_X[1], PSU_Y[0], Z_FLOOR) * B.Rot(0, 0, 90) * D.psu(),
         "ac_inlet": B.Pos(X_REAR, INLET_Y, INLET_Z) * D.ac_inlet(),
         "pan_switch": switch_place(Z_DECK1 + SWITCH_POST_H) * D.switch()}
    for name, (xc, yc, bx, by, h) in BOARDS.items():
        g[name] = B.Pos(xc, yc, Z_FLOOR + TRAY_T - 1.0) * B.Pos(0, 0, h / 2) * B.Box(bx, by, h)
    return g


def ribbon(span_deg=180.0):
    """Viewer dummy of the pan ribbon at pan 0 (D12b): inner run on the housing from the deck clamp, U-turn,
    outer run back along the skirt to its tab. Not used in the clash sweeps (it changes shape with pan)."""
    t, h, z0 = L["ribbon_t"], L["ribbon_h"], Z_DECK1 + 0.5
    ri, ro = L["chan_in_r"], L["chan_out_r"]
    a0 = L["ribbon_deg"]

    def sector(r0, r1):
        ring = B.Pos(0, 0, z0) * B.Cylinder(r1, h, align=MIN) - B.Pos(0, 0, z0 - 1) * B.Cylinder(r0, h + 2, align=MIN)
        wedge = B.Pos(0, 0, z0 - 1) * B.Box(400, 400, h + 2, align=(B.Align.MIN, B.Align.MIN, B.Align.MIN))
        half = ring & wedge                                                     # 90 deg quadrant (x, y >= 0)
        out = None
        for k in range(int(span_deg // 90)):
            q = B.Rot(0, 0, a0 + 90 * k) * half
            out = q if out is None else out + q
        return out

    r = sector(ri, ri + t) + sector(ro - t, ro)
    rc, ru = (ri + ro) / 2, (ro - ri - t) / 2
    u = B.Pos(rc, 0, z0) * (B.Cylinder(ru + t / 2, h, align=MIN) - B.Pos(0, 0, -1) * B.Cylinder(ru - t / 2, h + 2, align=MIN))
    u = u & B.Pos(rc, 0, z0 - 1) * B.Box(50, 50, h + 2, align=(B.Align.CENTER, B.Align.MIN, B.Align.MIN))
    return r + B.Rot(0, 0, a0 + span_deg) * u


PRINTED = {"shell": shell, "floor": floor, "bay": bay, "bay_floor": bay_floor, "board_tray": board_tray,
           "mains_hood": mains_hood, "switch_post": switch_post, "ribbon_clamp": ribbon_clamp}


def inside_corner(x, y, inset):
    """Margin of point (x, y) inside the whole outline inset by `inset` (negative = outside)."""
    hy = W2 - inset
    xa, xb = X_REAR + inset, W2 - inset
    rc = max(L["base_corner_r"] - inset, 1.0)
    cx = xb - rc if x > (xa + xb) / 2 else xa + rc
    ay = abs(y)
    if ((x > xb - rc) or (x < xa + rc)) and ay > hy - rc:
        return rc - math.hypot(x - cx, ay - (hy - rc))
    return min(xb - x, x - xa, hy - ay)



def _tray_screw_check():
    for x, y in TRAY_SCREWS:
        for xc, yc, bx, by, _ in BOARDS.values():
            B.wall_check("tray screw clear of the boards", max(abs(x - xc) - bx / 2, abs(y - yc) - by / 2) - 2.5, 0.5)


def checks():
    for x in PSU_X:
        for y in PSU_Y:
            B.wall_check("PSU corner inside the front case wall", min(inside_corner(x, y, WALL), x - (SEAM + WALL)), 1.0)
    for x, y in BOSSES:
        B.wall_check("PSU clear of the corner bosses (y)", abs(y) - 5.0 - PSU_Y[1], 1.0)
    B.wall_check("PSU terminals to the seam window (wire bend room)", PSU_X[0] - (SEAM + WALL), 3.0)
    B.wall_check("hood wall between AC pin 3 and DC pin 4 (y)", min(pin_y(3) - 3.1 - (HOOD_Y[0] + HOOD_W),
                                                                    HOOD_Y[0] - (pin_y(4) + 3.1)), 0.5)   # M3.5 screw heads Ø6.2
    B.wall_check("hood covers AC pin 1 (y)", HOOD_Y[1] - HOOD_W - (pin_y(1) + 3.1), 1.0)
    B.wall_check("hood inside the seam window (y)", WINDOW[1] - HOOD_Y[1], 1.0)
    B.wall_check("hood low part under the window top", WINDOW[3] - HOOD_Z[0], 2.0)
    B.wall_check("hood tall part under the deck", Z_DECK0 - HOOD_Z[1], 1.0)
    B.wall_check("inlet inside the hood (y)", min(INLET_Y - AC_INLET["body_h"] / 2 - (HOOD_Y[0] + HOOD_W),
                                                  (HOOD_Y[1] - HOOD_W) - (INLET_Y + AC_INLET["body_h"] / 2)), 3.0)
    B.wall_check("inlet in the straight rear wall (y)", (W2 - L["base_corner_r"]) - (abs(INLET_Y) + AC_INLET["body_h"] / 2), 1.0)
    B.wall_check("inlet body inside the bay (x)", (SEAM - WALL) - (X_REAR + AC_INLET["depth"]), 10.0)
    B.wall_check("pan motor body above the PSU", L["z_deck"] + L["red_motor_bottom"] - L["psu_top"], 2.0)
    B.wall_check("pan switch outside the ribbon skirt", L["pan_switch_r"] - 4.0 - (L["chan_out_r"] + L["skirt_t"]), 1.0)
    B.wall_check("front case fits the A1 mini bed", 180.0 - L["base_w"], 2.0)
    B.wall_check("bay fits the A1 mini bed", 180.0 - (SEAM - X_REAR), 2.0)
    B.wall_check("DC pins face the tray (y)", min(pin_y(4), pin_y(7)) - TRAY_Y[0], 10.0)
    B.wall_check("DC pins face the tray (y, hood side)", TRAY_Y[1] - max(pin_y(4), pin_y(7)), 0.0)
    B.wall_check("DC pins to the tray front edge (x, <= 25 by spec)", 25.0 - (PSU_X[0] - TRAY_X[1]), 0.0)
    for xc, yc, bx, by, _ in BOARDS.values():
        for dx in (-1, 1):
            for dy in (-1, 1):
                x, y = xc + dx * bx / 2, yc + dy * by / 2
                B.wall_check("board on the tray", min(x - TRAY_X[0], TRAY_X[1] - x, y - TRAY_Y[0], TRAY_Y[1] - y), 1.0)
    bl = list(BOARDS.values())
    for i in range(len(bl)):
        for j in range(i + 1, len(bl)):
            a, b = bl[i], bl[j]
            gx = abs(a[0] - b[0]) - (a[2] + b[2]) / 2
            gy = abs(a[1] - b[1]) - (a[3] + b[3]) / 2
            B.wall_check("boards apart on the tray", max(gx, gy), 3.0)
    _tray_screw_check()
    for x, y in ANCHORS:
        B.wall_check("tie anchor clear of the pan stepper", max(abs(x), abs(y)) - 20.0 - 5.0, 3.0)
    print("base: %.0f x %.0f, PSU AC pins y %.1f..%.1f / DC pins y %.1f..%.1f, tray x %.0f..%.0f y %.0f..%.0f" %
          (W2 - X_REAR, 2 * W2, pin_y(3), pin_y(1), pin_y(7), pin_y(4), *TRAY_X, *TRAY_Y))


def main():
    checks()
    out = os.path.join(HERE, "out", "turret")
    os.makedirs(out, exist_ok=True)
    for name, fn in PRINTED.items():
        B.export_verified(fn(), os.path.join(out, "%s__%s.stl" % (COMPONENT, name)), "%s/%s" % (COMPONENT, name))
    print("%s: OK" % COMPONENT)


if __name__ == "__main__":
    main()

