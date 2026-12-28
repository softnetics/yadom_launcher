"""A stand-in for the yadom shooter's HTTP API, for building and testing the dashboard without one.

Serves the endpoints the dashboard uses, with the same JSON as main/web.c:
    /targets  /target?mac=&name=&x=&y=&z=  /target/delete?mac=  /pair?on=&secs=
    /presses?since=N  /target/fire?mac=  /aim?x=&y=&z=[&fire=1]  /set?pan=&tilt=
/aim answers notFitted until `fitted` is set; then it points straight at the target, tilt 20.

    python dashboard/fake_shooter.py --port 8090 --demo
--demo adds one paired, unplaced button (02:00:00:00:00:01) and presses it every 20 s.
Like the real shooter, query values are not percent-decoded (only '+' becomes a space in a name).
"""
import argparse
import json
import math
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# YL_* results (common/yadom_link.h)
YL_QUEUED, YL_NO_TARGET, YL_NOT_FITTED, YL_NOT_PAIRED = 0, 2, 4, 6
PRESSLOG_MAX = 32
NAME_MAX = 19


def _num(v):
    return None if v is None or math.isnan(v) else round(v, 3)


def _parse_query(q):
    out = {}
    for part in q.split("&") if q else []:
        k, _, v = part.partition("=")
        out[k] = v
    return out


class FakeShooter:
    def __init__(self, port=0):
        self.port = port
        self.targets = {}            # mac -> {"name", "x", "y", "z", "seq"}
        self.log = []                # press records
        self.boot = random.getrandbits(32)
        self.next_id = 1
        self.pair_until = 0.0
        self.t0 = time.time()
        self.lock = threading.Lock()
        self.server = None
        self.fitted = False
        self.pan = self.tilt = 0.0   # tilt + = nose up, as in the API
        self.shots = []              # (pan, tilt) of every /aim?fire=1 that fired

    # ------------------------------------------------------------ control
    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def start(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                path, _, q = self.path.partition("?")
                status, body = fake._route(path, _parse_query(q))
                data = json.dumps(body).encode() if not isinstance(body, str) else body.encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json" if status == 200 else "text/plain")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def set_online(self, online):
        if online and not self.server:
            self.start()
        elif not online:
            self.stop()

    def add_paired(self, mac, name=""):
        with self.lock:
            self.targets.setdefault(mac.lower(), {"name": name, "x": None, "y": None, "z": None, "seq": 0})

    def press(self, mac):
        mac = mac.lower()
        with self.lock:
            t = self.targets.get(mac)
            if t is None:
                return YL_NOT_PAIRED
            t["seq"] += 1
            return self._log(mac, t["seq"], self._result(t))

    def reboot(self):
        with self.lock:
            self.boot = random.getrandbits(32)
            self.next_id = 1
            self.log = []

    def pair_remaining(self):
        return max(0, int(self.pair_until - time.time()))

    # ------------------------------------------------------------ internals
    def _result(self, t):
        if None in (t["x"], t["y"], t["z"]):
            return YL_NO_TARGET
        return YL_QUEUED if self.fitted else YL_NOT_FITTED

    def _log(self, mac, seq, result):
        self.log.append({"id": self.next_id, "mac": mac, "seq": seq, "result": result, "pos": 0,
                         "ms": int((time.time() - self.t0) * 1000)})
        self.next_id += 1
        self.log = self.log[-PRESSLOG_MAX:]
        return result

    def _targets_json(self):   # same object as main/web.c send_targets
        return {"pairing": self.pair_remaining(),
                "targets": [{"mac": m, "name": t["name"], "x": _num(t["x"]), "y": _num(t["y"]), "z": _num(t["z"]),
                             "seq": t["seq"]} for m, t in self.targets.items()]}

    def _route(self, path, q):
        with self.lock:
            mac = q.get("mac", "").lower()
            if path == "/targets":
                return 200, self._targets_json()
            if path == "/target":
                if mac not in self.targets:
                    return 400, "no paired button with that mac"
                t = self.targets[mac]
                if "name" in q:
                    t["name"] = q["name"].replace("+", " ")[:NAME_MAX]
                for k in ("x", "y", "z"):
                    try:
                        v = float(q[k])
                        if not math.isnan(v):
                            t[k] = v
                    except (KeyError, ValueError):
                        pass   # absent or not a number: keep
                return 200, self._targets_json()
            if path == "/target/delete":
                if self.targets.pop(mac, None) is None:
                    return 400, "no paired button with that mac"
                return 200, self._targets_json()
            if path == "/pair":
                if "on" in q:
                    on = float(q["on"] or 0) > 0
                    self.pair_until = time.time() + (float(q.get("secs") or 120) if on else 0)
                return 200, self._targets_json()
            if path == "/presses":
                since = int(float(q.get("since") or 0))
                return 200, {"boot": self.boot, "next": self.next_id,
                             "presses": [p for p in self.log if p["id"] > since]}
            if path == "/aim":
                try:
                    x, y, z = (float(q[k]) for k in ("x", "y", "z"))
                except (KeyError, ValueError):
                    return 400, "need x, y, z"
                if not self.fitted:
                    return 200, {"status": "notFitted", "pan": None, "tilt": None, "speed": None,
                                 "duty": None, "flight": None, "fired": False}
                pan = math.degrees(math.atan2(y, x))
                if abs(pan) > 90:
                    return 200, {"status": "outsidePan", "pan": round(pan, 3), "tilt": 20.0, "speed": None,
                                 "duty": None, "flight": None, "fired": False}
                fired = "fire" in q
                if fired:
                    self.pan, self.tilt = pan, 20.0
                    self.shots.append((pan, 20.0))
                return 200, {"status": "ok", "pan": round(pan, 3), "tilt": 20.0, "speed": 4.0, "duty": 40.0,
                             "flight": 0.5, "fired": fired}
            if path == "/set":
                for k in ("pan", "tilt"):
                    if k in q:
                        setattr(self, k, float(q[k]))
                return 200, {"pan": self.pan, "tilt": self.tilt}
            if path == "/target/fire":
                if len(mac) != 17:
                    return 400, "need mac=aa:bb:cc:dd:ee:ff"
                t = self.targets.get(mac)
                result = YL_NOT_PAIRED if t is None else self._result(t)
                self._log(mac, 0, result)
                return 200, {"result": result, "pos": 0}
            return 404, "not found"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    fake = FakeShooter(args.port)
    fake.start()
    print(f"fake shooter on {fake.url}")
    if args.demo:
        fake.add_paired("02:00:00:00:00:01")
    try:
        while True:
            time.sleep(20)
            if args.demo:
                fake.press("02:00:00:00:00:01")
    except KeyboardInterrupt:
        fake.stop()


if __name__ == "__main__":
    main()
