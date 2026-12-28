"""The dashboard's data: settings, buttons and presses in one SQLite file. Thread-safe."""
import json
import sqlite3
import threading

DEFAULT_DESK_H = 0.75   # m, filled in when a button is placed without a desk height

DEFAULTS = {
    "plan_file": None,      # file name under the data dir
    "plan_w": None,         # image size in px
    "plan_h": None,
    "m_per_px": None,       # scale; None = no plan scale yet (plain grid)
    "origin_px": None,      # [px, py] of the office origin on the image
    "shooter_x": 0,         # office m
    "shooter_y": 0,
    "heading_deg": 90,      # shooter +x vs office +x, CCW; 90 = faces up the page
    "base_h": 0.0,          # shooter base above the floor, m
    "shooter_url": None,
    "shooter_mac": None,
    "imported": False,      # first sync with the shooter done
    "press_point": True,    # a press the shooter won't fire on turns it toward that button
}
POSE_KEYS = {"shooter_x", "shooter_y", "heading_deg", "base_h"}
BUTTON_FIELDS = {"name", "x", "y", "desk_h", "placed"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS buttons (
    mac TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '',
    x REAL, y REAL, desk_h REAL, placed INTEGER NOT NULL DEFAULT 0,
    dirty INTEGER NOT NULL DEFAULT 0, gen INTEGER NOT NULL DEFAULT 0, pending_delete INTEGER NOT NULL DEFAULT 0, last_seen REAL);
CREATE TABLE IF NOT EXISTS presses (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL, mac TEXT, seq INTEGER, result INTEGER, pos INTEGER);
"""


def _button(row):
    if row is None:
        return None
    b = dict(row)
    for k in ("placed", "dirty", "pending_delete"):
        b[k] = bool(b[k])
    return b


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        if "gen" not in [r[1] for r in self.db.execute("PRAGMA table_info(buttons)")]:   # older file
            self.db.execute("ALTER TABLE buttons ADD COLUMN gen INTEGER NOT NULL DEFAULT 0")
        self.lock = threading.Lock()

    def close(self):
        self.db.close()

    # ------------------------------------------------------------ settings
    def get_settings(self) -> dict:
        with self.lock:
            st = dict(DEFAULTS)
            for k, v in self.db.execute("SELECT key, value FROM settings"):
                if k in DEFAULTS:   # internal keys (press_cursor) stay out
                    st[k] = json.loads(v)
            return st

    def update_settings(self, **kw):
        for k in kw:
            if k not in DEFAULTS:
                raise KeyError(k)
        with self.lock, self.db:
            for k, v in kw.items():
                self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (k, json.dumps(v)))
            if POSE_KEYS & kw.keys():
                self.db.execute("UPDATE buttons SET dirty = 1, gen = gen + 1 WHERE placed = 1")

    def shift_office(self, dx, dy):
        """The origin moved by (dx, dy) office metres: renumber the shooter and every button so they
        stay where they are on the plan. Nothing moves in the shooter's own frame."""
        st = self.get_settings()
        with self.lock, self.db:
            for k, v in (("shooter_x", st["shooter_x"] - dx), ("shooter_y", st["shooter_y"] - dy)):
                self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (k, json.dumps(v)))
            self.db.execute("UPDATE buttons SET x = x - ?, y = y - ? WHERE x IS NOT NULL", (dx, dy))

    # ------------------------------------------------------------ buttons
    def list_buttons(self) -> list:
        with self.lock:
            return [_button(r) for r in self.db.execute(
                "SELECT * FROM buttons WHERE pending_delete = 0 ORDER BY name, mac")]

    def get_button(self, mac):
        with self.lock:
            return _button(self.db.execute("SELECT * FROM buttons WHERE mac = ?", (mac.lower(),)).fetchone())

    def add_unplaced(self, mac, name=""):
        with self.lock, self.db:
            self.db.execute("INSERT OR IGNORE INTO buttons (mac, name) VALUES (?, ?)", (mac.lower(), name or ""))

    def update_button(self, mac, **fields):
        bad = set(fields) - BUTTON_FIELDS
        if bad:
            raise KeyError(", ".join(sorted(bad)))
        mac = mac.lower()
        with self.lock, self.db:
            row = self.db.execute("SELECT * FROM buttons WHERE mac = ?", (mac,)).fetchone()
            if row is None:
                raise KeyError(mac)
            if fields.get("placed") and fields.get("desk_h") is None and row["desk_h"] is None:
                fields["desk_h"] = DEFAULT_DESK_H
            if "placed" in fields:
                fields["placed"] = int(bool(fields["placed"]))
            sets = ", ".join(f"{k} = ?" for k in fields)
            self.db.execute(f"UPDATE buttons SET {sets}, dirty = 1, gen = gen + 1 WHERE mac = ?", (*fields.values(), mac))

    def seen(self, mac, at):
        with self.lock, self.db:
            self.db.execute("UPDATE buttons SET last_seen = ? WHERE mac = ?", (at, mac.lower()))

    def mark_delete(self, mac):
        with self.lock, self.db:
            self.db.execute("UPDATE buttons SET pending_delete = 1 WHERE mac = ?", (mac.lower(),))

    def pending_deletes(self) -> list:
        with self.lock:
            return [r["mac"] for r in self.db.execute("SELECT mac FROM buttons WHERE pending_delete = 1")]

    def forget(self, mac):
        with self.lock, self.db:
            self.db.execute("DELETE FROM buttons WHERE mac = ?", (mac.lower(),))

    def dirty_buttons(self) -> list:
        with self.lock:
            return [_button(r) for r in self.db.execute(
                "SELECT * FROM buttons WHERE dirty = 1 AND placed = 1 AND pending_delete = 0")]

    def clear_dirty(self, mac, gen=None):
        """Sent. With gen (from dirty_buttons), only if nothing changed it since: an edit made while
        the request was out stays dirty and goes next time."""
        with self.lock, self.db:
            if gen is None:
                self.db.execute("UPDATE buttons SET dirty = 0 WHERE mac = ?", (mac.lower(),))
            else:
                self.db.execute("UPDATE buttons SET dirty = 0 WHERE mac = ? AND gen = ?", (mac.lower(), gen))

    def mark_all_dirty(self):
        with self.lock, self.db:
            self.db.execute("UPDATE buttons SET dirty = 1, gen = gen + 1 WHERE placed = 1")

    # ------------------------------------------------------------ presses
    def add_press(self, mac, seq, result, pos, at):
        with self.lock, self.db:
            self.db.execute("INSERT INTO presses (at, mac, seq, result, pos) VALUES (?, ?, ?, ?, ?)",
                            (at, mac.lower(), seq, result, pos))

    def recent_presses(self, limit=50, mac=None) -> list:
        q = ("SELECT p.at, p.mac, p.seq, p.result, p.pos, b.name FROM presses p "
             "LEFT JOIN buttons b ON b.mac = p.mac")
        args = []
        if mac:
            q += " WHERE p.mac = ?"
            args.append(mac.lower())
        q += " ORDER BY p.id DESC LIMIT ?"
        args.append(limit)
        with self.lock:
            return [dict(r) for r in self.db.execute(q, args)]

    def press_cursor(self):
        st = self.get_settings_raw("press_cursor")
        return tuple(st) if st else (None, 0)

    def set_press_cursor(self, boot, since):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('press_cursor', ?)", (json.dumps([boot, since]),))

    def get_settings_raw(self, key):
        with self.lock:
            r = self.db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return json.loads(r[0]) if r else None
