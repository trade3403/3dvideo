import unittest

import numpy as np

from hand_qa_bvh import (
    FINGER_NAMES,
    bvh_document,
    frame_pose,
    inspect_sequence,
    rotation_zxy_euler,
)


class HandQABvhTests(unittest.TestCase):
    def test_finger_flexion_and_palm_spread_are_measured(self):
        for side in ("left", "right"):
            rows, metrics = inspect_sequence(side)
            self.assertEqual(len(rows), 91)
            self.assertTrue(metrics["finger_flexion_motion_detected"])
            self.assertGreater(metrics["finger_flexion_max_deg"], 10.0)
            self.assertTrue(metrics["palm_spread_in_range"])
            self.assertLess(metrics["palm_spread_max_deg"], 60.0)
            self.assertTrue(metrics["wrist_orientation_is_orthonormal"])
            self.assertTrue(np.isfinite([
                metrics["finger_flexion_min_deg"],
                metrics["finger_flexion_max_deg"],
                metrics["palm_spread_min_deg"],
                metrics["palm_spread_max_deg"],
            ]).all())
            self.assertEqual(set(rows[0]["finger_flexion_deg"]), set(FINGER_NAMES))

    def test_left_right_hand_landmarks_are_anatomically_mirrored(self):
        left_points, _, left_hand = frame_pose(.5, "left")
        right_points, _, right_hand = frame_pose(.5, "right")
        np.testing.assert_allclose(
            left_points["Shoulder"], right_points["Shoulder"] * np.array([-1., 1., 1.]),
            atol=1e-10,
        )
        np.testing.assert_allclose(
            left_hand, right_hand * np.array([-1., 1., 1.]),
            atol=1e-9,
        )

    def test_bvh_has_complete_hierarchy_and_72_channels(self):
        for side in ("left", "right"):
            text = bvh_document(side)
            lines = text.splitlines()
            self.assertIn("HIERARCHY", lines[0])
            self.assertIn("MOTION", lines)
            self.assertIn("Frames: 91", lines)
            self.assertIn("Frame Time: 0.033333333", lines)
            channel_count = sum(
                int(line.split()[1]) for line in lines if line.strip().startswith("CHANNELS ")
            )
            self.assertEqual(channel_count, 72)
            motion_index = lines.index("MOTION")
            data_start = motion_index + 3
            data = lines[data_start:]
            self.assertEqual(len(data), 91)
            self.assertTrue(all(len(row.split()) == 72 for row in data))
            numeric = np.asarray([[float(x) for x in row.split()] for row in data])
            self.assertTrue(np.isfinite(numeric).all())
            # The first BVH sample is the bind pose: only root translation is nonzero.
            np.testing.assert_allclose(numeric[0, 3:], 0.0, atol=1e-7)

    def test_bvh_euler_conversion_is_finite_for_proper_rotations(self):
        angle = np.deg2rad([15., -20., 35.])
        rz = np.array([[np.cos(angle[0]), -np.sin(angle[0]), 0.],
                       [np.sin(angle[0]), np.cos(angle[0]), 0.],
                       [0., 0., 1.]])
        rx = np.array([[1., 0., 0.],
                       [0., np.cos(angle[1]), -np.sin(angle[1])],
                       [0., np.sin(angle[1]), np.cos(angle[1])]])
        ry = np.array([[np.cos(angle[2]), 0., np.sin(angle[2])],
                       [0., 1., 0.],
                       [-np.sin(angle[2]), 0., np.cos(angle[2])]])
        euler = rotation_zxy_euler(rz @ rx @ ry)
        self.assertTrue(np.isfinite(euler).all())
        np.testing.assert_allclose(euler, [15., -20., 35.], atol=1e-8)


if __name__ == "__main__":
    unittest.main()
