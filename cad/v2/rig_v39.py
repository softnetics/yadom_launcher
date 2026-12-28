"""Spike 3.1 test rig v39: spoked TPU tyre D at a FIXED gap. Nothing moves: both skew seats are screwed to the deck.

User, 2026-12-22: take the gap adjustment out for now (v38's bidirectional lead screw, rods and carriages are shelved,
kept in rig_v38.py for later; the final launcher must still let the gap move, see memory rig-pending-changes).
- Both saddles (v35's saddle, the same printed part twice) stand on the deck at y = +-c/2, c = 15.7 + 45 - 2 x 1.09
  = 58.52 (tyre D: 20 N on Ø15.7, 41 N on the Ø17 band; tools/tyre_nl.py, TPU E = 26 MPa assumed). Gap 13.52.
- Saddle B is turned 180 deg about z (as v35); saddle A is not. Each has 4 M3 inserts underneath, screws from below.
The skew seat (carrier + saddle, 0/15/20/25 deg) is v35's. Frame: launcher frame (origin at the nip, x along the
round, y left, z up), as spike_helix.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B
from purchased import M3, ROUND, GAP_GAUGE_D
import spike_helix as S
import wheel as W

MIN = S.MIN
_box = S._box
SQUEEZE_SET = 1.09            # tyre D, 20 N on Ø15.7 (docs/spikes/tyre_nl_sweep_rank.json, fine mesh)

P = dict(S.P)
P.update({
    "c_stop": W.P["tyre_od"] + ROUND["d_min"] - 2 * SQUEEZE_SET,   # wheel centre distance (58.52)
    "deck_x": (-85.0, 60.0), "deck_y": (-66.0, 66.0),
})


def derive(p=P):
    d = S.derive(p)
    d["gap"] = p["c_stop"] - W.P["tyre_od"]
    return d


def saddle_world(side, p=P):
    return S.seat_place(side, p) * S.saddle(derive(p)["deck_top"], p)


def foot_xy(p=P):
    d = derive(p)
    pts = []
    for x, y in S.G["foot_inserts"]:
        pts += [(x, d["a_y"] + y), (-x, d["b_y"] - y)]            # A as built, B turned 180 deg about z
    return pts


def deck(p=P):
    d = derive(p)
    dk = _box(*p["deck_x"], *p["deck_y"], d["deck_bot"], d["deck_top"])
    dk += _box(*p["tongue_x"], *p["feed_y"], d["deck_bot"], d["deck_bot"] + p["deck_t"] / 2)

    def cb(x, y):
        nonlocal dk
        dk -= B.Pos(x, y, d["deck_bot"] - 1) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 2, align=MIN)
        dk -= B.Pos(x, y, d["deck_bot"] - 1) * B.Cylinder(M3["cbore"] / 2, 1 + 3, align=MIN)
    for x, y in foot_xy(p):
        cb(x, y)
    for xx in S.rail_screw_x(p):
        cb(xx, 0.0)
    for yy in (-14.0, 14.0):                                        # lap joint with the feed deck: M3 + nut
        dk -= B.Pos(-95.0, yy, d["deck_bot"] - 1) * B.Cylinder(M3["clear"] / 2, p["deck_t"] + 2, align=MIN)
        dk -= B.Pos(-95.0, yy, d["deck_bot"] - 0.01) * B.Cylinder(M3["nut_af"] / 2 / math.cos(math.radians(30)) + 0.2, 2.6, align=MIN)
    for xx in (p["deck_x"][0] + 10, p["deck_x"][1] - 10):           # stand inserts underneath
        for yy in (p["deck_y"][0] + 7.5, p["deck_y"][1] - 7.5):
            dk -= B.Pos(xx, yy, d["deck_bot"]) * B.Cylinder(2.0, 3.5, align=MIN)
    return dk


_WHEELS = {}


def wheel_shapes(real):
    """real: hub D + spoked tyre D (DL on A, DR on B); else v35's solid wheel (same envelope, fast to intersect)."""
    if real not in _WHEELS:
        if real:
            import rig_viewer as RV
            hub, ta, tb = RV.wheel_parts()
            _WHEELS[real] = (hub + ta, hub + tb)
        else:
            w = S.wheel_set()
            _WHEELS[real] = (w, w)
    return _WHEELS[real]


def assembly(theta, p=P, real_wheels=False):
    parts = {"deck": deck(p), "feed_deck": S.feed_deck(p), "rail": S.rail(p), "sol_cradle": S.sol_cradle(p),
             "sol_strap": S.sol_strap(p), "solenoid": S.solenoid_dummy(p), "round": S.round_part(p=p)}
    wa, wb = wheel_shapes(real_wheels)
    for sd in ("A", "B"):
        m = S.motor_frame(sd, theta, 0.0, p)
        parts["saddle" + sd] = saddle_world(sd, p)
        parts["carrier" + sd] = S.carrier_world(sd, theta, 0.0, p)
        parts["motor" + sd] = m * S.motor_dummy()
        parts["wheel" + sd] = m * (wa if sd == "A" else wb)
        parts["pin" + sd] = S.pin_world(sd, theta, 0.0, p)
        parts["bolts" + sd] = S.bolts_world(sd, theta, 0.0, p)
    return parts


ALLOWED = [{"carrier" + s, "motor" + s} for s in "AB"] + [{"motor" + s, "wheel" + s} for s in "AB"]


def checks(p=P):
    d = derive(p)
    B.wall_check("gap below the smallest round", ROUND["d_min"] - d["gap"], 1.0)
    B.wall_check("gauge = the set gap (mm)", 0.2 - abs(GAP_GAUGE_D - d["gap"]), 0.0)
    B.wall_check("saddle cheek inside the deck (y)", -p["deck_y"][0] - (d["a_y"] + S.G["cheek_y"][1]), 2.0)
    B.wall_check("saddle cheek inside the deck (x)", p["deck_x"][1] - S.G["cheek_x"][1], 2.0)
    B.wall_check("launcher deck fits the A1 mini bed",
                 180.0 - max(p["deck_x"][1] - p["deck_x"][0], p["deck_y"][1] - p["deck_y"][0]), 0.0)


def main():
    out = os.path.join(HERE, "out", "rig_v39")
    os.makedirs(out, exist_ok=True)
    checks()
    S.checks(S.P)                                      # skew seat checks (unchanged)
    d = derive()
    print("v39: fixed gap %.2f (c %.2f)" % (d["gap"], P["c_stop"]), flush=True)
    exports = {"rig39_deck": deck(), "rig39_saddle": S.saddle(d["deck_top"], P), "rig39_carrier": S.carrier(P),
               "rig39_feed_deck": S.feed_deck(P), "rig39_rail": S.rail(P), "rig39_sol_cradle": S.sol_cradle(P),
               "rig39_sol_strap": S.sol_strap(P),
               "rig39_stand_15": S.rail_stand(15, P), "rig39_stand_30": S.rail_stand(30, P)}
    for name, shp in exports.items():
        B.export_verified(shp, os.path.join(out, name + ".stl"), name, step=True)
    for th in S.THETAS:
        bad = S.interference(assembly(th), ALLOWED)
        print("assembly theta=%d: %s" % (th, "CLEAN" if not bad else "OVERLAP %s" % bad), flush=True)
    asm = None
    for v in assembly(20, real_wheels=True).values():
        asm = v if asm is None else asm + v
    B.export_step(asm, os.path.join(out, "rig39_assembly_20deg.step"))


if __name__ == "__main__":
    main()
