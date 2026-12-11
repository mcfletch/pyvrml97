"""X3D's interpolation arithmetic, and the interpolator nodes that use it.

Linear interpolation between keys, the Hermite spline of the spline
interpolators, EaseInEaseOut's fraction curve and the squad of
SquadOrientationInterpolator (ISO/IEC 19775-1, 19.2).
"""

import math
import unittest

import numpy as np

from vrml.x3d import interpolation as ip
from vrml.x3d import runtime


def sent(node):
    return node.__dict__.get('value_changed')


class TestSegments(unittest.TestCase):
    def test_a_fraction_between_keys(self):
        self.assertEqual(ip.segment([0.0, 0.5, 1.0], 0.75), (1, 0.5))

    def test_before_the_first_and_after_the_last_key_hold_the_ends(self):
        self.assertEqual(ip.segment([0.2, 0.6], 0.0), (0, 0.0))
        self.assertEqual(ip.segment([0.2, 0.6], 1.0), (0, 1.0))

    def test_one_key_is_its_value(self):
        self.assertEqual(ip.segment([0.5], 0.9), (0, 0.0))


class TestLinear(unittest.TestCase):
    def test_a_value_per_key(self):
        found = ip.linear([0, 1], np.array([(0, 0), (2, 4)], 'f'), 0.25)
        self.assertTrue(np.allclose(found, (0.5, 1.0)))

    def test_several_values_per_key(self):
        values = np.array([(0, 0), (1, 1), (2, 2), (3, 3)], 'f')
        found = ip.linear([0, 1], values, 0.5, per_key=2)
        self.assertTrue(np.allclose(found, [(1, 1), (2, 2)]))


class TestOneSmallValue(unittest.TestCase):
    """A value of a few numbers, worked out a number at a time, is what the array arithmetic gives"""

    def test_a_value_is_the_straight_mix_of_the_keys_either_side(self):
        chance = np.random.default_rng(7)
        keys = np.sort(chance.random(6))
        for width in (2, 3, 4):
            values = chance.random((6, width)).astype('f')
            for fraction in (-0.5, 0.0, 0.2, 0.55, float(keys[2]), 0.9, 1.5):
                expected = [np.interp(fraction, keys, values[:, column].astype('d')) for column in range(width)]
                found = ip.linear(keys, values, fraction)
                self.assertEqual((found.shape, found.dtype), ((width,), np.dtype('d')))
                self.assertTrue(np.allclose(found, expected, rtol=0.0, atol=1e-12))

    def test_an_orientation_is_that_share_of_the_arc_between_the_keys(self):
        chance = np.random.default_rng(11)
        for _ in range(100):
            rotations = chance.normal(size=(2, 4))
            share = float(chance.random())
            a, b = (np.append(r[:3] / np.linalg.norm(r[:3]) * math.sin(r[3] / 2.0), math.cos(r[3] / 2.0)) for r in rotations)
            b = -b if a @ b < 0 else b
            angle = math.acos(min(1.0, float(a @ b)))
            expected = (math.sin((1 - share) * angle) * a + math.sin(share * angle) * b) / math.sin(angle)
            found = ip.quaternion_of(ip.orientation([0.0, 1.0], rotations, share))
            self.assertAlmostEqual(abs(float(found @ expected)), 1.0, places=12)

    def test_an_orientation_between_two_equal_rotations_is_that_rotation(self):
        found = ip.orientation([0.0, 1.0], [(0, 2, 0, 0.5), (0, 1, 0, 0.5)], 0.3)
        self.assertTrue(np.allclose(found, (0, 1, 0, 0.5)))

    def test_no_turn_is_given_about_z(self):
        found = ip.orientation([0.0, 1.0], [(0, 0, 0, 0), (1, 0, 0, 0)], 0.5)
        self.assertEqual(found.tolist(), [0.0, 0.0, 1.0, 0.0])


class TestSpline(unittest.TestCase):
    KEYS = (0.0, 0.3, 0.7, 1.0)
    VALUES = np.array([0.0, 2.0, -1.0, 4.0])

    def test_it_passes_through_every_key(self):
        for key, value in zip(self.KEYS, self.VALUES):
            self.assertAlmostEqual(float(ip.spline(self.KEYS, self.VALUES, key)), value, places=5)

    def test_an_open_curve_starts_and_ends_still(self):
        near = float(ip.spline(self.KEYS, self.VALUES, 0.001))
        self.assertAlmostEqual(near, 0.0, places=3)

    def test_given_velocities_set_the_tangents(self):
        slow = ip.spline([0, 1], np.array([0.0, 1.0]), 0.25, velocities=[0.0, 0.0])
        fast = ip.spline([0, 1], np.array([0.0, 1.0]), 0.25, velocities=[4.0, 4.0])
        self.assertGreater(float(fast), float(slow))

    def test_a_closed_curve_is_smooth_through_its_join(self):
        keys = [0.0, 0.25, 0.5, 0.75, 1.0]
        values = np.array([(1, 0), (0, 1), (-1, 0), (0, -1), (1, 0)], 'f')
        before = ip.spline(keys, values, 0.999, closed=True)
        after = ip.spline(keys, values, 0.001, closed=True)
        self.assertTrue(np.allclose(before[0], after[0], atol=1e-2))
        self.assertGreater(after[1] - before[1], 0.0)

    def test_normalised_velocities_have_the_curves_length(self):
        found = ip.tangents(np.array([[0.0], [1.0], [3.0]]),
                            velocities=[[1.0], [0.5], [2.0]], normalize=True)
        self.assertTrue(np.allclose(np.linalg.norm(found, axis=1), 3.0))

    def test_normalising_leaves_the_tangents_it_works_out(self):
        """19.2.3: normalizeVelocity applies to the velocities keyVelocity gives"""
        keys, values = (0.0, 0.1, 0.9, 1.0), np.array([0.0, 2.0, -1.0, 4.0])
        for fraction in (0.05, 0.5, 0.95):
            self.assertAlmostEqual(
                float(ip.spline(keys, values, fraction, normalize=True)),
                float(ip.spline(keys, values, fraction)))

    def test_normalising_end_velocities_leaves_the_middle(self):
        values = np.array([[0.0], [1.0], [3.0]])
        found = ip.tangents(values, velocities=[[1.0], [1.0]], normalize=True)
        self.assertTrue(np.allclose(found[:, 0], [3.0, 1.5, 3.0]))


class TestEase(unittest.TestCase):
    def test_no_easing_leaves_the_fraction(self):
        self.assertAlmostEqual(ip.ease([0, 1], [(0, 0), (0, 0)], 0.3), 0.3)

    def test_easing_out_starts_slowly(self):
        self.assertLess(ip.ease([0, 1], [(0, 0.5), (0, 0)], 0.1), 0.1)

    def test_easing_in_ends_slowly(self):
        self.assertGreater(ip.ease([0, 1], [(0, 0), (0.5, 0)], 0.9), 0.9)

    def test_the_ends_are_kept(self):
        for fraction in (0.0, 1.0):
            self.assertAlmostEqual(ip.ease([0, 1], [(0.3, 0.3), (0.3, 0.3)], fraction), fraction)


class TestSquad(unittest.TestCase):
    ROTATIONS = np.array([(0, 0, 1, 0), (0, 0, 1, 1.0), (0, 0, 1, 2.0), (0, 0, 1, 3.0)], 'f')

    def test_it_passes_through_every_key(self):
        keys = [0.0, 0.3, 0.6, 1.0]
        for key, rotation in zip(keys, self.ROTATIONS):
            found = ip.quaternion_of(ip.squad(keys, self.ROTATIONS, key))
            expected = ip.quaternion_of(rotation)
            self.assertAlmostEqual(abs(float(np.dot(found, expected))), 1.0, places=6)

    def test_it_passes_through_keys_about_different_axes(self):
        keys = [0.0, 0.4, 0.7, 1.0]
        rotations = [(1, 0, 0, 0.5), (0, 1, 0, 1.0), (0, 0, 1, 1.5), (1, 1, 0, 2.0)]
        for key, rotation in zip(keys, rotations):
            found = ip.quaternion_of(ip.squad(keys, rotations, key))
            expected = ip.quaternion_of(rotation)
            self.assertAlmostEqual(abs(float(np.dot(found, expected))), 1.0, places=6)

    def test_rotations_about_one_axis_turn_about_it(self):
        found = ip.squad([0.0, 1.0], self.ROTATIONS[:2], 0.5)
        self.assertTrue(np.allclose(found[:3], (0, 0, 1), atol=1e-5))
        self.assertAlmostEqual(found[3], 0.5, places=4)

    def test_a_quaternion_round_trip(self):
        rotation = (1 / math.sqrt(3),) * 3 + (1.2,)
        back = ip.rotation_of(ip.quaternion_of(rotation))
        self.assertTrue(np.allclose(back, rotation, atol=1e-6))


class TestTheNodes(unittest.TestCase):
    def test_a_2d_position_interpolator(self):
        made = runtime.PositionInterpolator2D(key=[0, 1], keyValue=[(0, 0), (2, 2)])
        made.set_fraction = 0.5
        self.assertTrue(np.allclose(sent(made), (1, 1)))

    def test_a_2d_coordinate_interpolator(self):
        made = runtime.CoordinateInterpolator2D(key=[0, 1], keyValue=[(0, 0), (1, 1), (2, 2), (3, 3)])
        made.set_fraction = 1.0
        self.assertTrue(np.allclose(sent(made), [(2, 2), (3, 3)]))

    def test_a_spline_position_interpolator(self):
        made = runtime.SplinePositionInterpolator(key=[0, 1], keyValue=[(0, 0, 0), (1, 2, 3)])
        made.set_fraction = 1.0
        self.assertTrue(np.allclose(sent(made), (1, 2, 3)))

    def test_a_spline_scalar_interpolator(self):
        made = runtime.SplineScalarInterpolator(key=[0, 1], keyValue=[1.0, 3.0])
        made.set_fraction = 0.5
        self.assertAlmostEqual(float(sent(made)), 2.0)

    def test_an_ease_in_ease_out(self):
        made = runtime.EaseInEaseOut(key=[0, 1], easeInEaseOut=[(0, 0), (0, 0)])
        made.set_fraction = 0.4
        self.assertAlmostEqual(made.__dict__['modifiedFraction_changed'], 0.4)

    def test_a_squad_orientation_interpolator(self):
        made = runtime.SquadOrientationInterpolator(
            key=[0, 1], keyValue=[(0, 1, 0, 0), (0, 1, 0, 1)])
        made.set_fraction = 0.5
        self.assertAlmostEqual(float(sent(made)[3]), 0.5, places=4)

    def test_a_position_interpolator(self):
        made = runtime.PositionInterpolator(key=[0, 0.5, 1],
                                            keyValue=[(0, 0, 0), (2, 0, 0), (2, 4, 0)])
        made.set_fraction = 0.75
        self.assertTrue(np.allclose(sent(made), (2, 2, 0)))

    def test_a_scalar_interpolator_answers_its_value(self):
        made = runtime.ScalarInterpolator(key=[0, 1], keyValue=[10.0, 20.0])
        self.assertAlmostEqual(float(made.on_set_fraction(0.25)), 12.5)
        self.assertAlmostEqual(float(sent(made)), 12.5)

    def test_an_orientation_interpolator_turns_the_shorter_way(self):
        made = runtime.OrientationInterpolator(key=[0, 1],
                                               keyValue=[(0, 1, 0, 0), (0, 1, 0, 1.0)])
        made.set_fraction = 0.5
        found = sent(made)
        self.assertTrue(np.allclose(found[:3], (0, 1, 0)))
        self.assertAlmostEqual(float(found[3]), 0.5, places=6)

    def test_a_colour_interpolator_runs_in_hsv(self):
        """19.4.2: red to green passes through yellow, not a dark brown"""
        made = runtime.ColorInterpolator(key=[0, 1], keyValue=[(1, 0, 0), (0, 1, 0)])
        made.set_fraction = 0.5
        self.assertTrue(np.allclose(sent(made), (1, 1, 0), atol=1e-6))

    def test_a_colours_hue_goes_the_shorter_way_round(self):
        made = runtime.ColorInterpolator(key=[0, 1], keyValue=[(1, 0, 0.5), (1, 0.5, 0)])
        made.set_fraction = 0.5
        self.assertTrue(np.allclose(sent(made), (1, 0, 0), atol=1e-6))

    def test_a_coordinate_interpolator(self):
        made = runtime.CoordinateInterpolator(
            key=[0, 1], keyValue=[(0, 0, 0), (1, 0, 0), (0, 2, 0), (1, 2, 0)])
        made.set_fraction = 0.5
        self.assertTrue(np.allclose(sent(made), [(0, 1, 0), (1, 1, 0)]))

    def test_a_normal_interpolator_stays_on_the_sphere(self):
        made = runtime.NormalInterpolator(key=[0, 1], keyValue=[(1, 0, 0), (0, 1, 0)])
        made.set_fraction = 0.5
        found = np.asarray(sent(made)).reshape(-1, 3)
        root = 1.0 / np.sqrt(2.0)
        self.assertTrue(np.allclose(found, [(root, root, 0)]))

    def test_a_splines_curve_follows_each_field(self):
        made = runtime.SplineScalarInterpolator(key=[0, 0.5, 1], keyValue=[0.0, 2.0, 1.0])
        edits = [('keyValue', [0.0, 3.0, 1.0]), ('key', [0, 0.25, 1]),
                 ('keyVelocity', [1.0, 1.0, 1.0]), ('normalizeVelocity', True),
                 ('keyValue', [1.0, 3.0, 1.0]), ('closed', True)]
        for name, value in edits:
            before = float(made.on_set_fraction(0.4))
            setattr(made, name, value)
            with self.subTest(field=name):
                self.assertNotAlmostEqual(float(made.on_set_fraction(0.4)), before)

    def test_a_squads_curve_follows_its_keys(self):
        made = runtime.SquadOrientationInterpolator(
            key=[0, 0.5, 1], keyValue=[(0, 1, 0, 0), (0, 1, 0, 1), (1, 0, 0, 1)])
        before = made.on_set_fraction(0.3).copy()
        made.keyValue = [(0, 1, 0, 0), (0, 1, 0, 2), (1, 0, 0, 1)]
        self.assertFalse(np.allclose(made.on_set_fraction(0.3), before))
        before = made.on_set_fraction(0.3).copy()
        made.key = [0, 0.8, 1]
        self.assertFalse(np.allclose(made.on_set_fraction(0.3), before))

    def test_no_keys_sends_nothing(self):
        made = runtime.SplineScalarInterpolator()
        made.set_fraction = 0.5
        self.assertIsNone(sent(made))


if __name__ == '__main__':
    unittest.main()
