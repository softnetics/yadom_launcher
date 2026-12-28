"""The yadom shooter section: buttons on the office plan, presses, pairing, test fire, plan config."""
import math
import struct

from shooter_client import ShooterOffline
from store import DEFAULTS

NAME = "yadom"
TITLE = "ยาดม"
MAC = r"(?P<mac>[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5})"
EDITABLE_SETTINGS = set(DEFAULTS) - {"imported", "plan_file", "plan_w", "plan_h"}
NUMBER_SETTINGS = {"m_per_px", "shooter_x", "shooter_y", "heading_deg", "base_h"}
PLAN_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def _err(status, message):
    from server import HttpError
    return HttpError(status, message)


def _number(v, key, allow_none=False):
    if v is None and allow_none:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise _err(400, f"{key} must be a number")
    return v


def image_size(data: bytes):
    """(w, h) of a PNG, JPEG or WebP, read from its header. None if it isn't one."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                return None
            marker, seg = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            i += 2 + seg
        return None
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        kind = data[12:16]
        if kind == b"VP8 ":
            w, h = struct.unpack("<HH", data[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if kind == b"VP8L":
            b = data[21:25]
            return 1 + (((b[1] & 0x3F) << 8) | b[0]), 1 + (((b[3] & 0xF) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
        if kind == b"VP8X":
            return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
    return None


def routes(app):
    store, syncer = app.store, app.syncer

    def state(req):
        return 200, {
            "settings": store.get_settings(),
            "shooter": {"url": store.get_settings()["shooter_url"], "online": syncer.online, "error": syncer.last_error},
            "buttons": [{k: b[k] for k in ("mac", "name", "x", "y", "desk_h", "placed", "last_seen")}
                        for b in store.list_buttons()],
            "presses": store.recent_presses(50),
        }

    def put_button(req):
        mac = req.match["mac"].lower()
        if store.get_button(mac) is None or store.get_button(mac)["pending_delete"]:
            raise _err(404, "no such button")
        body = req.json()
        fields = {}
        for k, v in body.items():
            if k == "name":
                if not isinstance(v, str) or len(v) > 40:
                    raise _err(400, "name must be text, up to 40 characters")
                fields[k] = v.strip()
            elif k in ("x", "y", "desk_h"):
                fields[k] = _number(v, k)
            elif k == "placed":
                if not isinstance(v, bool):
                    raise _err(400, "placed must be true or false")
                fields[k] = v
            else:
                raise _err(400, f"unknown field {k}")
        row = store.get_button(mac)
        if fields.get("placed") and None in (fields.get("x", row["x"]), fields.get("y", row["y"])):
            raise _err(400, "a placed button needs x and y")
        store.update_button(mac, **fields)
        return 200, {"ok": True}

    def delete_button(req):
        mac = req.match["mac"].lower()
        if store.get_button(mac) is None:
            raise _err(404, "no such button")
        store.mark_delete(mac)
        return 200, {"ok": True}

    def put_settings(req):
        body = req.json()
        for k, v in body.items():
            if k not in EDITABLE_SETTINGS:
                raise _err(400, f"unknown setting {k}")
            if k in NUMBER_SETTINGS:
                _number(v, k, allow_none=(k == "m_per_px"))
            elif k == "press_point":
                if not isinstance(v, bool):
                    raise _err(400, "press_point must be true or false")
            elif k == "origin_px":
                if v is not None and not (isinstance(v, list) and len(v) == 2):
                    raise _err(400, "origin_px must be [x, y]")
                if v is not None:
                    for c in v:
                        _number(c, k)
            elif v is not None and not isinstance(v, str):
                raise _err(400, f"{k} must be text")
        old = store.get_settings()
        new_origin = body.get("origin_px")
        if new_origin and old["origin_px"] and old["m_per_px"]:
            mpp = old["m_per_px"]
            store.shift_office((new_origin[0] - old["origin_px"][0]) * mpp, (old["origin_px"][1] - new_origin[1]) * mpp)
        store.update_settings(**body)
        return 200, {"ok": True}

    def upload_plan(req):
        ext = PLAN_TYPES.get((req.headers.get("Content-Type") or "").split(";")[0].strip())
        if not ext:
            raise _err(400, "plan must be PNG, JPEG or WebP")
        size = image_size(req.body)
        if not size:
            raise _err(400, "not a readable image")
        name = f"plan.{ext}"
        (app.data_dir / name).write_bytes(req.body)
        store.update_settings(plan_file=name, plan_w=size[0], plan_h=size[1])
        return 200, {"w": size[0], "h": size[1]}

    def pair(req):
        secs = req.json().get("secs", 120) if req.body else 120
        _number(secs, "secs")
        try:
            syncer.pair(int(secs))
        except ShooterOffline as e:
            raise _err(503, f"shooter offline: {e}") from None
        return 200, {"ok": True, "secs": int(secs)}

    def fire(req):
        try:
            return 200, syncer.fire(req.match["mac"].lower())
        except ShooterOffline as e:
            raise _err(503, f"shooter offline: {e}") from None

    def aim(req):
        body = req.json()
        x, y, h = (_number(body.get(k), k) for k in ("x", "y", "desk_h"))
        try:
            return 200, syncer.aim(x, y, h, fire=body.get("fire") is True)
        except ShooterOffline as e:
            raise _err(503, f"shooter offline: {e}") from None

    def find_shooter(req):
        import re
        mac = str(req.json().get("mac", "")).strip().lower()
        if not re.fullmatch(MAC, mac):
            raise _err(400, "need mac aa:bb:cc:dd:ee:ff")
        ip = app.find_by_mac(mac)
        if not ip:
            raise _err(404, "not found on this network: is the shooter on and on the same WiFi?")
        url = f"http://{ip}"
        store.update_settings(shooter_url=url, shooter_mac=mac)
        return 200, {"url": url}

    return [
        ("POST", r"/api/yadom/find-shooter", find_shooter),
        ("GET", r"/api/yadom/state", state),
        ("PUT", rf"/api/yadom/buttons/{MAC}", put_button),
        ("DELETE", rf"/api/yadom/buttons/{MAC}", delete_button),
        ("POST", rf"/api/yadom/buttons/{MAC}/fire", fire),
        ("POST", r"/api/yadom/pair", pair),
        ("POST", r"/api/yadom/aim", aim),
        ("PUT", r"/api/yadom/settings", put_settings),
        ("POST", r"/api/yadom/plan", upload_plan),
    ]
