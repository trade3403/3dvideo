import unittest

import numpy as np

from synthetic_rig import (
    ARM_LENGTHS,
    FRAME_COUNT,
    HAND_LENGTHS,
    PARENTS,
    build_frame,
    validate_sequence,
)


class SyntheticRigTests(unittest.TestCase):
    def test_both_sides_preserve_fixed_arm_and_finger_lengths(self):
        for side in ("left", "right"):
            frames, metrics = validate_sequence(side)
            self.assertEqual(len(frames), FRAME_COUNT)
            self.assertTrue(metrics["fixed_arm_lengths_pass"])
            self.assertTrue(metrics["fixed_hand_lengths_pass"])
            self.assertLessEqual(metrics["max_arm_bone_length_error_m"], 1e-10)
            self.assertLessEqual(metrics["max_hand_bone_length_error_m"], 1e-10)

    def test_hand_has_21_points_and_twenty_parent_bones(self):
        _, hand, _ = build_frame(.5, "right")
        self.assertEqual(hand.shape, (21, 3))
        self.assertEqual(len(PARENTS), 21)
        self.assertEqual(len(HAND_LENGTHS), 20)

    def test_motion_is_smooth_and_returns_to_rest(self):
        for side in ("left", "right"):
            _, metrics = validate_sequence(side)
            self.assertTrue(metrics["rest_to_rest_pass"])
            self.assertTrue(metrics["continuity_finite_difference_pass"])
            self.assertLess(metrics["max_frame_to_frame_hand_joint_step_m"], .05)

    def test_left_right_are_mirrored_without_changing_bone_lengths(self):
        left, left_hand, _ = build_frame(.5, "left")
        right, right_hand, _ = build_frame(.5, "right")
        np.testing.assert_allclose(left["shoulder"][0], -right["shoulder"][0], atol=1e-12)
        self.assertAlmostEqual(
            np.linalg.norm(left["wrist"] - left["elbow"]),
            np.linalg.norm(right["wrist"] - right["elbow"]),
            places=12,
        )
        self.assertAlmostEqual(
            np.linalg.norm(left_hand[8] - left_hand[5]),
            np.linalg.norm(right_hand[8] - right_hand[5]),
            places=12,
        )

    def test_no_human_asset_is_auto_approved(self):
        _, metrics = validate_sequence("right")
        self.assertFalse(metrics["visual_acceptance"])
        self.assertFalse(metrics["human_mesh_attached"])
        self.assertFalse(metrics["production_asset_approved"])


if __name__ == "__main__":
    unittest.main()
