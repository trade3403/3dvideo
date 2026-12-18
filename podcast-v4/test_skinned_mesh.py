import unittest

import numpy as np

from skinned_mesh import (
    BONES,
    RINGS,
    SIDES,
    build_mesh,
    mesh_metrics,
    skin_mesh,
)


class SkinnedMeshTests(unittest.TestCase):
    def test_procedural_mesh_topology_and_skin_weights(self):
        for side in ("left", "right"):
            vertices, weights, influences, faces, bone_ranges = build_mesh(side)
            self.assertEqual(len(BONES), 22)
            self.assertEqual(len(vertices), len(BONES) * RINGS * SIDES)
            self.assertEqual(len(faces), len(BONES) * (RINGS - 1) * SIDES)
            self.assertEqual(weights.shape, (len(vertices), 2))
            self.assertEqual(len(influences), len(vertices))
            self.assertEqual(len(bone_ranges), len(BONES))
            self.assertTrue(np.all(weights >= 0.0))
            np.testing.assert_allclose(weights.sum(axis=1), 1.0, atol=1e-12)

    def test_linear_blend_skinning_preserves_bind_pose(self):
        vertices, weights, influences, faces, _ = build_mesh("right")
        result = skin_mesh(vertices, weights, influences, 0.0, "right")
        np.testing.assert_allclose(result, vertices, atol=1e-10)

    def test_motion_deforms_mesh_without_nonfinite_or_degenerate_faces(self):
        for side in ("left", "right"):
            vertices, weights, influences, faces, _ = build_mesh(side)
            middle = skin_mesh(vertices, weights, influences, .5, side)
            self.assertTrue(np.isfinite(middle).all())
            self.assertGreater(np.max(np.linalg.norm(middle - vertices, axis=1)), .001)
            metrics = mesh_metrics(middle, faces)
            self.assertTrue(metrics["no_degenerate_triangles"])
            self.assertTrue(metrics["finite_vertices"])

    def test_start_and_end_return_to_rest_geometry(self):
        for side in ("left", "right"):
            vertices, weights, influences, _, _ = build_mesh(side)
            end = skin_mesh(vertices, weights, influences, 1.0, side)
            np.testing.assert_allclose(end, vertices, atol=1e-10)


if __name__ == "__main__":
    unittest.main()
