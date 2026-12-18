"""V4.2.6-B mesh-independent hand QA and BVH skeletal interchange.

Synthetic-only. BVH uses metres, Y-up, and ZXY Euler channels.
No human scans, model weights, or production assets are involved.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from synthetic_rig import FRAME_COUNT, FPS, PARENTS, build_frame, validate_sequence

FINGER_ROOTS = (1, 5, 9, 13, 17)
FINGER_NAMES = ("Thumb", "Index", "Middle", "Ring", "Pinky")
JOINT_NAMES = {
    1: "ThumbCMC", 2: "ThumbMCP", 3: "ThumbIP", 4: "ThumbTip",
    5: "IndexMCP", 6: "IndexPIP", 7: "IndexDIP", 8: "IndexTip",
    9: "MiddleMCP", 10: "MiddlePIP", 11: "MiddleDIP", 12: "MiddleTip",
    13: "RingMCP", 14: "RingPIP", 15: "RingDIP", 16: "RingTip",
    17: "PinkyMCP", 18: "PinkyPIP", 19: "PinkyDIP", 20: "PinkyTip",
}


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(v))
    if not np.isfinite(n) or n < 1e-10:
        raise ValueError(f"Cannot normalize degenerate vector: {v.tolist()}")
    return v / n


def angle_deg(a, b):
    return math.degrees(math.acos(float(np.clip(np.dot(unit(a), unit(b)), -1.0, 1.0))))


def align_y(direction):
    """Right-handed world basis whose +Y axis follows direction."""
    y = unit(direction)
    ref = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(y, ref))) > 0.94:
        ref = np.array([1.0, 0.0, 0.0])
    x = unit(np.cross(ref, y))
    z = unit(np.cross(x, y))
    return np.column_stack((x, y, z))


def palm_basis(hand, forearm):
    y = unit(hand[9] - hand[0])
    across = hand[17] - hand[5]
    x = across - np.dot(across, y) * y
    x = unit(x)
    z = unit(np.cross(x, y))
    # Keep the palm normal consistently oriented relative to the forearm.
    if np.dot(z, forearm) < 0:
        x, z = -x, -z
    return np.column_stack((x, y, z))


def rotation_zxy_euler(matrix):
    """Return degrees for R = Rz(z) @ Rx(x) @ Ry(y), BVH Z-X-Y order."""
    r = np.asarray(matrix, dtype=np.float64)
    sx = float(np.clip(r[2, 1], -1.0, 1.0))
    x = math.asin(sx)
    cx = math.cos(x)
    if abs(cx) > 1e-8:
        z = math.atan2(-r[0, 1], r[1, 1])
        y = math.atan2(-r[2, 0], r[2, 2])
    else:
        z = math.atan2(r[1, 0], r[0, 0])
        y = 0.0
    return np.degrees([z, x, y])


def frame_pose(t, side):
    joints, hand, _ = build_frame(t, side)
    points = {
        "Shoulder": joints["shoulder"],
        "Elbow": joints["elbow"],
        "Wrist": joints["wrist"],
    }
    for idx in range(1, 21):
        points[JOINT_NAMES[idx]] = hand[idx]
    orientations = {
        "Shoulder": align_y(points["Elbow"] - points["Shoulder"]),
        "Elbow": align_y(points["Wrist"] - points["Elbow"]),
        "Wrist": palm_basis(hand, points["Wrist"] - points["Elbow"]),
    }
    for idx in range(1, 21):
        name = JOINT_NAMES[idx]
        children = [j for j in range(1, 21) if PARENTS[j] == idx]
        if children:
            child = children[0]
            orientations[name] = align_y(hand[child] - hand[idx])
        else:
            parent_name = "Wrist" if PARENTS[idx] == 0 else JOINT_NAMES[PARENTS[idx]]
            orientations[name] = orientations[parent_name].copy()
    return points, orientations, hand


def finger_flexion(hand):
    out = {}
    for name, root in zip(FINGER_NAMES, FINGER_ROOTS):
        chain = [root, root + 1, root + 2, root + 3]
        values = []
        for j in (1, 2):
            prev, cur, nxt = chain[j - 1], chain[j], chain[j + 1]
            internal = angle_deg(hand[prev] - hand[cur], hand[nxt] - hand[cur])
            values.append(180.0 - internal)
        out[name] = values
    return out


def inspect_sequence(side):
    rows = []
    max_flex_step = 0.0
    all_flex = []
    spreads = []
    wrist_quats = []
    previous = None
    for i in range(FRAME_COUNT):
        t = i / (FRAME_COUNT - 1)
        _, hand, _ = build_frame(t, side)
        flex = finger_flexion(hand)
        flat = np.asarray([v for finger in FINGER_NAMES for v in flex[finger]])
        if previous is not None:
            max_flex_step = max(max_flex_step, float(np.max(np.abs(flat - previous))))
        previous = flat
        all_flex.extend(flat.tolist())
        # The rays diverge almost 180 degrees across the palm; report the
        # complementary fan angle so a wider finger fan has a larger value.
        spread = 180.0 - angle_deg(hand[5] - hand[0], hand[17] - hand[0])
        spreads.append(spread)
        _, orientations, _ = frame_pose(t, side)
        q = orientations["Wrist"]
        # Quaternion-free orientation comparison is represented by the basis matrix.
        wrist_quats.append(q.tolist())
        rows.append({
            "frame": i,
            "finger_flexion_deg": flex,
            "index_to_pinky_palm_fan_deg": spread,
            "wrist_basis": q.tolist(),
        })
    rest, peak = rows[0], rows[FRAME_COUNT // 2]
    peak_flex = peak["finger_flexion_deg"]
    flexion_nonzero = any(
        max(abs(v) for v in peak_flex[name]) > 0.25 for name in FINGER_NAMES
    )
    matrices = np.asarray(wrist_quats)
    orth_error = max(float(np.max(np.abs(m.T @ m - np.eye(3)))) for m in matrices)
    det_error = max(abs(float(np.linalg.det(m)) - 1.0) for m in matrices)
    return rows, {
        "side": side,
        "frames": FRAME_COUNT,
        "finger_flexion_min_deg": float(np.min(all_flex)),
        "finger_flexion_max_deg": float(np.max(all_flex)),
        "max_frame_flexion_step_deg": max_flex_step,
        "palm_spread_min_deg": float(np.min(spreads)),
        "palm_spread_max_deg": float(np.max(spreads)),
        "wrist_basis_orthogonality_error": orth_error,
        "wrist_basis_determinant_error": det_error,
        "finger_flexion_motion_detected": flexion_nonzero,
        "palm_spread_in_range": 0.1 < min(spreads) and max(spreads) < 60.0,
        "wrist_orientation_is_orthonormal": orth_error < 1e-9 and det_error < 1e-9,
    }


def node_children():
    children = {"Shoulder": ["Elbow"], "Elbow": ["Wrist"], "Wrist": []}
    for idx in range(1, 21):
        parent = "Wrist" if PARENTS[idx] == 0 else JOINT_NAMES[PARENTS[idx]]
        children.setdefault(parent, []).append(JOINT_NAMES[idx])
        children.setdefault(JOINT_NAMES[idx], [])
    return children


def bvh_document(side):
    samples = [frame_pose(i / (FRAME_COUNT - 1), side) for i in range(FRAME_COUNT)]
    children = node_children()
    names = ["Shoulder", "Elbow", "Wrist"] + [JOINT_NAMES[i] for i in range(1, 21)]
    first_points, first_orients, _ = samples[0]
    offsets = {"Shoulder": np.zeros(3)}
    for name in names[1:]:
        parent = "Elbow" if name == "Wrist" else (
            "Shoulder" if name == "Elbow" else None
        )
        if parent is None:
            idx = next(k for k, v in JOINT_NAMES.items() if v == name)
            parent = "Wrist" if PARENTS[idx] == 0 else JOINT_NAMES[PARENTS[idx]]
        # BVH offsets are expressed in the parent's bind coordinate frame.
        # The bind-relative channel rotations below are identity at frame zero.
        delta = first_points[name] - first_points[parent]
        offsets[name] = delta

    lines = ["HIERARCHY"]

    def emit(name, depth):
        pad = "  " * depth
        kind = "ROOT" if name == "Shoulder" else "JOINT"
        lines.append(f"{pad}{kind} {name}")
        lines.append(f"{pad}{{")
        off = offsets[name]
        lines.append(f"{pad}  OFFSET {off[0]:.9f} {off[1]:.9f} {off[2]:.9f}")
        channels = "6 Xposition Yposition Zposition Zrotation Xrotation Yrotation" if name == "Shoulder" else "3 Zrotation Xrotation Yrotation"
        lines.append(f"{pad}  CHANNELS {channels}")
        for child in children[name]:
            emit(child, depth + 1)
        if not children[name]:
            lines.append(f"{pad}  End Site")
            lines.append(f"{pad}  {{")
            lines.append(f"{pad}    OFFSET 0.000000000 0.045000000 0.000000000")
            lines.append(f"{pad}  }}")
        lines.append(f"{pad}}}")

    emit("Shoulder", 0)
    lines.extend(["MOTION", f"Frames: {FRAME_COUNT}", f"Frame Time: {1.0 / FPS:.9f}"])
    bind_delta = {name: first_orients[name] @ first_orients[name].T for name in names}
    # Every joint's bind-relative global delta is identity at the first frame.
    for points, orientations, _ in samples:
        values = list(points["Shoulder"])
        current_delta = {
            name: orientations[name] @ first_orients[name].T for name in names
        }
        for name in names:
            if name == "Shoulder":
                local = current_delta[name]
            elif name == "Elbow":
                local = current_delta["Shoulder"].T @ current_delta[name]
            elif name == "Wrist":
                local = current_delta["Elbow"].T @ current_delta[name]
            else:
                idx = next(k for k, v in JOINT_NAMES.items() if v == name)
                parent = "Wrist" if PARENTS[idx] == 0 else JOINT_NAMES[PARENTS[idx]]
                local = current_delta[parent].T @ current_delta[name]
            values.extend(rotation_zxy_euler(local).tolist())
        if not np.isfinite(values).all():
            raise ValueError("Non-finite BVH channel value")
        lines.append(" ".join(f"{v:.8f}" for v in values))
    return "\n".join(lines) + "\n"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    reports = []
    for side in ("left", "right"):
        _, base = validate_sequence(side)
        rows, hand_metrics = inspect_sequence(side)
        bvh = bvh_document(side)
        bvh_path = a.out / f"synthetic-{side}-arm-hand.bvh"
        bvh_path.write_text(bvh)
        metrics = {**base, **hand_metrics}
        metrics.update({
            "bvh_sha256": sha(bvh_path),
            "bvh_bytes": bvh_path.stat().st_size,
            "bvh_frame_count": FRAME_COUNT,
            "bvh_frame_time_s": 1.0 / FPS,
            "bvh_channels_per_frame": 72,
            "mesh_attached": False,
            "cloth_simulation": False,
            "visual_acceptance": False,
            "production_asset_approved": False,
        })
        (a.out / f"synthetic-{side}-hand-qa.json").write_text(json.dumps(rows, indent=2))
        reports.append(metrics)
    report = {
        "stage": "V4.2.6-B-hand-qa-bvh",
        "scope": "mesh-independent synthetic hand QA and BVH export",
        "coordinate_system": "right-handed metres; Y-up; Z-forward",
        "reports": reports,
        "approved_assets": 0,
        "visual_acceptance": False,
        "human_video_rendered": False,
        "musetalk_changed": False,
        "production_files_changed": False,
    }
    (a.out / "report.json").write_text(json.dumps(report, indent=2))
    print("V4_2_6_B_HAND_QA_BVH", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
