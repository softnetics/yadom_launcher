import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from store import Store  # noqa: E402

A, B = "02:00:00:00:00:01", "aa:bb:cc:dd:ee:ff"


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.dir.name) / "d.db"
        self.s = Store(self.path)

    def tearDown(self):
        self.s.close()
        self.dir.cleanup()

    def test_defaults(self):
        st = self.s.get_settings()
        self.assertEqual((st["shooter_x"], st["shooter_y"], st["heading_deg"], st["base_h"]), (0, 0, 90, 0.0))
        self.assertIsNone(st["plan_file"])
        self.assertIsNone(st["m_per_px"])
        self.assertIsNone(st["shooter_url"])
        self.assertFalse(st["imported"])

    def test_unknown_setting_rejected(self):
        with self.assertRaises(KeyError):
            self.s.update_settings(colour="red")

    def test_add_unplaced_mac_lowercased(self):
        self.s.add_unplaced(A.upper(), "b1")
        b = self.s.get_button(A)
        self.assertFalse(b["placed"])
        self.assertIsNone(b["x"])

    def test_placing_fills_desk_height(self):
        self.s.add_unplaced(A, "b1")
        self.s.update_button(A, x=1.0, y=2.0, placed=True)
        b = self.s.get_button(A)
        self.assertEqual(b["desk_h"], 0.75)
        self.assertTrue(b["dirty"])

    def test_pose_change_marks_placed_buttons_dirty(self):
        self.s.add_unplaced(A, "a")
        self.s.add_unplaced(B, "b")
        self.s.update_button(A, x=1, y=1, placed=True)
        self.s.clear_dirty(A)
        self.s.update_settings(heading_deg=0)
        self.assertEqual([b["mac"] for b in self.s.dirty_buttons()], [A])

    def test_mark_delete_until_forget(self):
        self.s.add_unplaced(A, "a")
        self.s.mark_delete(A)
        self.assertTrue(self.s.get_button(A)["pending_delete"])
        self.assertNotIn(A, [b["mac"] for b in self.s.list_buttons()])   # hidden from the page
        self.s.forget(A)
        self.assertIsNone(self.s.get_button(A))

    def test_presses_and_cursor(self):
        self.s.add_press(A, 3, 0, 1, at=100.0)
        self.s.add_press(A, 4, 1, 0, at=101.0)
        self.assertEqual([p["seq"] for p in self.s.recent_presses()], [4, 3])   # newest first
        self.assertEqual(self.s.press_cursor(), (None, 0))
        self.s.set_press_cursor(42, 7)
        self.assertEqual(self.s.press_cursor(), (42, 7))
        self.assertNotIn("press_cursor", self.s.get_settings())   # internal, not a page setting

    def test_survives_reopen(self):
        self.s.add_unplaced(A, "a")
        self.s.update_settings(base_h=0.9)
        self.s.close()
        self.s = Store(self.path)
        self.assertEqual(self.s.get_settings()["base_h"], 0.9)
        self.assertIsNotNone(self.s.get_button(A))


if __name__ == "__main__":
    unittest.main()
