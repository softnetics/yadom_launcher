import json
import pathlib
import struct
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fake_shooter import FakeShooter  # noqa: E402
from server import make_server  # noqa: E402

MAC = "02:00:00:00:00:01"


def tiny_png(w, h):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = b"".join(b"\0" + b"\0\0\0" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.fake = FakeShooter(port=0)
        self.fake.start()
        self.fake.add_paired(MAC, "b1")
        d = pathlib.Path(self.dir.name)
        self.httpd, self.app = make_server(0, d / "d.db", d, shooter_url=self.fake.url, start_sync=False)
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.app.syncer.step()

    def tearDown(self):
        self.app.close(self.httpd)
        self.fake.stop()
        self.dir.cleanup()

    def call(self, method, path, body=None, ctype="application/json"):
        data = body if isinstance(body, bytes) else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": ctype} if data is not None else {})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    def test_state_shape(self):
        code, st = self.call("GET", "/api/yadom/state")
        self.assertEqual(code, 200)
        self.assertEqual(set(st), {"settings", "shooter", "buttons", "presses"})
        self.assertTrue(st["shooter"]["online"])
        self.assertEqual(st["buttons"][0]["mac"], MAC)

    def test_put_then_get(self):
        code, _ = self.call("PUT", f"/api/yadom/buttons/{MAC}", {"name": "โต๊ะ 3", "x": 1.5, "y": 2, "placed": True})
        self.assertEqual(code, 200)
        b = self.call("GET", "/api/yadom/state")[1]["buttons"][0]
        self.assertEqual((b["name"], b["x"], b["y"], b["placed"], b["desk_h"]), ("โต๊ะ 3", 1.5, 2, True, 0.75))

    def test_bad_coordinate_is_400(self):
        code, body = self.call("PUT", f"/api/yadom/buttons/{MAC}", {"x": "abc"})
        self.assertEqual(code, 400)
        self.assertIn("error", body)

    def test_placing_without_position_is_400(self):
        # it would reach the sync loop with x = None and stop every push and press read after it
        self.assertEqual(self.call("PUT", f"/api/yadom/buttons/{MAC}", {"placed": True})[0], 400)
        self.assertEqual(self.call("PUT", f"/api/yadom/buttons/{MAC}", {"placed": True, "x": 1})[0], 400)
        self.assertEqual(self.call("PUT", f"/api/yadom/buttons/{MAC}", {"x": 1, "y": 2})[0], 200)
        self.assertEqual(self.call("PUT", f"/api/yadom/buttons/{MAC}", {"placed": True})[0], 200)   # has x/y now

    def test_unknown_field_is_400(self):
        self.assertEqual(self.call("PUT", f"/api/yadom/buttons/{MAC}", {"colour": 1})[0], 400)

    def test_unknown_button_is_404(self):
        self.assertEqual(self.call("PUT", "/api/yadom/buttons/11:22:33:44:55:66", {"x": 1})[0], 404)

    def test_delete_hides_button(self):
        self.assertEqual(self.call("DELETE", f"/api/yadom/buttons/{MAC}")[0], 200)
        self.assertEqual(self.call("GET", "/api/yadom/state")[1]["buttons"], [])

    def test_settings_put(self):
        self.assertEqual(self.call("PUT", "/api/yadom/settings", {"heading_deg": 0, "origin_px": [10, 20]})[0], 200)
        st = self.call("GET", "/api/yadom/state")[1]["settings"]
        self.assertEqual((st["heading_deg"], st["origin_px"]), (0, [10, 20]))
        self.assertEqual(self.call("PUT", "/api/yadom/settings", {"imported": True})[0], 400)
        self.assertEqual(self.call("PUT", "/api/yadom/settings", {"base_h": "high"})[0], 400)

    def test_new_origin_keeps_everything_where_it_is_on_the_plan(self):
        self.call("PUT", "/api/yadom/settings", {"m_per_px": 0.01, "origin_px": [100, 500], "shooter_x": 2, "shooter_y": 1})
        self.call("PUT", f"/api/yadom/buttons/{MAC}", {"x": 4, "y": 3, "placed": True})
        # new origin 1 m right and 2 m up of the old one: every office coordinate shifts by (-1, -2)
        self.assertEqual(self.call("PUT", "/api/yadom/settings", {"origin_px": [200, 300]})[0], 200)
        st = self.call("GET", "/api/yadom/state")[1]
        self.assertAlmostEqual(st["settings"]["shooter_x"], 1)
        self.assertAlmostEqual(st["settings"]["shooter_y"], -1)
        b = st["buttons"][0]
        self.assertAlmostEqual(b["x"], 3)
        self.assertAlmostEqual(b["y"], 1)

    def test_plan_upload_reads_size(self):
        code, body = self.call("POST", "/api/yadom/plan", tiny_png(37, 21), ctype="image/png")
        self.assertEqual((code, body), (200, {"w": 37, "h": 21}))
        st = self.call("GET", "/api/yadom/state")[1]["settings"]
        self.assertEqual((st["plan_w"], st["plan_h"]), (37, 21))
        with urllib.request.urlopen(self.base + "/plan", timeout=5) as r:
            self.assertEqual(r.read()[:4], b"\x89PNG")

    def test_plan_not_an_image_is_400(self):
        self.assertEqual(self.call("POST", "/api/yadom/plan", b"hello", ctype="image/png")[0], 400)

    def test_fire_online(self):
        code, body = self.call("POST", f"/api/yadom/buttons/{MAC}/fire")
        self.assertEqual(code, 200)
        self.assertEqual(body["result"], 2)   # no position on the fake yet

    def test_pair_and_fire_offline_are_503(self):
        self.fake.set_online(False)
        self.assertEqual(self.call("POST", "/api/yadom/pair", {"secs": 120})[0], 503)
        self.assertEqual(self.call("POST", f"/api/yadom/buttons/{MAC}/fire")[0], 503)

    def test_aim_not_fitted_points_by_line_of_sight(self):
        # shooter at the origin facing office +y (heading 90): a button 2 m up the plan is straight ahead
        self.call("PUT", "/api/yadom/settings", {"heading_deg": 90, "base_h": 0.75})
        code, body = self.call("POST", "/api/yadom/aim", {"x": 0, "y": 2, "desk_h": 0.75})
        self.assertEqual(code, 200)
        self.assertEqual((body["mode"], body["status"], body["fired"]), ("sight", "notFitted", False))
        self.assertAlmostEqual(body["pan"], 0, places=2)
        self.assertLess(body["tilt"], 0)            # desk level with the base: slightly below the muzzle
        self.assertAlmostEqual(self.fake.pan, body["pan"], places=2)
        self.assertAlmostEqual(self.fake.tilt, body["tilt"], places=2)

    def test_aim_fire_refused_until_fitted(self):
        body = self.call("POST", "/api/yadom/aim", {"x": 0, "y": 2, "desk_h": 0.75, "fire": True})[1]
        self.assertFalse(body["fired"])
        self.assertEqual(self.fake.shots, [])

    def test_aim_fitted_uses_ballistic_solution_and_fires(self):
        self.fake.fitted = True
        self.call("PUT", "/api/yadom/settings", {"heading_deg": 90, "base_h": 0.75})
        body = self.call("POST", "/api/yadom/aim", {"x": -1, "y": 1, "desk_h": 0.75})[1]
        self.assertEqual((body["mode"], body["status"]), ("ballistic", "ok"))
        self.assertAlmostEqual(body["pan"], 45, places=1)      # office -x is the shooter's left
        self.assertAlmostEqual(self.fake.pan, 45, places=1)
        body = self.call("POST", "/api/yadom/aim", {"x": -1, "y": 1, "desk_h": 0.75, "fire": True})[1]
        self.assertTrue(body["fired"])
        self.assertEqual(len(self.fake.shots), 1)

    def test_aim_bad_body_is_400_and_offline_503(self):
        self.assertEqual(self.call("POST", "/api/yadom/aim", {"x": 1})[0], 400)
        self.fake.set_online(False)
        self.assertEqual(self.call("POST", "/api/yadom/aim", {"x": 0, "y": 2, "desk_h": 0.75})[0], 503)

    def test_find_shooter_sets_url(self):
        self.app.find_by_mac = lambda mac: "10.0.0.5" if mac == "aa:bb:cc:dd:ee:ff" else None
        code, body = self.call("POST", "/api/yadom/find-shooter", {"mac": "AA:BB:CC:DD:EE:FF"})
        self.assertEqual((code, body), (200, {"url": "http://10.0.0.5"}))
        st = self.call("GET", "/api/yadom/state")[1]["settings"]
        self.assertEqual((st["shooter_url"], st["shooter_mac"]), ("http://10.0.0.5", "aa:bb:cc:dd:ee:ff"))

    def test_find_shooter_not_found_is_404(self):
        self.app.find_by_mac = lambda mac: None
        self.assertEqual(self.call("POST", "/api/yadom/find-shooter", {"mac": "aa:bb:cc:dd:ee:ff"})[0], 404)
        self.assertEqual(self.call("POST", "/api/yadom/find-shooter", {"mac": "nope"})[0], 400)

    def test_sections(self):
        self.assertEqual(self.call("GET", "/api/sections")[1], [{"name": "yadom", "title": "ยาดม"}])

    def test_static_refuses_paths_outside_static_without_touching_them(self):
        # a UNC path would make Windows open SMB to that host (and send this user's NTLM hash)
        for bad in ["/\\\\evil\\share\\a", "//evil/share/a", "/C:/Windows/win.ini", "/../server.py",
                    "/..\\server.py", "/static/../../x"]:
            self.assertIsNone(self.app.static_file(bad), bad)
        self.assertTrue(self.app.static_file("/style.css").name == "style.css")
        self.assertTrue(self.app.static_file("/").name == "index.html")

    def test_static_index(self):
        with urllib.request.urlopen(self.base + "/", timeout=5) as r:
            self.assertIn(b"<html", r.read().lower())


if __name__ == "__main__":
    unittest.main()
