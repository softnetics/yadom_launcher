#!/usr/bin/env python3
"""Benchmark the yadom shooter and fit its ballistic model.

Walks a duty x tilt grid. For every shot it tells you the duty and tilt, fires, and asks where
the yadom landed. At the end it asks the shooter to fit a, b, k and tilt0 and shows how well the
model matches each shot.

Measure the landing distance along the floor, from the point straight under the pan axis to where
the yadom FIRST touches the floor, in metres ("2.31") or centimetres ("231cm").
Tilts are shown nose up = +.

    python tools/benchmark.py --host yadom.local --height 0.70   # robot base 0.70 m above the floor
    python tools/benchmark.py --dry-run          # no shooter: simulated answers, to try the flow

Only the Python standard library is needed.
"""

import argparse
import json
import math
import random
import sys
import time
import urllib.error
import urllib.request


def frange(spec):
    """'40:100:10' -> [40, 50, ..., 100];  '0,15,30' -> [0, 15, 30]"""
    if ":" in spec:
        lo, hi, step = (float(v) for v in spec.split(":"))
        n = int(round((hi - lo) / step))
        return [round(lo + i * step, 3) for i in range(n + 1)]
    return [float(v) for v in spec.split(",")]


class Shooter:
    def __init__(self, host):
        self.base = host if host.startswith("http") else "http://" + host

    def get(self, path, timeout=10):
        try:
            with urllib.request.urlopen(self.base + path, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{e.code}: {e.read().decode(errors='replace').strip()}") from None

    def state(self):
        return self.get("/state")

    def cal(self):
        return self.get("/cal")

    def set_height(self, h):
        return self.get(f"/config?height={h}")

    def shoot(self, duty, tilt, pan):
        return self.get(f"/cal/shoot?duty={duty}&tilt={tilt}&pan={pan}")

    def wait_done(self, timeout=20):
        t0 = time.time()
        time.sleep(0.3)
        while time.time() - t0 < timeout:
            if not self.state()["firing"]:
                return True
            time.sleep(0.25)
        return False

    def record(self, duty, tilt, dist):
        return self.get(f"/cal/shot?duty={duty}&tilt={tilt}&dist={dist:.4f}")

    def undo(self):
        return self.get("/cal/undo")

    def clear(self):
        return self.get("/cal/clear")

    def reload(self):
        return self.get("/ammo?reload=1")

    def fit(self):
        return self.get("/cal/fit", timeout=90)   # several seconds on the C3


class FakeShooter:
    """Stand-in for --dry-run: a drag model with noise, answers like the real API."""

    TRUTH = dict(a=0.075, b=0.6, k=0.05, tilt0=2.0, h=0.70 + 0.09)   # tilt axis above the floor

    def __init__(self):
        self.shots, self.ammo, self.last = [], 5, None

    def landing(self, duty, tilt):
        t = self.TRUTH
        v = t["a"] * duty - t["b"]
        th, d = math.radians(tilt), math.radians(tilt + t["tilt0"])
        x = 0.0335 * math.cos(th) - 0.034 * math.sin(th)
        z = t["h"] + 0.0335 * math.sin(th) + 0.034 * math.cos(th)
        vx, vz, dt = v * math.cos(d), v * math.sin(d), 1e-4
        while z > 0:
            sp = math.hypot(vx, vz)
            vx -= t["k"] * sp * vx * dt
            vz -= (9.81 + t["k"] * sp * vz) * dt
            x, z = x + vx * dt, z + vz * dt
        return x

    def state(self):
        return {"firing": False, "ammo": self.ammo, "magazine": 5}

    def cal(self):
        return {"height": 0.70, "fitted": False, "shots": [list(s) + [None] for s in self.shots]}

    def set_height(self, h):
        return self.cal()

    def shoot(self, duty, tilt, pan):
        self.ammo = max(0, self.ammo - 1)
        self.last = self.landing(duty, tilt) + random.gauss(0, 0.015)
        return self.state()

    def wait_done(self, timeout=20):
        return True

    def record(self, duty, tilt, dist):
        self.shots.append((duty, tilt, dist))
        return self.cal()

    def undo(self):
        if self.shots:
            self.shots.pop()
        return self.cal()

    def clear(self):
        self.shots = []
        return self.cal()

    def reload(self):
        self.ammo = 5
        return self.state()

    def fit(self):
        print("  (dry run: the fit itself runs on the shooter)")
        return self.cal()


def ask(prompt):
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return "q"


def parse_dist(text):
    """'2.31' -> 2.31 m, '231cm' -> 2.31 m, else None"""
    try:
        if text.endswith("cm"):
            return float(text[:-2]) / 100
        if text.endswith("m"):
            return float(text[:-1])
        return float(text)
    except ValueError:
        return None


def show_fit(cal):
    if not cal.get("fitted"):
        return
    print(f"\nModel   v = {cal['a']:.4f} * duty - {cal['b']:.3f}   drag k = {cal['k']:.4f} /m   "
          f"tilt offset = {cal['tilt0']:+.2f} deg")
    print(f"        valid for duty {cal['dutyMin']:.0f}..{cal['dutyMax']:.0f} %")
    print(f"Fit     rms {cal['rms'] * 100:.1f} cm   worst {cal['maxErr'] * 100:.1f} cm")
    worst = sorted(cal["shots"], key=lambda s: -abs(s[3] or 0))[:5]
    print("Worst shots (model miss: + = model says further than measured):")
    for duty, tilt, dist, err in worst:
        print(f"        duty {duty:5.1f} %  tilt {tilt:+5.1f}  landed {dist:.2f} m  miss {err * 100:+.1f} cm")
    if cal["rms"] > 0.05:
        print("Warning: rms above 5 cm. Check for typos (u to undo during a run) or re-shoot odd points.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--host", default="yadom.local", help="shooter IP or yadom.local")
    p.add_argument("--duties", default="40:80:10", help="duty grid, lo:hi:step or a,b,c (%%); 5 V 5 A browns out at 90")
    p.add_argument("--tilts", default="0:45:15", help="tilt grid, nose up = +, lo:hi:step or a,b,c (deg)")
    p.add_argument("--repeats", type=int, default=3, help="shots per grid point")
    p.add_argument("--pan", type=float, default=0, help="pan angle for all shots (deg)")
    p.add_argument("--height", type=float, help="set the robot base height above the floor first (m)")
    p.add_argument("--clear", action="store_true", help="delete the shots already on the shooter first")
    p.add_argument("--coast", type=float, default=12,
                   help="seconds the wheels stay off between shots, so every shot spins up from rest")
    p.add_argument("--dry-run", action="store_true", help="no shooter: simulated shots and answers")
    args = p.parse_args()

    sh = FakeShooter() if args.dry_run else Shooter(args.host)
    try:
        cal = sh.set_height(args.height) if args.height else sh.cal()
    except (OSError, RuntimeError) as e:
        sys.exit(f"Can't reach the shooter at {args.host}: {e}")
    if args.clear:
        cal = sh.clear()
    print(f"Robot base {cal['height']:.3f} m above the floor. "
          f"{len(cal['shots'])} shots already recorded.")

    grid = [(d, t) for t in frange(args.tilts) for d in frange(args.duties) for _ in range(args.repeats)]
    print(f"{len(grid)} shots: duty {args.duties} %, tilt {args.tilts} deg, x{args.repeats}, pan {args.pan:g}.")
    print("Answer each shot with the landing distance from the floor point under the pan axis.")
    print("  2.31 or 231cm = record   r = fire again   s = skip   u = undo last   q = stop\n")

    done, i = [], 0
    last_shot = None   # when the last shot finished (its wheels switch off then)
    while i < len(grid):
        duty, tilt = grid[i]
        st = sh.state()
        if st.get("ammo", 1) <= 0:
            if ask("Magazine empty. Reload it, then press Enter (q = stop): ") == "q":
                break
            sh.reload()
        wait = 0 if args.dry_run or last_shot is None else args.coast - (time.monotonic() - last_shot)
        if wait > 0:
            print(f"    wheels coasting, {wait:.0f} s ...", flush=True)
            time.sleep(wait)
        print(f"[{i + 1}/{len(grid)}]  duty {duty:g} %   tilt {tilt:+g} deg   ... ", end="", flush=True)
        try:
            sh.shoot(duty, tilt, args.pan)
        except RuntimeError as e:
            print(f"not fired ({e}); retrying in 2 s")
            time.sleep(2)
            continue
        print("fired" if sh.wait_done() else "still busy after 20 s")
        last_shot = time.monotonic()
        while True:
            if args.dry_run:
                ans = f"{sh.last:.3f}"
                print(f"    landed at [m]: {ans}  (simulated)")
            else:
                ans = ask("    landed at [m]: ")
            if ans == "q":
                i = len(grid) + 1
                break
            if ans == "r":
                break   # same grid point again
            if ans == "s":
                i += 1
                break
            if ans == "u":
                if done:
                    sh.undo()
                    i = done.pop()
                    print(f"    removed the last shot; back to [{i + 1}]")
                else:
                    print("    nothing to undo")
                break
            dist = parse_dist(ans)
            if dist is None or not 0.05 < dist < 20:
                print("    a distance in m (2.31) or cm (231cm), or r / s / u / q")
                continue
            sh.record(duty, tilt, dist)
            done.append(i)
            i += 1
            break

    n = len(sh.cal()["shots"])
    if n < 6:
        print(f"\n{n} shots recorded: the fit needs 6+ over 2+ duties and 2+ tilts.")
        return
    if ask(f"\n{n} shots recorded. Fit the model now? [Y/n] ") in ("", "y", "yes"):
        try:
            show_fit(sh.fit())
        except RuntimeError as e:
            print(f"Fit failed: {e}")


if __name__ == "__main__":
    main()
