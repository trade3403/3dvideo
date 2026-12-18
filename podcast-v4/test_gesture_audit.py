import math
import unittest

import numpy as np

from gesture_audit import (
    angle_deg,
    angle_steps,
    relative_angles,
    repair_isolated_reversals,
    rotate,
    normalize_handedness,
)


class GestureAuditTests(unittest.TestCase):
    def test_angle_measurement_is_stable(self):
        self.assertAlmostEqual(angle_deg(np.array([1.0, 0.0]), np.array([0.0, 1.0])), 90.0)
        self.assertAlmostEqual(angle_deg(np.array([1.0, 0.0]), np.array([-1.0, 0.0])), 180.0)

    def test_isolated_one_frame_reversal_is_detected_and_repaired(self):
        angles = np.radians([0.0, 2.0, 179.0, 3.0, 4.0])
        vectors = np.array([[[math.cos(a), math.sin(a)]] for a in angles])
        repaired, flags = repair_isolated_reversals(vectors)
        self.assertTrue(flags[2, 0])
        self.assertFalse(flags[1, 0])
        self.assertFalse(flags[3, 0])
        self.assertLess(float(np.max(angle_steps(repaired)[1:])), 5.0)
        # Repair changes direction only; original vector length remains fixed.
        np.testing.assert_allclose(
            np.linalg.norm(repaired, axis=2),
            np.linalg.norm(vectors, axis=2),
            atol=1e-12,
        )

    def test_sustained_turn_is_not_misclassified_as_one_frame_spike(self):
        angles = np.radians([0.0, 45.0, 90.0, 135.0, 180.0])
        vectors = np.array([[[math.cos(a), math.sin(a)]] for a in angles])
        _, flags = repair_isolated_reversals(vectors)
        self.assertEqual(int(flags.sum()), 0)

    def test_relative_angles_unwrap_across_pi_boundary(self):
        angles = np.radians([170.0, 179.0, -179.0, -170.0])
        vectors = np.array([[[math.cos(a), math.sin(a)]] for a in angles])
        result = relative_angles(vectors[0], vectors)
        np.testing.assert_allclose(np.degrees(result[:, 0]), [0.0, 9.0, 11.0, 20.0], atol=1e-8)

    def test_rotation_preserves_bone_length(self):
        vector = np.array([12.0, -7.0])
        moved = rotate(vector, math.radians(37.0))
        self.assertAlmostEqual(float(np.linalg.norm(moved)), float(np.linalg.norm(vector)), places=12)

    def test_annotation_handedness_abbreviations_are_normalized(self):
        self.assertEqual(normalize_handedness("RH"), "right")
        self.assertEqual(normalize_handedness("LH"), "left")
        self.assertEqual(normalize_handedness("both"), "both")
        self.assertIsNone(normalize_handedness("unknown"))


if __name__ == "__main__":
    unittest.main()
