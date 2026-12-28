"""Summarise tools/tyre_nl.py runs: whole-tyre force vs squeeze, the fixed-gap operating point, the force peak.

Whole-tyre force: the 2D slice result f(delta) (N per mm of tyre width) summed across the 12 mm width, each slice
squeezed by delta - z^2 / (2 R_round) because the round is a cylinder across the tyre (R 7.85 on the Ø15.7 body,
8.5 on the Ø17 band). Slices do not share load (ASSUMED; adjacent slices would spread it a little).

Fixed gap, two identical tyres: the gap is set so the Ø15.7 body gets 20 N; the Ø17 band then squeezes each tyre
(17 - 15.7) / 2 = 0.65 mm more.

Usage: python tools/tyre_nl_report.py <dir with *.jsonl> [out.json]
"""
import glob
import json
import os
import sys

import numpy as np

W, R_BODY, R_BAND, F_SET, D_BAND = 12.0, 7.85, 8.5, 20.0, 0.65


def load(p):
    rows = [json.loads(line) for line in open(p)]
    head, steps = rows[0], [r for r in rows[1:] if "d" in r]
    tail = rows[-1] if rows[-1].get("done") else None
    return head, steps, tail


def whole(d, steps, R):
    dd = np.array([0.0] + [s["d"] for s in steps])
    ff = np.array([0.0] + [s["f_per_mm"] for s in steps])
    z = np.linspace(-W / 2, W / 2, 241)
    loc = d - z * z / (2 * R)
    f = np.where(loc > 0, np.interp(np.clip(loc, 0, dd[-1]), dd, ff), 0.0)
    return float(np.trapezoid(f, z))


def summarise(head, steps, tail):
    dmax = steps[-1]["d"]
    grid = np.round(np.arange(0.05, dmax + 1e-9, 0.05), 3)
    Fb = np.array([whole(d, steps, R_BODY) for d in grid])
    Fn = np.array([whole(d, steps, R_BAND) for d in grid])
    out = {k: head.get(k) for k in ("tyre", "N", "ts", "lean", "t_out", "offset", "fric", "h")}
    out["curve_body"] = [[float(d), round(float(f), 2)] for d, f in zip(grid, Fb)]
    ipk = int(np.argmax(Fb))
    out["peak_body"] = {"d": float(grid[ipk]), "F": round(float(Fb[ipk]), 1), "is_end": ipk == len(grid) - 1}
    out["self_touch_d"] = tail["first_self_touch"] if tail else None
    out["d_reached"] = dmax
    if Fb.max() >= F_SET:
        i = int(np.argmax(Fb >= F_SET))
        d0 = float(np.interp(F_SET, Fb[max(i - 1, 0):i + 1], grid[max(i - 1, 0):i + 1])) if i > 0 else float(grid[0])
        d1 = d0 + D_BAND
        out["set"] = {"d_body": round(d0, 3), "d_band": round(d1, 3),
                      "F_band": round(whole(d1, steps, R_BAND), 1) if d1 <= dmax else None,
                      "margin_to_peak": round(float(grid[ipk]) - d1, 2),
                      "e_at_band": max((s["e_max"], -s["e_min"]) for s in steps if s["d"] >= d1 - 1e-9)[0]
                      if d1 <= dmax else None}
        # strain (largest |principal|) at the body and band squeeze
        def emax_at(d):
            s = min(steps, key=lambda s: abs(s["d"] - d))
            return round(max(s["e_max"], -s["e_min"]), 3)
        out["set"]["strain_body"] = emax_at(d0)
        out["set"]["strain_band"] = emax_at(d1) if d1 <= dmax else None
        out["set"].pop("e_at_band")
    else:
        out["set"] = None
    return out


def main():
    d = sys.argv[1]
    res = []
    for p in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
        head, steps, tail = load(p)
        if len(steps) < 3:
            continue
        res.append(summarise(head, steps, tail))
    for r in res:
        s = r["set"] or {}
        print("%s %-3s fric %+d  peak %5.1f N at %.2f%s  touch %s  | 20 N body at %s, band %s mm -> %s N, margin %s, "
              "strain %s / %s" % (r["tyre"], r["offset"], r["fric"], r["peak_body"]["F"], r["peak_body"]["d"],
                                  " (end)" if r["peak_body"]["is_end"] else "", r["self_touch_d"], s.get("d_body"),
                                  s.get("d_band"), s.get("F_band"), s.get("margin_to_peak"), s.get("strain_body"),
                                  s.get("strain_band")))
    if len(sys.argv) > 2:
        json.dump(res, open(sys.argv[2], "w"), indent=1)


if __name__ == "__main__":
    main()
