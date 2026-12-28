import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from geometry import MUZZLE_H, Pose, office_to_shooter, scale_from_points, shooter_to_office, sight_aim  # noqa: E402

POSE = Pose(1, 2, 90, 0.8)   # shooter at (1, 2) facing office +y, base 0.8 m above the floor


class GeometryTest(unittest.TestCase):
    def assertTriple(self, got, want):
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, w, places=6)

    def test_ahead_of_the_shooter(self):
        self.assertTriple(office_to_shooter(1, 3, 0.75, POSE), (1, 0, -0.05))

    def test_left_of_the_shooter(self):
        self.assertTriple(office_to_shooter(0, 2, 0.75, POSE), (0, 1, -0.05))

    def test_inverse(self):
        for x, y, h in [(1, 3, 0.75), (0, 2, 0.75), (-2.5, 7.1, 1.1)]:
            self.assertTriple(shooter_to_office(*office_to_shooter(x, y, h, POSE), POSE), (x, y, h))

    def test_scale_from_points(self):
        self.assertAlmostEqual(scale_from_points((0, 0), (300, 400), 5), 0.01)

    def test_scale_needs_two_different_points(self):
        with self.assertRaises(ValueError):
            scale_from_points((10, 10), (10, 10), 5)


class SightAimTest(unittest.TestCase):
    def test_straight_ahead_level(self):
        pan, tilt, inside = sight_aim(2, 0, MUZZLE_H)
        self.assertAlmostEqual(pan, 0)
        self.assertAlmostEqual(tilt, 0)
        self.assertTrue(inside)

    def test_left_is_plus_pan(self):
        self.assertAlmostEqual(sight_aim(1, 1, MUZZLE_H)[0], 45)

    def test_up_is_plus_tilt(self):
        self.assertAlmostEqual(sight_aim(1, 0, MUZZLE_H + 1)[1], 45)

    def test_nose_down_capped_at_15(self):
        self.assertAlmostEqual(sight_aim(0.5, 0, -1)[1], -15)

    def test_behind_is_clamped_and_flagged(self):
        pan, _, inside = sight_aim(-1, 0.1, 0)
        self.assertAlmostEqual(pan, 90)
        self.assertFalse(inside)


if __name__ == "__main__":
    unittest.main()
