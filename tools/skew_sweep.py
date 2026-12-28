"""Skew sweep on the flywheel sim (tools/flywheel_sim.py): which wheel skew is most efficient at 11 m.

For each skew theta (0..25 deg, 0.5 deg steps) and round mass (8 g, 12 g):
1. Solve the wheel speed that gives the point-first exit speed for 11 m (flywheel_sim.TARGET point), run
   the shot with the speed loop on, and read the energy drawn from the 12 V supply, the spin and Sg.
2. The round flies point-first only if it is gyroscopically stable. Criterion: Sg >= 1 with the full Munk
   moment (conservative); the half-Munk value is kept to show the band.
3. If it is not stable it tumbles, so it needs the tumble exit speed (flywheel_sim.TARGET tumble). Solve
   that wheel speed (wheel speed difference 0.8 m/s, as in flywheel_sim) and use its energy instead.
4. Range scatter from grip: exit speed spread over mu 0.3-0.7 and N 20-25 N, times dRange/dv.

Usage: python tools/skew_sweep.py <out.json>
"""
import json
import math
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0])
import flywheel_sim as F  # noqa: E402


def spread(mg, th, dv, ws, kind):
    vs = [F.shot(mg, th, dv, ws, mu=mu)["v_exit"] for mu in (0.3, 0.7)]
    vs += [F.shot(mg, th, dv, ws, n=n)["v_exit"] for n in (20.0, 25.0)]
    return (max(vs) - min(vs)) * F.DRDV[(kind, mg)]


def case(mg, th):
    vt = F.TARGET[("point", mg)]
    ws = F.solve_wset(mg, th, 0.0, vt)
    nom = F.shot(mg, th, 0.0, ws, recover=True)
    sg = F.gyro_sg(mg, nom["v_exit"], nom["spin_rps"], 1.0) if nom["spin_rps"] > 0 else 0.0
    sg_half = F.gyro_sg(mg, nom["v_exit"], nom["spin_rps"], 0.5) if nom["spin_rps"] > 0 else 0.0
    out = {"m_g": mg, "theta": th, "spin_rps": nom["spin_rps"], "Sg": sg, "Sg_half": sg_half,
           "point_e_J": nom["e_supply"], "point_rpm": ws * 60 / 2 / math.pi,
           "point_scatter_m": spread(mg, th, 0.0, ws, "point")}
    if sg >= 1.0:
        out.update({"flight": "point", "e_J": out["point_e_J"], "rpm": out["point_rpm"],
                    "scatter_m": out["point_scatter_m"], "v_exit": nom["v_exit"]})
    else:
        vt_t = F.TARGET[("tumble", mg)]
        wt = F.solve_wset(mg, th, 0.8, vt_t)
        tn = F.shot(mg, th, 0.8, wt, recover=True)
        out.update({"flight": "tumble", "e_J": tn["e_supply"], "rpm": wt * 60 / 2 / math.pi,
                    "scatter_m": spread(mg, th, 0.8, wt, "tumble"), "v_exit": tn["v_exit"]})
    return out


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "skew_sweep.json"
    rows = []
    for mg in (8, 12):
        for k in range(51):
            th = 0.5 * k
            r = case(mg, th)
            rows.append(r)
            print(json.dumps({a: round(b, 3) if isinstance(b, float) else b for a, b in r.items()}), flush=True)
    with open(out, "w") as f:
        json.dump(rows, f, indent=1)


if __name__ == "__main__":
    main()
