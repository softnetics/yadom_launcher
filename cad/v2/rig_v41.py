"""Spike 3.1 / 3.3 test rig v41: v39 with every fastener modelled and checked, and no M3 x 50.

Same launcher as v39 (tyre D, fixed gap 13.52, skew 0/15/20/25 by dowel). Changed after the 2026-12-22 fastener audit:
- Skew clamp: 4 x M3x10 per wheel instead of 2 x M3x50. Two go in through the carrier's own bore and pull it onto the
  inner cheek (nut in the cheek's channel; long 2.5 mm hex key from outside); two go through the outer cheek into
  inserts in the carrier. Both cheeks still hold the carrier.
- Saddle: the fourth foot insert sits in a lug, not in the 5 mm cheek.
- Solenoid cradle: 8 mm walls, rear stop, screwed from below; flat strap.
- Deck lap joint: outside the cradle, 4 x M3x10 + nut. Stands: screws from above, square to the tilted deck.
- Insert holes: M3x6x5 (OD 5) in Ø4.4 x 8 (9 where there is room), M3x3x4 (OD 4) in Ø3.5 x 4. The depth holds all the
  plastic the insert can push down: insert_depth(), checked in checks().

FASTENERS lists every screw; audit() puts each one into the assembled rig and checks: nothing in its way, plastic under
the head, plastic round the insert, thread length, and a free path for the hex key.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B
from purchased import M3, M5, SOLENOID_JF0826B, DOWEL_4
import rig_v39 as V
import spike_helix as S
import tyre_coupon as TC
import wheel as W

MIN = S.MIN
_box, _polar = S._box, S._polar
INS5 = {"hole": 4.4, "depth": 8.0, "od": 5.0, "len": 6.0, "name": "M3x6x5"}
INS4 = {"hole": 3.5, "depth": 4.0, "od": 4.0, "len": 3.0, "name": "M3x3x4"}
INS5D = dict(INS5, depth=9.0)              # rail, stands, strap: plenty of plastic below


def insert_depth(ins):
    """Hole depth that takes the whole displaced ring of plastic under the insert (worst case: none goes into the knurl)."""
    return ins["len"] * (ins["od"] / ins["hole"]) ** 2


HEAD_H, NUT_H = 3.0, 2.4
WASHER = 0.5                               # DIN 125 M3 (OD 7) under the outer clamp heads: they sit across a slot
CB = 3.0                                   # counterbore depth: M3 head flush

P = dict(V.P)
P.update({"feed_y": (-32.0, 32.0)})
D = V.derive(P)
TOP, BOT = D["deck_top"], D["deck_bot"]

G = dict(S.G)
G.update({"inner_x": (-33.0, 30.0), "web_r": (24.0, 35.0), "bolts": (), "foot_inserts": ()})
INNER = S.G["bolts"]                       # (x, z) of the two inner clamp screws in the carrier
INNER_SEAT = -11.4                         # y of the head seat inside the carrier bore
OUTER = ((29.0, 62.0), (27.0, -16.0))      # (r, phi) of the two outer clamp screws
PAD_R = 4.8
NUT_CH, NUT_END = M3["nut_af"] + 0.5, 1.5      # nut channel: width (a flat nut in an R33 arc needs +0.2), degrees past the slot for its corners
FOOT = ((19.0, 0.0), (-19.0, 0.0), (-19.0, 20.0), (30.0, 29.7))
LUG = (25.0, 35.0, 25.2, 34.6, 9.5)        # x0, x1, y0, y1, height
LAP = [(x, y) for x in (-100.0, -90.0) for y in (-27.0, 27.0)]
STAND_XY = [(x, y) for x in (-75.0, 50.0) for y in (-58.5, 58.5)]
RAIL_X = S.rail_screw_x(P)

FX, FY, FZ = SOLENOID_JF0826B["frame"]
CL = P["sol_clear"]
SX0, SX1 = D["sol_x"]
CR_W = 8.0                                 # cradle side wall: holds an OD 5 insert
CR_Y = FY / 2 + CL + CR_W
CR_TOP = FZ / 2 - 0.3                      # strap lands on the solenoid, 0.3 before the walls
CR_SCREWS = [(x, y) for x in (-134.0, -111.0) for y in (-12.0, 12.0)]
STRAP_T = 4.0
LEAD = SOLENOID_JF0826B["lead_exit"]
LEAD_WIN = (SX1 - 14.0, 10.5)                # strap opening for the leads: x to the front edge, |y| <
STRAP_SCREWS = [(x, s * (CR_Y - CR_W / 2)) for x in (SX0 + 7.0, SX1 - 7.0) for s in (-1, 1)]


def zhole(x, y, z0, z1, d):
    return B.Pos(x, y, z0) * B.Cylinder(d / 2, z1 - z0, align=MIN)


def yhole(x, z, y0, y1, d):
    return B.Pos(x, y0, z) * B.Rot(-90, 0, 0) * B.Cylinder(d / 2, y1 - y0, align=MIN)


# ---------------------------------------------------------------- printed parts
def carrier():
    c = S.carrier(P, G)
    y1 = G["ear_y"][1]
    x, z = _polar(*OUTER[1])
    c += yhole(x, z, G["half_w"] - 0.01, y1, 2 * PAD_R)
    for x, z in INNER:
        c -= yhole(x, z, INNER_SEAT, y1 + 1, M3["cbore"])
        c -= yhole(x, z, -G["half_w"] - 1, INNER_SEAT + 0.01, M3["clear"])
    for r, ph in OUTER:
        x, z = _polar(r, ph)
        c -= yhole(x, z, y1 - INS5["depth"], y1 + 1, INS5["hole"])
    return c


def saddle():
    s = S.saddle(TOP, P, G)
    x0, x1, y0, y1, h = LUG
    s += _box(x0, x1, y0, y1, TOP, TOP + h)
    iy0, iy1 = G["inner_y"]
    cy0, cy1 = G["cheek_y"]
    tm = max(S.THETAS)
    for x, z in INNER:
        r, ph = math.hypot(x, z), math.degrees(math.atan2(x, -z))
        s -= S._arc_slot_y(r, M3["clear"], ph - tm, ph, iy0 - 1, iy1 + 0.02)
        s -= S._arc_slot_y(r, NUT_CH, ph - tm - NUT_END, ph + NUT_END, iy0 - 1, iy0 + G["nut_channel"])
        s -= S._arc_slot_y(r, M3["clear"], ph - tm, ph, cy0 - 0.02, cy1 + 1)          # key passes here
    for r, ph in OUTER:
        s -= S._arc_slot_y(r, M3["clear"], ph - tm, ph, cy0 - 0.02, cy1 + 1)
    for x, y in FOOT:
        s -= zhole(x, y, TOP - 1, TOP + INS5["depth"], INS5["hole"])
    return s


def foot_world():
    return [(x, D["a_y"] + y) for x, y in FOOT] + [(-x, D["b_y"] - y) for x, y in FOOT]


def deck():
    dk = _box(*P["deck_x"], *P["deck_y"], BOT, TOP)
    dk += _box(*P["tongue_x"], *P["feed_y"], BOT, BOT + P["deck_t"] / 2)
    for x, y in foot_world() + [(x, 0.0) for x in RAIL_X]:
        dk -= zhole(x, y, BOT - 1, TOP + 1, M3["clear"]) + zhole(x, y, BOT - 1, BOT + CB, M3["cbore"])
    for x, y in LAP:
        dk -= zhole(x, y, BOT - 1, TOP + 1, M3["clear"])
    for x, y in STAND_XY:                                                  # from above into the stand
        dk -= zhole(x, y, BOT - 1, TOP + 1, M3["clear"]) + zhole(x, y, TOP - CB, TOP + 1, M3["cbore"])
    return dk


def feed_deck():
    f = _box(*P["feed_x"], *P["feed_y"], BOT, TOP)
    f -= _box(P["tongue_x"][0] - 0.2, P["tongue_x"][1] + 1, P["feed_y"][0] - 1, P["feed_y"][1] + 1, BOT - 1, BOT + P["deck_t"] / 2 + 0.2)
    for x, y in LAP:
        f -= zhole(x, y, BOT - 1, TOP + 1, M3["clear"])
    for x, y in CR_SCREWS:
        f -= zhole(x, y, BOT - 1, TOP + 1, M3["clear"]) + zhole(x, y, BOT - 1, BOT + CB, M3["cbore"])
    return f


def rail():
    r = S.rail(P)
    for x in RAIL_X:
        r -= zhole(x, 0, TOP - 1, TOP + INS5D["depth"], INS5D["hole"])
    return r


def sol_cradle():
    zb = -FZ / 2 - CL
    back = SX0 - CL - 4.0
    c = _box(back, SX1 + 3.0, -CR_Y, CR_Y, TOP, CR_TOP)
    c += _box(-140.0, back + 0.01, -17.0, 17.0, TOP, TOP + 10.0)                # rear foot
    c -= _box(SX0 - CL, SX1 + CL, -FY / 2 - CL, FY / 2 + CL, zb, 30.0)          # solenoid pocket, 4 mm rear stop behind it
    pr = SOLENOID_JF0826B["pull_d"] / 2 + 0.5
    c -= _box(back - 1, SX0, -pr, pr, -pr, 30.0)                                # spring end, open on top
    c -= B.Pos(SX1 + 1.5, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(SOLENOID_JF0826B["push_d"] / 2 + 1.0, 5.0)
    c -= _box(SX1 - 1, SX1 + 4, -SOLENOID_JF0826B["push_d"] / 2 - 1.0, SOLENOID_JF0826B["push_d"] / 2 + 1.0, 0, 30)   # drops in from above
    for x, y in CR_SCREWS:
        c -= zhole(x, y, TOP - 1, TOP + INS5["depth"], INS5["hole"])
    for x, y in STRAP_SCREWS:
        c -= zhole(x, y, CR_TOP - INS5D["depth"], CR_TOP + 1, INS5D["hole"])
    return c


def sol_strap():
    z0 = FZ / 2
    s = _box(SX0 + 2.0, SX1 - 2.0, -CR_Y, CR_Y, z0, z0 + STRAP_T)
    for x, y in STRAP_SCREWS:
        s -= zhole(x, y, z0 - 1, z0 + STRAP_T + 1, M3["clear"])
    s -= _box(LEAD_WIN[0], SX1, -LEAD_WIN[1], LEAD_WIN[1], z0 - 1, z0 + STRAP_T + 1)                 # leads come up here
    return s


def lead_zone():
    """Where the leads leave the solenoid's top open face, and the room they need (purchased lead_exit)."""
    return _box(SX1 - LEAD["x_from_push_plate"][1], SX1 - LEAD["x_from_push_plate"][0], -LEAD["y"], LEAD["y"], FZ / 2 - 0.01, FZ / 2 + LEAD["room"])


def leads():
    """The two leads as drawn: up out of the face 7 mm from the push-end plate, then back over the strap and the cradle."""
    r, x, z1, x1 = LEAD["od"] / 2, SX1 - 7.0, FZ / 2 + 8.0, SX0 - CL - 30.0
    w = None
    for y in (-1.0, 1.0):
        s = B.Pos(x, y, FZ / 2 - 1.0) * B.Cylinder(r, z1 - FZ / 2 + 1.0, align=MIN) + B.Pos(x, y, z1) * B.Sphere(r)
        s += B.Pos(x1, y, z1) * B.Rot(0, 90, 0) * B.Cylinder(r, x - x1, align=MIN)
        w = s if w is None else w + s
    return w


def lead_check(theta, angle=15):
    z = lead_zone()
    return ["theta %d: solenoid leads blocked by %s" % (theta, n) for n, s in parts(theta, angle).items()
            if n not in ("solenoid", "sol_leads") and (z & s).volume > 0.2]


def stand(angle):
    """Lies under one long edge of the deck. Its frame = the deck's frame turned by the angle; the insert holes are
    square to the slope and at the deck's own pitch. Origin: rear end of the slope's foot, y = centre."""
    t = math.radians(angle)
    L = P["deck_x"][1] - P["deck_x"][0]
    h0 = 8.0 + (P["deck_x"][0] - P["feed_x"][0]) * math.sin(t)                 # feed deck and lap nuts clear the table
    with B.BuildPart() as bp:
        with B.BuildSketch(B.Plane.XZ):
            B.Polygon((0, 0), (L * math.cos(t), 0), (L * math.cos(t), h0 + L * math.sin(t)), (0, h0), align=None)
        B.extrude(amount=7.5, both=True)
    r = bp.part
    for x in sorted({x for x, _ in STAND_XY}):
        s = x - P["deck_x"][0]
        r -= B.Pos(s * math.cos(t), 0, h0 + s * math.sin(t)) * B.Rot(0, -angle, 0) * \
            B.Pos(0, 0, -INS5D["depth"]) * B.Cylinder(INS5D["hole"] / 2, INS5D["depth"] + 5, align=MIN)
    return r


def stand_world(angle, y):
    """The stand brought into the deck's frame (the deck stays level, the table tilts)."""
    t = math.radians(angle)
    h0 = 8.0 + (P["deck_x"][0] - P["feed_x"][0]) * math.sin(t)
    return B.Pos(P["deck_x"][0], y, BOT) * B.Rot(0, angle, 0) * B.Pos(0, 0, -h0) * stand(angle)


def cap():
    """Hub cap 3 mm thick, so an M3x6 fits the M3x3x4 insert."""
    return W.build_cap(dict(TC.hub_d_params(), cap_t=3.0))


def cap_xy():
    r = W.P["screw_r"]
    return [(r * math.cos(math.radians(120 * i + 30)), r * math.sin(math.radians(120 * i + 30))) for i in range(3)]


def hub():
    h = TC.hub_d()
    z1 = W.derive(TC.hub_d_params())["hub_h"]
    for x, y in cap_xy():
        h += zhole(x, y, z1 - 4.0, z1, 4.2)                                   # refill the Ø4.0 holes
        h -= zhole(x, y, z1 - INS4["depth"], z1 + 1, INS4["hole"])
    return h


# ---------------------------------------------------------------- assembly
def seat(side):
    return S.seat_place(side, P)


def parts(theta, angle=15):
    g = {"deck": deck(), "feed_deck": feed_deck(), "rail": rail(), "sol_cradle": sol_cradle(), "sol_strap": sol_strap(),
         "solenoid": S.solenoid_dummy(P), "sol_leads": leads(), "round": S.round_part(p=P)}
    for y in (-58.5, 58.5):
        g["stand%+.0f" % y] = stand_world(angle, y)
    sa, ca, h, c = saddle(), carrier(), hub(), cap()
    zh = W.derive(TC.hub_d_params())["hub_h"]
    ring = B.Cylinder(22.5, W.P["tyre_w"], align=MIN) - B.Cylinder(16.0, W.P["tyre_w"], align=MIN)
    for sd in "AB":
        m = S.motor_frame(sd, theta, 0.0, P)
        w = m * B.Pos(0, 0, D["hub_z_in_motor"])
        g["saddle" + sd] = seat(sd) * sa
        g["carrier" + sd] = seat(sd) * B.Rot(0, theta, 0) * ca
        g["motor" + sd] = m * S.motor_dummy()
        g["hub" + sd] = w * h
        g["cap" + sd] = w * B.Pos(0, 0, zh) * c
        g["tyre" + sd] = w * B.Pos(0, 0, W.derive()["tyre_z0"]) * ring
        g["pin" + sd] = S.pin_world(sd, theta, 0.0, P)
    return g


def fasteners(theta, angle=15):
    """name, what, length, frame (z = 0 under the head, screw runs to -z), kind, holder part, clamped parts, grip to the thread, key path."""
    up = B.Rot(180, 0, 0)                                                      # driven from below
    out = []

    def add(name, spot, length, loc, thread, holder, head_on, grip, key):
        out.append(dict(name=name, spot=spot, len=length, loc=loc, thread=thread, holder=holder, head_on=head_on, grip=grip, key=key))
    for k, (x, y) in enumerate(foot_world()):
        add("saddle foot", "deck -> saddle", 8, B.Pos(x, y, BOT + CB) * up, INS5, "saddle" + "AB"[k // 4], "deck", 3.0, 40)
    for x in RAIL_X:
        add("rail", "deck -> rail", 8, B.Pos(x, 0, BOT + CB) * up, INS5, "rail", "deck", 3.0, 40)
    for x, y in CR_SCREWS:
        add("cradle foot", "feed_deck -> sol_cradle", 8, B.Pos(x, y, BOT + CB) * up, INS5, "sol_cradle", "feed_deck", 3.0, 40)
    for x, y in STRAP_SCREWS:
        add("strap", "sol_strap -> sol_cradle", 10, B.Pos(x, y, FZ / 2 + STRAP_T), INS5, "sol_cradle", "sol_strap", STRAP_T + 0.3, 40)
    for x, y in LAP:
        add("lap", "feed_deck + deck, nut below", 10, B.Pos(x, y, TOP), "nut", None, "feed_deck", P["deck_t"], 40)
    for x, y in STAND_XY:
        add("stand", "deck -> stand", 8, B.Pos(x, y, TOP - CB), INS5, "stand%+.0f" % y, "deck", 3.0, 30)
    toward_in = B.Rot(-90, 0, 0)                                               # local -z -> -y
    for sd in "AB":
        f = seat(sd) * B.Rot(0, theta, 0)
        for x, z in INNER:
            add("clamp inner", "carrier -> inner cheek, nut in channel", 10, f * B.Pos(x, INNER_SEAT, z) * toward_in, "nut", None,
                "carrier" + sd, (INNER_SEAT + G["half_w"]) + 0.2 + (6.0 - G["nut_channel"]), 60)
        for r, ph in OUTER:
            x, z = _polar(r, ph)
            add("clamp outer", "outer cheek -> carrier", 10, f * B.Pos(x, G["cheek_y"][1] + WASHER, z) * toward_in, INS5, "carrier" + sd, "saddle" + sd, 5.2 + WASHER, 40)
        w = S.motor_frame(sd, theta, 0.0, P)
        for k in range(4):                                                     # 16 x 16 square
            a = math.radians(45 + 90 * k)
            add("motor", "carrier -> motor", 8, w * B.Pos(11.314 * math.cos(a), 11.314 * math.sin(a), -G["seat_t"]) * up, "motor", None, "carrier" + sd, 5.0, 0)
        zc = D["hub_z_in_motor"] + W.derive(TC.hub_d_params())["hub_h"]
        for x, y in cap_xy():
            add("hub cap", "cap -> hub", 6, w * B.Pos(x, y, zc + 3.0), INS4, "hub" + sd, "cap" + sd, 3.0, 25)
    return out


def _hex(af, h, d):
    """Hex nut, z 0..h, one pair of flats square to x."""
    big = _box(-af / 2, af / 2, -af, af, 0, h)
    return (big & B.Rot(0, 0, 60) * big & B.Rot(0, 0, 120) * big) - B.Pos(0, 0, -1) * B.Cylinder(d / 2, h + 2, align=MIN)


def bolt(length):
    """DIN 912 M3: z = 0 under the head, screw to -z, 2.5 mm hex socket."""
    b = B.Cylinder(2.75, HEAD_H, align=MIN) + B.Pos(0, 0, -length) * B.Cylinder(1.5, length, align=MIN)
    return b - B.Pos(0, 0, 1.5) * (_hex(2.5, 2, 0.01))


def insert(ins):
    """Heat-set insert, top face at z = 0; the two knurled bands have the full OD."""
    ln, ro = ins["len"], ins["od"] / 2
    i = B.Pos(0, 0, -ln) * B.Cylinder(ro - 0.3, ln, align=MIN)
    for z0, z1 in ((-ln * 0.95, -ln * 0.6), (-ln * 0.4, -ln * 0.05)):
        i += B.Pos(0, 0, z0) * B.Cylinder(ro, z1 - z0, align=MIN)
    return i - B.Pos(0, 0, -ln - 1) * B.Cylinder(1.5, ln + 2, align=MIN)


SHAPES = {
    "M3x6": lambda: bolt(6), "M3x8": lambda: bolt(8), "M3x10": lambda: bolt(10),
    INS5["name"]: lambda: insert(INS5), INS4["name"]: lambda: insert(INS4),
    "M3 nut": lambda: B.Pos(0, 0, -NUT_H) * _hex(5.5, NUT_H, 3.0), "M3 washer": lambda: B.Pos(0, 0, -WASHER) * ring(1.6, 3.5, 0, WASHER),
    "M5 nut": lambda: _hex(M5["nut_af"], M5["nut_h"], 5.0), "M5 washer": lambda: ring(2.6, 5.0, 0, M5["washer_t"]),
}


def hardware(theta, angle=15):
    """Every screw, insert, nut and washer as (kind, joint, loc, on): z of loc = out of the head; on = the part it leaves
    with when the rig is taken apart (screw/washer: part under the head, insert: part it is pressed into)."""
    out = []
    for f in fasteners(theta, angle):
        j, loc, th = f["name"], f["loc"], f["thread"]
        out.append(("M3x%d" % f["len"], j, loc, f["head_on"]))
        if j == "clamp outer":
            out.append(("M3 washer", j, loc, f["head_on"]))
        if isinstance(th, dict):
            out.append((th["name"], j, loc * B.Pos(0, 0, -f["grip"]), f["holder"]))
        elif th == "nut":
            turn = 0.0
            if j == "clamp inner":                                             # flats along the channel's walls
                p = loc.position - seat(f["head_on"][-1]).position
                x = p.X if f["head_on"][-1] == "A" else -p.X
                turn = math.degrees(math.atan2(-p.Z, x)) + theta
            on = "deck" if j == "lap" else "saddle" + f["head_on"][-1]
            out.append(("M3 nut", j, loc * B.Pos(0, 0, -f["grip"]) * B.Rot(0, 0, turn), on))
    for sd in "AB":
        w = S.motor_frame(sd, theta, 0.0, P) * B.Pos(0, 0, D["hub_z_in_motor"] + W.derive(TC.hub_d_params())["hub_h"])
        out.append(("M5 washer", "hub on motor", w, "hub" + sd))
        out.append(("M5 nut", "hub on motor", w * B.Pos(0, 0, M5["washer_t"]), "hub" + sd))
    return out


def hardware_clash(theta, angle=15):
    """The drawn nuts, washers and screws against the rig (a screw may be inside its own thread)."""
    g, bad = parts(theta, angle), []
    solid = {k: fn() for k, fn in SHAPES.items()}
    for kind, joint, loc, on in hardware(theta, angle):
        if kind in (INS5["name"], INS4["name"]):
            continue
        for pname, prt in g.items():
            if (joint == "motor" or joint == "hub on motor") and pname.startswith("motor"):
                continue
            v = (loc * solid[kind] & prt).volume
            if v > 0.3:
                bad.append("theta %d %s %s hits %s (%.1f mm3)" % (theta, joint, kind, pname, v))
    return bad


def labelled(theta, angle=15):
    """The whole rig with real tyres and every fastener, one named solid each."""
    g = parts(theta, angle)
    for sd, hand in (("A", "L"), ("B", "R")):
        g["tyre" + sd] = S.motor_frame(sd, theta, 0.0, P) * B.Pos(0, 0, D["hub_z_in_motor"] + W.derive()["tyre_z0"]) * TC.tyre_d(hand)
    out = []
    for name, shape in g.items():
        shape.label = name
        out.append(shape)
    solid, n = {k: fn() for k, fn in SHAPES.items()}, {}
    for kind, joint, loc, _ in hardware(theta, angle):
        k = "%s %s" % (joint, kind)
        n[k] = n.get(k, 0) + 1
        s = loc * solid[kind]
        s.label = "%s %d" % (k, n[k])
        out.append(s)
    return out


def ring(ri, ro, z0, z1):
    return B.Pos(0, 0, z0) * (B.Cylinder(ro, z1 - z0, align=MIN) - B.Pos(0, 0, -1) * B.Cylinder(ri, z1 - z0 + 2, align=MIN))


def audit(theta, angle=15):
    """Every fastener in the assembled rig. Returns the list of faults."""
    g, bad = parts(theta, angle), []
    for n, f in enumerate(fasteners(theta, angle)):
        tag = "theta %d %s #%d" % (theta, f["name"], n)
        L, loc, th, grip = f["len"], f["loc"], f["thread"], f["grip"]
        into = L - grip
        head = loc * B.Cylinder(2.75, HEAD_H, align=MIN)
        shank = loc * B.Pos(0, 0, -L) * B.Cylinder(1.5, L, align=MIN)
        solids = {"head": head, "shank": shank}
        if th == "nut":
            solids["nut"] = loc * ring(1.5, 2.75, -grip - NUT_H, -grip)        # AF 5.5
            if into < NUT_H - 0.05:
                bad.append("%s: nut only %.1f mm on the thread" % (tag, into))
        elif th == "motor":
            if not 2.5 <= into <= 4.0:
                bad.append("%s: %.1f mm into the motor" % (tag, into))
        else:
            if not 2.9 <= into <= th["depth"]:
                bad.append("%s: %.1f mm into a %.1f hole" % (tag, into, th["depth"]))
            wall = loc * ring(th["od"] / 2 + 0.05, th["od"] / 2 + 1.5, -grip - th["len"], -grip - 0.05)
            v = (wall & g[f["holder"]]).volume / wall.volume
            if v < 0.99:
                bad.append("%s: only %.0f %% of 1.5 mm plastic round the insert" % (tag, 100 * v))
        w = WASHER if f["name"] == "clamp outer" else 0.0
        if w:
            solids["washer"] = loc * ring(1.6, 3.5, -w, 0.0)
        seat_ring = loc * ring(1.75, 3.5 if w else 2.7, -w - 0.6, -w - 0.05)
        v = (seat_ring & g[f["head_on"]]).volume / seat_ring.volume
        if v < ({"clamp outer": 0.50, "motor": 0.60}.get(f["name"], 0.97)):      # these heads sit across a slot
            bad.append("%s: head on %.0f %% plastic" % (tag, 100 * v))
        if f["key"]:
            solids["key"] = loc * B.Pos(0, 0, HEAD_H) * B.Cylinder(1.45, f["key"], align=MIN)
        for sname, sol in solids.items():
            for pname, prt in g.items():
                if sname == "shank" and (pname == f["holder"] or (th == "motor" and pname.startswith("motor"))):
                    continue
                if sname == "key" and pname.startswith("stand"):
                    continue                                                   # driven before the stands go on
                v = (sol & prt).volume
                if v > 0.3:
                    bad.append("%s: %s hits %s (%.1f mm3)" % (tag, sname, pname, v))
    return bad


def clash(theta, angle=15):
    ok = [{a + s, b + s} for s in "AB" for a, b in (("motor", "hub"), ("carrier", "motor"), ("hub", "tyre"))] + [{"solenoid", "sol_leads"}]
    return S.interference(parts(theta, angle), ok)


def checks():
    V.checks(P)
    for ins in (INS5, INS5D, INS4):
        B.wall_check("%s hole deeper than insert + displaced plastic" % ins["name"], ins["depth"] - insert_depth(ins), 0.0)
    B.wall_check("hub floor under a cap insert", TC.hub_d_params()["plate_t"] - INS4["depth"], 1.5)
    B.wall_check("lug over its insert", LUG[4] - INS5["depth"], 1.5)
    tm = max(S.THETAS)
    lo = min(_polar(r, ph - tm)[1] for r in G["web_r"] for ph in G["web_phi"])
    B.wall_check("carrier web above the deck at %d deg" % tm, lo - TOP, 2.0)
    for x, z in INNER:
        B.wall_check("carrier over an inner clamp bore", -D["mid_above_base_face"] - G["boss_h"] - (z + M3["cbore"] / 2), 2.5)
        B.wall_check("carrier under an inner clamp bore", G["rc"] - math.hypot(x, z) - M3["cbore"] / 2, 1.5)
    for x, y in FOOT[:3]:
        rs = G["rc"] + G["rs_clear"]
        B.wall_check("saddle band over a foot insert", -math.sqrt(rs ** 2 - (abs(x) - 2.2) ** 2) - (TOP + INS5["depth"]), 1.5)
    for x, z in INNER:                                                         # nut channel to the edges of the inner cheek
        r, ph = math.hypot(x, z), math.degrees(math.atan2(x, -z))
        for a in (ph - tm - NUT_END, ph + NUT_END):
            cx, cz = _polar(r, a)
            B.wall_check("nut channel to the inner cheek's edge", min(cx - G["inner_x"][0], G["inner_x"][1] - cx) - NUT_CH / 2, 2.5)
            top = G["inner_ztop_rear"] if cx < G["inner_step_x"] else G["inner_ztop_front"]
            B.wall_check("nut channel to the inner cheek's top", top - cz - NUT_CH / 2, 2.5)
    slots = [(math.hypot(*b), math.degrees(math.atan2(b[0], -b[1]))) for b in INNER] + list(OUTER)
    def pts(r, ph): return [_polar(r, ph - tm * k / 25) for k in range(26)]
    for i in range(len(slots)):
        for j in range(i + 1, len(slots)):
            B.wall_check("web between outer cheek slots", min(math.dist(a, b) for a in pts(*slots[i]) for b in pts(*slots[j])) - M3["clear"], 1.5)
        for r, angs in G["rows"].items():
            for th in angs:
                q = _polar(r, G["pin_phi"] - th)
                B.wall_check("web between a slot and a pin hole", min(math.dist(a, q) for a in pts(*slots[i])) - M3["clear"] / 2 - G["pin_d"] / 2, 1.5)


def insert_coupon():
    """Try the inserts before the real parts: M3x6x5 holes Ø4.2 / 4.4 / 4.6 (1, 2, 3 notches), then M3x3x4 Ø3.5."""
    c = _box(0, 48, 0, 12, 0, 10)
    for k, (d, dep) in enumerate(((4.2, INS5["depth"]), (4.4, INS5["depth"]), (4.6, INS5["depth"]), (INS4["hole"], INS4["depth"]))):
        c -= zhole(6 + 12 * k, 6, 10 - dep, 11, d)
        for n in range((k + 1) % 4):
            c -= _box(4 + 12 * k + 1.8 * n, 4.8 + 12 * k + 1.8 * n, -1, 0.8, -1, 11)
    return c


PRINTED = {"rig41_insert_coupon": insert_coupon, "rig41_deck": deck, "rig41_feed_deck": feed_deck, "rig41_saddle": saddle, "rig41_carrier": carrier, "rig41_rail": rail,
           "rig41_sol_cradle": sol_cradle, "rig41_sol_strap": sol_strap, "rig41_stand_15": lambda: stand(15),
           "rig41_stand_30": lambda: stand(30), "rig41_hub": hub, "rig41_cap": cap}


def main():
    out = os.path.join(HERE, "out", "rig_v41")
    os.makedirs(out, exist_ok=True)
    checks()
    for name, fn in PRINTED.items():
        B.export_verified(fn(), os.path.join(out, name + ".stl"), name, step=True)
    ok = True
    for th in S.THETAS:
        bad = ["clash %s" % (b,) for b in clash(th)] + audit(th, 15) + hardware_clash(th) + lead_check(th)
        if th == 20:
            bad += audit(th, 30) + lead_check(th, 30) + ["30 deg stand clash %s" % (b,) for b in clash(th, 30)]
        ok = ok and not bad
        print("theta %d: %s" % (th, "CLEAN, %d fasteners" % len(fasteners(th)) if not bad else "\n  ".join(["FAULTS"] + bad)), flush=True)
    counts = {}
    for f in fasteners(0):
        k = (f["name"], f["spot"], "M3x%d" % f["len"], f["thread"]["name"] if isinstance(f["thread"], dict) else f["thread"], round(f["len"] - f["grip"], 1))
        counts[k] = counts.get(k, 0) + 1
    for k, n in counts.items():
        print("  %d x %s" % (n, " | ".join(map(str, k))))
    print("rig v41: %s" % ("CLEAN" if ok else "PROBLEMS"))
    asm = labelled(20)
    B.export_step(B.Compound(children=asm, label="rig v41"), os.path.join(out, "rig41_assembly_20deg.step"))
    print("assembly STEP: %d named solids" % len(asm))


if __name__ == "__main__":
    main()
