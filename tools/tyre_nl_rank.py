"""Rank spoked-tyre designs from a tools/tyre_nl.py sweep (each design run with contact on a spoke end and midway).

Per design, fixed gap, two identical tyres, no friction:
- F(d): whole-tyre force on the Ø15.7 body, the average of the two contact positions (what a turning tyre gives).
- d_body: F = 20 N.  d_band = d_body + 0.65 (Ø17 band).  F_band: the larger of the two positions on the band.
- ripple: |F_end - F_mid| / 20 at d_body (force change as spokes pass the round).
- touch: first squeeze where spokes or bands touch each other (from either position); margin = touch - d_band.
- soft TPU: if E is 20 instead of the assumed 26 MPa, 20 N needs F = 26 N here; margin_soft = touch - (d26 + 0.65).
- k_min: smallest slope of F up to touch (negative = the force drops: snap-through).
Feasible: ripple <= 8 %, margin >= 0.3 mm, margin_soft >= 0, k_min > 0. Ranked by F_band (lower is better).

Usage: python tools/tyre_nl_rank.py <sweep dir> [out.json] [h=0.2]   (only frictionless runs at mesh size h)
"""
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tyre_nl_report as R

F_SET, E_LOW, E_SET = 20.0, 20.0, 26.0


def first_at(F, g, target):
    i = np.where(F >= target)[0]
    if len(i) == 0:
        return None
    i = i[0]
    return float(g[0]) if i == 0 else float(np.interp(target, F[i - 1:i + 1], g[i - 1:i + 1]))


def rank_design(name, d):
    (he, se, te), (hm, sm, tm) = d["end"], d["mid"]
    dmax = min(se[-1]["d"], sm[-1]["d"])
    g = np.round(np.arange(0.05, dmax + 1e-9, 0.025), 4)
    Fe = np.array([R.whole(x, se, R.R_BODY) for x in g])
    Fm = np.array([R.whole(x, sm, R.R_BODY) for x in g])
    Fa = (Fe + Fm) / 2
    touches = [t["first_self_touch"] for t in (te, tm) if t and t["first_self_touch"]]
    touch = min(touches) if touches else dmax
    out = {"name": name, "N": he["N"], "ts": he["ts"], "lean": he["lean"], "t_out": he["t_out"],
           "touch": round(touch, 2), "touch_seen": bool(touches), "d_max": dmax}
    upto = g <= touch
    k = np.diff(Fa[upto]) / np.diff(g[upto]) if upto.sum() > 2 else np.array([0.0])
    out["k_min"] = round(float(k.min()), 1)
    out["F_at_touch"] = round(float(np.interp(touch, g, Fa)), 1)
    d0 = first_at(Fa, g, F_SET)
    d26 = first_at(Fa, g, F_SET * E_SET / E_LOW)
    if d0 is None:
        out.update(feasible=False, why="never 20 N")
        return out
    d1 = d0 + 0.65
    fb = max(R.whole(d1, se, R.R_BAND), R.whole(d1, sm, R.R_BAND)) if d1 <= dmax else None
    rip = abs(np.interp(d0, g, Fe) - np.interp(d0, g, Fm)) / F_SET

    def strain(steps, x):
        s = min(steps, key=lambda s: abs(s["d"] - x))
        return max(s["e_max"], -s["e_min"])
    out.update(d_body=round(d0, 3), d_band=round(d1, 3), F_band=None if fb is None else round(fb, 1),
               ripple=round(float(rip), 3), margin=round(touch - d1, 2),
               margin_soft=None if d26 is None else round(touch - (d26 + 0.65), 2),
               strain_band=round(max(strain(se, d1), strain(sm, d1)), 3) if d1 <= dmax else None)
    why = []
    if rip > 0.08:
        why.append("ripple %.0f%%" % (rip * 100))
    if out["margin"] < 0.3:
        why.append("margin %.2f" % out["margin"])
    if d26 is None or out["margin_soft"] < 0:
        why.append("soft TPU fails")
    if out["k_min"] <= 0:
        why.append("force drops")
    if fb is None:
        why.append("band past d_max")
    out["feasible"] = not why
    out["why"] = ", ".join(why)
    return out


def main():
    d = sys.argv[1]
    h = float(sys.argv[3]) if len(sys.argv) > 3 else 0.2
    runs = {}
    for p in glob.glob(os.path.join(d, "*.jsonl")):
        head, steps, tail = R.load(p)
        if not tail or len(steps) < 3 or head["fric"] != 0 or head["h"] != h:
            continue
        runs.setdefault(head["tyre"], {})[head["offset"]] = (head, steps, tail)
    res = [rank_design(n, v) for n, v in runs.items() if "end" in v and "mid" in v]
    res.sort(key=lambda r: (not r["feasible"], r.get("F_band") or 1e9, r.get("strain_band") or 9))
    for r in res:
        print("%-20s %s F_band %-5s d_body %-6s ripple %-5s margin %-5s soft %-5s k_min %-5s strain %-5s %s" % (
            r["name"], "OK " if r["feasible"] else "-- ", r.get("F_band"), r.get("d_body"), r.get("ripple"),
            r.get("margin"), r.get("margin_soft"), r["k_min"], r.get("strain_band"), r.get("why", "")), flush=True)
    if len(sys.argv) > 2:
        json.dump(res, open(sys.argv[2], "w"), indent=1)


if __name__ == "__main__":
    main()
