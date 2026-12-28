import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fake_shooter import FakeShooter  # noqa: E402
from shooter_client import ShooterClient, ShooterOffline  # noqa: E402
from store import Store  # noqa: E402
from sync import Syncer  # noqa: E402

MAC = "02:00:00:00:00:01"


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = Store(pathlib.Path(self.dir.name) / "d.db")
        self.fake = FakeShooter(port=0)
        self.fake.start()
        self.store.update_settings(shooter_url=self.fake.url, shooter_x=1, shooter_y=2, heading_deg=90, base_h=0.8)
        self.sync = Syncer(self.store, lambda: ShooterClient(self.store.get_settings()["shooter_url"], timeout=1))

    def tearDown(self):
        self.fake.stop()
        self.store.close()
        self.dir.cleanup()

    def shooter_target(self):
        return self.fake.targets[MAC]

    def test_first_sync_imports_positions(self):
        self.fake.add_paired(MAC, "desk1")
        self.fake.targets[MAC].update(x=1.0, y=0.0, z=-0.05)   # 1 m ahead of a shooter facing +y
        self.sync.step()
        b = self.store.get_button(MAC)
        self.assertTrue(b["placed"])
        self.assertAlmostEqual(b["x"], 1)
        self.assertAlmostEqual(b["y"], 3)
        self.assertAlmostEqual(b["desk_h"], 0.75)
        self.assertEqual(b["name"], "desk1")
        self.assertTrue(self.store.get_settings()["imported"])

    def test_new_pairing_appears_unplaced(self):
        self.sync.step()
        self.fake.add_paired(MAC)
        self.sync.step()
        b = self.store.get_button(MAC)
        self.assertIsNotNone(b)
        self.assertFalse(b["placed"])

    def test_edit_pushed_in_shooter_frame(self):
        self.fake.add_paired(MAC)
        self.sync.step()
        self.store.update_button(MAC, x=1, y=3, desk_h=0.75, placed=True)
        self.sync.step()
        t = self.shooter_target()
        self.assertAlmostEqual(t["x"], 1, places=3)
        self.assertAlmostEqual(t["y"], 0, places=3)
        self.assertAlmostEqual(t["z"], -0.05, places=3)
        self.assertEqual(self.store.dirty_buttons(), [])

    def test_offline_edit_sent_on_reconnect(self):
        self.fake.add_paired(MAC)
        self.sync.step()
        self.fake.set_online(False)
        self.store.update_button(MAC, x=1, y=3, placed=True)
        self.sync.step()
        self.assertFalse(self.sync.online)
        self.fake.set_online(True)
        self.sync.step()
        self.assertTrue(self.sync.online)
        self.assertAlmostEqual(self.shooter_target()["x"], 1, places=3)

    def test_delete_while_offline_not_resurrected(self):
        self.fake.add_paired(MAC)
        self.sync.step()
        self.fake.set_online(False)
        self.store.mark_delete(MAC)
        self.sync.step()
        self.fake.set_online(True)
        self.sync.step()
        self.assertNotIn(MAC, self.fake.targets)
        self.assertIsNone(self.store.get_button(MAC))

    def test_reboot_keeps_reading_presses(self):
        self.fake.add_paired(MAC)
        self.sync.step()
        self.fake.press(MAC)
        self.sync.step()
        self.fake.reboot()
        self.fake.press(MAC)
        self.sync.step()
        self.assertEqual(len(self.store.recent_presses()), 2)
        self.assertIsNotNone(self.store.get_button(MAC)["last_seen"])

    def test_presses_not_stored_twice(self):
        self.fake.add_paired(MAC)
        self.fake.press(MAC)
        self.sync.step()
        self.sync.step()
        self.assertEqual(len(self.store.recent_presses()), 1)

    def place(self):
        self.fake.add_paired(MAC)
        self.sync.step()
        self.store.update_button(MAC, x=1, y=4, desk_h=0.8, placed=True)   # 2 m straight ahead
        self.sync.step()

    def test_press_turns_toward_the_button(self):
        self.place()
        self.fake.pan = 40
        self.store.update_button(MAC, x=0, y=3, desk_h=0.8, placed=True)   # 1 m ahead, 1 m left
        self.sync.step()
        self.assertEqual(self.fake.pan, 40)        # moving it on the map alone does not turn the shooter
        self.fake.press(MAC)
        self.sync.step()
        self.assertAlmostEqual(self.fake.pan, 45, places=1)
        self.assertEqual(self.fake.shots, [])

    def test_press_point_off_does_nothing(self):
        self.place()
        self.store.update_settings(press_point=False)
        self.fake.press(MAC)
        self.sync.step()
        self.assertEqual(self.fake.pan, 0)

    def test_press_the_shooter_fires_is_left_to_it(self):
        self.place()
        self.fake.fitted = True
        self.fake.pan = 7
        self.fake.press(MAC)                       # queued: the shooter aims and fires on its own
        self.sync.step()
        self.assertEqual(self.fake.pan, 7)

    def test_pose_change_repushes_all(self):
        self.fake.add_paired(MAC)
        self.sync.step()
        self.store.update_button(MAC, x=1, y=3, placed=True)
        self.sync.step()
        self.store.update_settings(heading_deg=0)   # now facing office +x: (1, 3) is 1 m to the left
        self.sync.step()
        t = self.shooter_target()
        self.assertAlmostEqual(t["x"], 0, places=3)
        self.assertAlmostEqual(t["y"], 1, places=3)

    def test_edit_during_push_is_not_lost(self):
        self.fake.add_paired(MAC)
        self.sync.step()
        self.store.update_button(MAC, x=1, y=3, placed=True)
        store = self.store

        class EditWhileSending(ShooterClient):
            def set_target(self, *a):
                super().set_target(*a)
                store.update_button(MAC, x=1, y=4)   # someone drags again while this request is out
        sync = Syncer(self.store, lambda: EditWhileSending(self.fake.url, timeout=1))
        sync.step()
        self.assertEqual([b["mac"] for b in self.store.dirty_buttons()], [MAC])
        self.sync.step()
        self.assertAlmostEqual(self.shooter_target()["x"], 2, places=3)   # (1, 4) is 2 m ahead

    def test_no_shooter_url_is_offline(self):
        self.store.update_settings(shooter_url=None)
        sync = Syncer(self.store, lambda: None)
        sync.step()
        self.assertFalse(sync.online)
        with self.assertRaises(ShooterOffline):
            sync.fire(MAC)


if __name__ == "__main__":
    unittest.main()
