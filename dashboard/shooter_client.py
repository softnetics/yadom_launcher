"""Talks to the yadom shooter's HTTP API (main/web.c). The dashboard always calls the shooter."""
import json
import re
import urllib.error
import urllib.request

NAME_MAX = 19   # target_t.name is 20 bytes


class ShooterOffline(Exception):
    """The shooter didn't answer."""


def shooter_safe_name(name: str, mac: str) -> str:
    """A name the shooter stores as-is: it keeps 19 bytes and does not percent-decode."""
    name = (name or "").strip()
    if name and re.fullmatch(r"[A-Za-z0-9 _-]+", name):
        return name[:NAME_MAX]
    return "b-" + mac.lower().replace(":", "")[-4:]


def _num(v: float) -> str:
    return f"{v:.3f}"


class ShooterClient:
    def __init__(self, base_url: str, timeout: float = 2.0):
        self.base = base_url.rstrip("/")
        self.timeout = timeout

    def _get(self, path: str):
        try:
            with urllib.request.urlopen(self.base + path, timeout=self.timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 400:
                raise ValueError(e.read().decode(errors="replace").strip()) from None
            raise ShooterOffline(f"HTTP {e.code}") from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ShooterOffline(str(e)) from None

    def targets(self) -> list:
        return self._get("/targets")["targets"]   # {"pairing": secs_left, "targets": [...]}

    def set_target(self, mac: str, name: str, x: float, y: float, z: float) -> None:
        safe = shooter_safe_name(name, mac).replace(" ", "+")
        self._get(f"/target?mac={mac}&name={safe}&x={_num(x)}&y={_num(y)}&z={_num(z)}")

    def delete_target(self, mac: str) -> None:
        self._get(f"/target/delete?mac={mac}")

    def pair(self, secs: int = 120) -> None:
        self._get(f"/pair?on=1&secs={int(secs)}")

    def presses(self, since: int) -> dict:
        return self._get(f"/presses?since={int(since)}")

    def aim(self, x: float, y: float, z: float, fire: bool = False) -> dict:
        """Ballistic solution for a point in the shooter frame; fire=True shoots it when it is ok.
        {"status": ok|outsidePan|tooClose|tooFar|notFitted, "pan", "tilt" (+ = nose up), "fired", ..}"""
        return self._get(f"/aim?x={_num(x)}&y={_num(y)}&z={_num(z)}" + ("&fire=1" if fire else ""))

    def point(self, pan: float, tilt: float) -> None:
        """Turn the head (deg, tilt + = nose up). Wheels and pusher stay as they are."""
        self._get(f"/set?pan={pan:.2f}&tilt={tilt:.2f}")

    def fire(self, mac: str) -> dict:
        return self._get(f"/target/fire?mac={mac}")
