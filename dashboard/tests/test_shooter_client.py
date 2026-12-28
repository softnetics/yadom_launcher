import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fake_shooter import FakeShooter  # noqa: E402
from shooter_client import ShooterClient, ShooterOffline, shooter_safe_name  # noqa: E402

MAC = "02:00:00:00:00:01"


class ShooterClientTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeShooter(port=0)
        self.fake.start()
        self.fake.add_paired(MAC, "b1")
        self.client = ShooterClient(self.fake.url)

    def tearDown(self):
        self.fake.stop()

    def test_fake_targets_shape_matches_firmware(self):
        # main/web.c send_targets: {"pairing": seconds_left, "targets": [...]}
        import json, urllib.request
        raw = json.loads(urllib.request.urlopen(self.fake.url + "/targets", timeout=2).read())
        self.assertEqual(set(raw), {"pairing", "targets"})
        self.assertEqual(self.client.targets()[0]["mac"], MAC)

    def test_unplaced_target_has_none_coordinates(self):
        t = self.client.targets()[0]
        self.assertEqual(t["mac"], MAC)
        self.assertIsNone(t["x"])

    def test_set_target_roundtrip(self):
        self.client.set_target(MAC, "desk 3", 2.1, 0.4, -0.6)
        t = self.client.targets()[0]
        self.assertEqual(t["name"], "desk 3")
        self.assertAlmostEqual(t["x"], 2.1, places=3)
        self.assertAlmostEqual(t["y"], 0.4, places=3)
        self.assertAlmostEqual(t["z"], -0.6, places=3)

    def test_unknown_mac_raises_valueerror(self):
        with self.assertRaises(ValueError):
            self.client.set_target("11:22:33:44:55:66", "x", 1, 1, -1)

    def test_presses_since(self):
        self.fake.press(MAC)
        self.fake.press(MAC)
        got = self.client.presses(1)
        self.assertEqual([p["id"] for p in got["presses"]], [2])
        self.assertEqual(got["next"], 3)
        self.assertEqual(got["presses"][0]["result"], 2)   # no position yet: YL_NO_TARGET

    def test_reboot_resets_ids(self):
        self.fake.press(MAC)
        boot = self.client.presses(0)["boot"]
        self.fake.reboot()
        self.fake.press(MAC)
        got = self.client.presses(0)
        self.assertNotEqual(got["boot"], boot)
        self.assertEqual([p["id"] for p in got["presses"]], [1])

    def test_fire_returns_result_and_logs_seq_zero(self):
        self.fake.fitted = True
        self.client.set_target(MAC, "b1", 2, 0, -0.5)
        self.assertEqual(self.client.fire(MAC)["result"], 0)
        self.assertEqual(self.client.presses(0)["presses"][-1]["seq"], 0)

    def test_pair_and_delete(self):
        self.client.pair(60)
        self.assertGreater(self.fake.pair_remaining(), 0)
        self.client.delete_target(MAC)
        self.assertEqual(self.client.targets(), [])

    def test_offline_raises(self):
        self.fake.set_online(False)
        with self.assertRaises(ShooterOffline):
            self.client.targets()


class SafeNameTest(unittest.TestCase):
    def test_thai_name_falls_back_to_mac(self):
        self.assertEqual(shooter_safe_name("โต๊ะ 3", MAC), "b-0001")

    def test_ascii_name_kept(self):
        self.assertEqual(shooter_safe_name("desk 3", MAC), "desk 3")

    def test_long_name_cut_to_19(self):
        self.assertEqual(shooter_safe_name("a" * 30, MAC), "a" * 19)

    def test_empty_name_falls_back(self):
        self.assertEqual(shooter_safe_name("", MAC), "b-0001")


if __name__ == "__main__":
    unittest.main()
