"""V4.2.6-C synthetic tube mesh and two-joint linear blend skinning.

No human geometry or production character assets. OBJ files are synthetic previews.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from hand_qa_bvh import JOINT_NAMES, node_children, frame_pose
from synthetic_rig import FRAME_COUNT, FPS, PARENTS

RINGS = 5
SIDES = 8
BONES = [
    ("Shoulder", "Elbow"),
    ("Elbow", "Wrist"),
] + [
    ("Wrist" if PARENTS[i] == 0 else JOINT_NAMES[PARENTS[i]], JOINT_NAMES[i])
    for i in range(1, 21)
]


def radius_for_bone(start, end):
    if (start, end) == ("Shoulder", "Elbow"):
        return 0.034, 0.030
    if (start, end) == ("Elbow", "Wrist"):
        return 0.028, 0.020
    if end.endswith("MCP") or end == "ThumbCMC":
        return 0.014, 0.010
    return 0.009, 0.006


def build_mesh(side):
    points, orientations, _ = frame_pose(0.0, side)
    vertices, weights, influences, faces = [], [], [], []
    bone_ranges = []
    for start, end in BONES:
        p0, p1 = points[start], points[end]
        delta = p1 - p0
        length = float(np.linalg.norm(delta))
        if length < 1e-6:
            raise ValueError(f"Degenerate mesh bone: {start}->{end}")
        basis = orientations[start]
        r0, r1 = radius_for_bone(start, end)
        first = len(vertices)
        for ring, t in enumerate(np.linspace(0.0, 1.0, RINGS)):
            center = p0 + delta * t
            radius = r0 * (1.0 - t) + r1 * t
            for k in range(SIDES):
                theta = 2.0 * math.pi * k / SIDES
                radial = math.cos(theta) * basis[:, 0] + math.sin(theta) * basis[:, 2]
                vertices.append((center + radius * radial).tolist())
                weights.append([1.0 - float(t), float(t)])
                influences.append([start, end])
        for ring in range(RINGS - 1):
            for k in range(SIDES):
                a = first + ring * SIDES + k
                b = first + ring * SIDES + (k + 1) % SIDES
                c = first + (ring + 1) * SIDES + (k + 1) % SIDES
                d = first + (ring + 1) * SIDES + k
                faces.append([a, b, c, d])
        bone_ranges.append({"start": start, "end": end, "first_vertex": first,
                            "vertex_count": RINGS * SIDES, "length_m": length})
    # Mesh coordinates are armature-root local, not absolute world coordinates.
    # BVH root translation supplies the shoulder's world-space placement.
    vertices = np.asarray(vertices, dtype=np.float64) - points["Shoulder"]
    return (vertices,
            np.asarray(weights, dtype=np.float64),
            influences, faces, bone_ranges)


def skin_mesh(rest_vertices, weights, influences, t, side):
    current_points, current_orientations, _ = frame_pose(t, side)
    bind_points, bind_orientations, _ = frame_pose(0.0, side)
    root_origin = bind_points["Shoulder"].copy()
    current_points = {name: value - root_origin for name, value in current_points.items()}
    bind_points = {name: value - root_origin for name, value in bind_points.items()}
    cache = {}
    for name in set(x for pair in influences for x in pair):
        rb = bind_orientations[name]
        rc = current_orientations[name]
        pb = bind_points[name]
        pc = current_points[name]
        cache[name] = (rc @ rb.T, pc - (rc @ rb.T) @ pb)
    out = np.zeros_like(rest_vertices)
    for i, (a, b) in enumerate(influences):
        wa, wb = weights[i]
        ma, ta = cache[a]
        mb, tb = cache[b]
        va = ma @ rest_vertices[i] + ta
        vb = mb @ rest_vertices[i] + tb
        out[i] = wa * va + wb * vb
    return out


def triangle_area(a, b, c):
    return 0.5 * float(np.linalg.norm(np.cross(b - a, c - a)))


def mesh_metrics(vertices, faces):
    areas = []
    for face in faces:
        a, b, c, d = [vertices[i] for i in face]
        areas.extend([triangle_area(a, b, c), triangle_area(a, c, d)])
    return {
        "vertex_count": int(len(vertices)),
        "quad_face_count": int(len(faces)),
        "triangle_count": int(len(areas)),
        "minimum_triangle_area_m2": float(min(areas)),
        "finite_vertices": bool(np.isfinite(vertices).all()),
        "no_degenerate_triangles": bool(min(areas) > 1e-10),
    }


def write_obj(path, vertices, faces):
    with path.open("w") as f:
        f.write("# Synthetic V4.2.6-C skinned tube preview; metres; Y-up\n")
        for x, y, z in vertices:
            f.write(f"v {x:.9f} {y:.9f} {z:.9f}\n")
        for face in faces:
            f.write("f " + " ".join(str(i + 1) for i in face) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_side(out, side):
    vertices, weights, influences, faces, bone_ranges = build_mesh(side)
    rest = skin_mesh(vertices, weights, influences, 0.0, side)
    middle = skin_mesh(vertices, weights, influences, 0.5, side)
    end = skin_mesh(vertices, weights, influences, 1.0, side)
    rest_error = float(np.max(np.abs(rest - vertices)))
    movement = float(np.max(np.linalg.norm(middle - vertices, axis=1)))
    metrics = mesh_metrics(vertices, faces)
    metrics.update({
        "side": side,
        "bones": len(BONES),
        "rings_per_bone": RINGS,
        "radial_segments": SIDES,
        "influence_count_per_vertex": 2,
        "weight_sum_max_error": float(np.max(np.abs(weights.sum(axis=1) - 1.0))),
        "minimum_weight": float(np.min(weights)),
        "maximum_weight": float(np.max(weights)),
        "rest_pose_skinning_max_error_m": rest_error,
        "mid_pose_max_vertex_displacement_m": movement,
        "end_pose_rest_max_error_m": float(np.max(np.abs(end - vertices))),
        "rest_skinning_pass": rest_error < 1e-10,
        "weights_normalized_pass": bool(np.all(weights >= 0) and np.allclose(weights.sum(axis=1), 1.0)),
        "mid_pose_deforms_mesh": movement > 0.001,
        "mesh_attached_to_human": False,
        "cloth_simulation": False,
        "visual_acceptance": False,
    })
    base = out / f"synthetic-{side}"
    write_obj(Path(str(base) + "-rest.obj"), vertices, faces)
    write_obj(Path(str(base) + "-mid.obj"), middle, faces)
    write_obj(Path(str(base) + "-end.obj"), end, faces)
    weight_path = Path(str(base) + "-weights.json")
    weight_path.write_text(json.dumps({
        "coordinate_system": "right-handed metres; Y-up; Z-forward",
        "vertex_count": len(vertices),
        "joint_influences": [
            {"joints": pair, "weights": pair_weights.tolist()}
            for pair, pair_weights in zip(influences, weights)
        ],
        "bone_ranges": bone_ranges,
    }, indent=2))
    metrics["rest_obj_sha256"] = sha(Path(str(base) + "-rest.obj"))
    metrics["mid_obj_sha256"] = sha(Path(str(base) + "-mid.obj"))
    metrics["weights_sha256"] = sha(weight_path)
    return metrics


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    reports = [build_side(a.out, side) for side in ("left", "right")]
    report = {
        "stage": "V4.2.6-C-procedural-mesh-skinning",
        "scope": "synthetic tube mesh with two-joint linear blend skinning",
        "fps": FPS,
        "frames_in_source_motion": FRAME_COUNT,
        "reports": reports,
        "approved_assets": 0,
        "human_video_rendered": False,
        "musetalk_changed": False,
        "production_files_changed": False,
        "visual_acceptance": False,
    }
    (a.out / "report.json").write_text(json.dumps(report, indent=2))
    print("V4_2_6_C_SKINNING", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
