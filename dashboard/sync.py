"""Keeps the dashboard and the shooter in step: one step() a second, from a background thread.

The dashboard holds the truth (office coordinates, desk heights); the shooter keeps a copy in its
own frame so it fires without us. New pairings, presses and the shooter's first positions come
back from the shooter.
"""
import threading
import time

from geometry import Pose, office_to_shooter, shooter_to_office, sight_aim
from shooter_client import ShooterOffline

YL_QUEUED = 0   # common/yadom_link.h: the shooter queued the shot and will fire it itself


def _pose(st):
    return Pose(st["shooter_x"], st["shooter_y"], st["heading_deg"], st["base_h"])


class Syncer:
    def __init__(self, store, client_factory, interval=1.0):
        self.store = store
        self.client_factory = client_factory   # -> ShooterClient, or None when no address is set
        self.interval = interval
        self.online = False
        self.last_error = None
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------ thread
    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run(self):
        while not self._stop.is_set():
            try:
                self.step()
            except Exception as e:   # keep polling whatever happens
                self.last_error = f"{type(e).__name__}: {e}"
            self._stop.wait(self.interval)

    # ------------------------------------------------------------ one poll
    def step(self):
        with self._lock:
            client = self.client_factory()
            if client is None:
                self.online, self.last_error = False, "no shooter address set"
                return
            try:
                targets = client.targets()
            except ShooterOffline as e:
                self.online, self.last_error = False, str(e)
                return
            if not self.online:
                self.store.mark_all_dirty()   # whatever changed while it was away goes again
            self.online, self.last_error = True, None
            try:
                self._sync(client, targets)
            except ShooterOffline as e:
                self.online, self.last_error = False, str(e)

    def _sync(self, client, targets):
        st = self.store.get_settings()
        pose = _pose(st)
        if not st["imported"]:
            for t in targets:
                self.store.add_unplaced(t["mac"], t["name"])
                if None not in (t["x"], t["y"], t["z"]):
                    x, y, h = shooter_to_office(t["x"], t["y"], t["z"], pose)
                    self.store.update_button(t["mac"], x=x, y=y, desk_h=h, placed=True)
                    self.store.clear_dirty(t["mac"])   # it came from the shooter: nothing to send
            self.store.update_settings(imported=True)

        pending = set(self.store.pending_deletes())
        for t in targets:
            if t["mac"] not in pending and self.store.get_button(t["mac"]) is None:
                self.store.add_unplaced(t["mac"], t["name"])

        on_shooter = {t["mac"] for t in targets}
        for mac in pending:
            if mac in on_shooter:
                client.delete_target(mac)
            self.store.forget(mac)

        for b in self.store.dirty_buttons():
            if b["mac"] not in on_shooter:
                continue   # not paired with this shooter (yet)
            client.set_target(b["mac"], b["name"], *office_to_shooter(b["x"], b["y"], b["desk_h"], pose))
            self.store.clear_dirty(b["mac"], b["gen"])   # unless it was edited meanwhile

        self._read_presses(client)

    def _read_presses(self, client):
        boot, since = self.store.press_cursor()
        got = client.presses(since)
        if got["boot"] != boot and since:   # the shooter rebooted: its ids started over
            got = client.presses(0)
        now = time.time()
        for p in got["presses"]:
            self.store.add_press(p["mac"], p["seq"], p["result"], p["pos"], at=now)
            self.store.seen(p["mac"], now)
        self.store.set_press_cursor(got["boot"], got["next"] - 1)
        # Turn toward the newest real press the shooter isn't firing on itself (not calibrated,
        # out of range, empty..). Skipped on the very first read: those presses are old.
        real = [p for p in got["presses"] if p["seq"] and p["result"] != YL_QUEUED]
        if real and boot is not None and self.store.get_settings()["press_point"]:
            b = self.store.get_button(real[-1]["mac"])
            if b and b["placed"]:
                self._aim(client, b["x"], b["y"], b["desk_h"])

    # ------------------------------------------------------------ pass-throughs
    def _client(self):
        client = self.client_factory()
        if client is None:
            raise ShooterOffline("no shooter address set")
        return client

    def fire(self, mac) -> dict:
        return self._client().fire(mac)

    def aim(self, x, y, desk_h, fire=False) -> dict:
        """Turn the shooter toward an office point. The ballistic solution once the shooter is
        calibrated (and fire=True shoots it); before that, straight along the line of sight."""
        return self._aim(self._client(), x, y, desk_h, fire)

    def _aim(self, client, x, y, desk_h, fire=False) -> dict:
        xs, ys, zs = office_to_shooter(x, y, desk_h, _pose(self.store.get_settings()))
        sol = client.aim(xs, ys, zs, fire=fire)
        if sol["status"] == "ok":
            if not sol.get("fired"):
                client.point(sol["pan"], sol["tilt"])
            return {"mode": "ballistic", "status": "ok", "pan": sol["pan"], "tilt": sol["tilt"],
                    "fired": bool(sol.get("fired"))}
        pan, tilt, inside = sight_aim(xs, ys, zs)
        client.point(pan, tilt)
        return {"mode": "sight", "status": sol["status"] if inside else "outsidePan",
                "pan": round(pan, 2), "tilt": round(tilt, 2), "fired": False}

    def pair(self, secs=120):
        self._client().pair(secs)
