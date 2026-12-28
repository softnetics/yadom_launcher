"""Record one shot of the real rig firmware on the emulated chip (tools/rig_sim.py).

  python tools/rig_sim_record.py            simulate, then write docs/spikes/rig_fire_sim.json and .html (about 2 min)
  python tools/rig_sim_record.py --page     only rebuild the page from the last .json

The page is tools/rig_sim_page.html + the data; a built copy is docs/spikes/rig_fire_sim.html.
Every DShot frame is what rig_fw put on the wire; ESC answers, motors, solenoid and round are the models in rig_sim.py.
"""
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rig_sim  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/spikes/rig_fire_sim.json"
RPM = 5000                                   # the firmware's own default set speed


def record():
    s, rows, ev, now = rig_sim.Session(echo=False), {}, [], {}
    rig = s.rig

    def tap(k, w):
        frame, answer = w.frame, w.answer

        def on_frame(words):
            ok = frame(words)
            low = [x & 0x7FFF for x in words]
            if any(n not in (50, 100) or n + (x >> 16 & 0x7FFF) != 133 for n, x in zip(low, words)):
                raise RuntimeError("frame timing changed: update rig_sim_page.html")
            now[k] = sum((n == 100) << 15 - i for i, n in enumerate(low))
            rows.setdefault(round(rig.now), {})[k] = [now[k], None, round(w.rpm), ok]
            return ok

        def on_answer():
            a = answer()
            if a:
                rows[round(rig.now)][k][1] = [n for _, n in a]          # run lengths in 25 ns ticks, first one low
            return a
        w.frame, w.answer = on_frame, on_answer
    for k, w in enumerate(rig.wheels()):
        tap(k, w)
    say = rig.say
    rig.say = lambda t: (ev.append([round(rig.now), t]), say(t))
    try:
        s.go(r"last shot as CSV.*\n", 3000)
        s.send("!power on")
        s.go(None, 2500)
        s.send(f"rpm {RPM}")
        s.go(r"set: .*\n", 3000)
        s.send("!load")
        t0 = round(rig.now)
        s.send("fire")
        said = s.go(r"SHOT: .*\n", 9000)
        s.go(None, 300)
        if s.chip.dead or not rig.shots:
            raise SystemExit(f"no shot: {s.chip.dead or said}")
    finally:
        s.chip.close()
    on = next(t for t, x in ev if t > t0 and "solenoid ON" in x)
    off = next(t for t, x in ev if t > t0 and "solenoid OFF" in x)
    left = next(t for t, x in ev if t > t0 and "round left" in x)
    ts = [t for t in sorted(rows) if t >= t0 and len(rows[t]) == 2]
    data = {"at": time.strftime("%Y-%m-%d %H:%M"), "rpm": RPM, "t": [t - on for t in ts],
            "w": [{"frame": [rows[t][k][0] for t in ts], "reply": [rows[t][k][1] for t in ts], "rpm": [rows[t][k][2] for t in ts]} for k in (0, 1)],
            "bad": rig.a.bad + rig.b.bad, "sol": [0, off - on], "nip": [rig.TRAVEL_MS, left - on],
            "v": round(rig.shots[-1], 2), "peak_v": round(max(rig.a.peak_v, rig.b.peak_v), 1),
            "said": re.search(r"SHOT: .*", said)[0].strip()}
    OUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"{len(ts)} ms, {data['said']}, round {data['v']} m/s, rejected frames {data['bad']}")


def page():
    html = (ROOT / "tools/rig_sim_page.html").read_text(encoding="utf-8")
    OUT.with_suffix(".html").write_text(html.replace("/*DATA*/null", OUT.read_text(encoding="utf-8")), encoding="utf-8")
    print(OUT.with_suffix(".html"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--page" not in sys.argv:
        record()
    page()
