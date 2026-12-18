"""V4.2.6 deterministic 3D upper-body kinematic rig feasibility.

Synthetic geometry only: no human scans, source video, trained model, or production assets.
Exports joint trajectories and constraint metrics; it is not a photorealistic render.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

FPS = 30
FRAME_COUNT = 91
DURATION_S = (FRAME_COUNT - 1) / FPS
PARENTS = [-1, 0, 1, 2, 3, 0, 5, 6, 7, 0, 9, 10, 11, 0, 13, 14, 15, 0, 17, 18, 19]
BONES = [
    "wrist-thumb_cmc", "thumb_cmc-thumb_mcp", "thumb_mcp-thumb_ip", "thumb_ip-thumb_tip",
    "wrist-index_mcp", "index_mcp-index_pip", "index_pip-index_dip", "index_dip-index_tip",
    "wrist-middle_mcp", "middle_mcp-middle_pip", "middle_pip-middle_dip", "middle_dip-middle_tip",
    "wrist-ring_mcp", "ring_mcp-ring_pip", "ring_pip-ring_dip", "ring_dip-ring_tip",
    "wrist-pinky_mcp", "pinky_mcp-pinky_pip", "pinky_pip-pinky_dip", "pinky_dip-pinky_tip",
]
HAND_LENGTHS = np.array([
    .045, .034, .026, .021, .055, .038, .024, .020, .060, .042,
    .027, .022, .055, .038, .025, .020, .047, .032, .021, .018
], dtype=np.float64)
ARM_LENGTHS = np.array([.31, .27], dtype=np.float64)


def smooth(t):
    t = float(np.clip(t, 0.0, 1.0))
    return 3.0 * t * t - 2.0 * t * t * t


def axis_angle(axis, angle):
    axis = np.asarray(axis, dtype=np.float64)
    norm = np.linalg.norm(axis)
    if not np.isfinite(norm) or norm < 1e-12:
        raise ValueError("Degenerate rotation axis")
    x, y, z = axis / norm
    c, s, q = math.cos(angle), math.sin(angle), 1.0 - math.cos(angle)
    return np.array([
        [c+x*x*q, x*y*q-z*s, x*z*q+y*s],
        [y*x*q+z*s, c+y*y*q, y*z*q-x*s],
        [z*x*q-y*s, z*y*q+x*s, c+z*z*q],
    ], dtype=np.float64)


def finger_local_positions(flex):
    """21 MediaPipe-indexed points; each segment has a fixed rest length."""
    pts = np.zeros((21, 3), dtype=np.float64)
    # Spread MCPs across the palm. The thumb branches from the wrist.
    bases = {
        1: np.array([-.052, -.018, .004]),
        5: np.array([-.040, .008, 0.]),
        9: np.array([-.010, .014, 0.]),
        13: np.array([.022, .010, 0.]),
        17: np.array([.050, -.002, 0.]),
    }
    for root, base in bases.items():
        pts[root] = base
    for finger, root in enumerate((1, 5, 9, 13, 17)):
        parent = PARENTS[root]
        start = pts[parent]
        direction = pts[root] - start
        length = HAND_LENGTHS[root - 1]
        pts[root] = start + direction / np.linalg.norm(direction) * length
        previous = root
        for joint in range(1, 4):
            idx = root + joint
            seg_length = HAND_LENGTHS[idx - 1]
            # Each successive phalanx curls smoothly around the palm's local X axis.
            base_angle = (-.12 + .06 * finger) if finger else -.22
            curl = float(flex[finger]) * (0.42 + 0.22 * joint)
            angle = base_angle - curl
            direction = axis_angle([1., 0., 0.], angle) @ np.array([0., .0, -1.])
            if finger == 0:  # Thumb abducts away from the palm.
                direction = axis_angle([0., 1., 0.], -.55 - .15 * flex[finger]) @ direction
            pts[idx] = pts[previous] + direction * seg_length
            previous = idx
    return pts


def build_frame(t, side):
    """Return a 3D upper-body skeleton and one articulated hand."""
    mirror = 1.0 if side == "right" else -1.0
    phase = math.sin(math.pi * float(t)) ** 2
    shoulder = np.array([mirror * .205, 1.42, 0.], dtype=np.float64)
    # Small shoulder lift and forward swing, then return exactly to rest.
    shoulder_rot = axis_angle([0., 0., 1.], mirror * math.radians(9.0) * phase)
    shoulder_rot = shoulder_rot @ axis_angle([1., 0., 0.], math.radians(8.0) * phase)
    upper_local = np.array([0., -.31, 0.])
    upper = shoulder_rot @ upper_local
    elbow = shoulder + upper

    elbow_flex = math.radians(18.0 + 42.0 * phase)
    elbow_rot_local = axis_angle([1., 0., 0.], elbow_flex)
    forearm_local = np.array([0., -.27, 0.])
    forearm = shoulder_rot @ elbow_rot_local @ forearm_local
    wrist = elbow + forearm

    wrist_rot_local = axis_angle([0., 0., 1.], mirror * math.radians(12.0) * phase)
    hand_rot = shoulder_rot @ elbow_rot_local @ wrist_rot_local
    finger_flex = np.array([.20, .28, .24, .30, .26]) * phase
    hand_local = finger_local_positions(finger_flex)
    # Anatomical left/right palms are mirrored in local hand space as well as world space.
    hand_local[:, 0] *= mirror
    hand_world = (hand_rot @ hand_local.T).T + wrist

    joints = {
        "shoulder": shoulder,
        "elbow": elbow,
        "wrist": wrist,
        "hand": hand_world,
        "torso_left_shoulder": np.array([-.205, 1.42, 0.]),
        "torso_right_shoulder": np.array([.205, 1.42, 0.]),
        "hip_center": np.array([0., .93, 0.]),
        "neck": np.array([0., 1.62, 0.]),
    }
    return joints, hand_world, finger_flex


def validate_sequence(side):
    frames = []
    max_arm_error = 0.0
    max_hand_error = 0.0
    max_joint_step = 0.0
    min_elbow_angle = 180.0
    max_elbow_angle = 0.0
    for i in range(FRAME_COUNT):
        t = i / (FRAME_COUNT - 1)
        joints, hand, flex = build_frame(t, side)
        arm_lengths = np.array([
            np.linalg.norm(joints["elbow"] - joints["shoulder"]),
            np.linalg.norm(joints["wrist"] - joints["elbow"]),
        ])
        max_arm_error = max(max_arm_error, float(np.max(np.abs(arm_lengths - ARM_LENGTHS))))
        hand_lengths = np.array([
            np.linalg.norm(hand[j] - hand[PARENTS[j]]) for j in range(1, 21)
        ])
        max_hand_error = max(max_hand_error, float(np.max(np.abs(hand_lengths - HAND_LENGTHS))))
        v1 = joints["shoulder"] - joints["elbow"]
        v2 = joints["wrist"] - joints["elbow"]
        angle = math.degrees(math.acos(float(np.clip(np.dot(v1, v2) / (np.linalg.norm(v1)*np.linalg.norm(v2)), -1, 1))))
        min_elbow_angle = min(min_elbow_angle, angle)
        max_elbow_angle = max(max_elbow_angle, angle)
        if frames:
            prev = np.asarray(frames[-1]["hand"])
            max_joint_step = max(max_joint_step, float(np.max(np.linalg.norm(hand - prev, axis=1))))
        frames.append({
            "frame": i,
            "time_s": i / FPS,
            "shoulder": joints["shoulder"].tolist(),
            "elbow": joints["elbow"].tolist(),
            "wrist": joints["wrist"].tolist(),
            "hand": hand.tolist(),
            "finger_flex_rad": flex.tolist(),
            "elbow_angle_deg": angle,
        })
    rest0, rest1 = frames[0], frames[-1]
    endpoint_error = max(
        float(np.max(np.abs(np.asarray(rest0[k]) - np.asarray(rest1[k]))))
        for k in ("shoulder", "elbow", "wrist", "hand")
    )
    metrics = {
        "side": side,
        "frames": FRAME_COUNT,
        "fps": FPS,
        "duration_s": DURATION_S,
        "max_arm_bone_length_error_m": max_arm_error,
        "max_hand_bone_length_error_m": max_hand_error,
        "max_frame_to_frame_hand_joint_step_m": max_joint_step,
        "max_start_end_pose_error_m": endpoint_error,
        "elbow_angle_range_deg": [min_elbow_angle, max_elbow_angle],
        "all_values_finite": bool(np.isfinite(np.asarray([f["hand"] for f in frames])).all()),
        "fixed_arm_lengths_pass": max_arm_error <= 1e-10,
        "fixed_hand_lengths_pass": max_hand_error <= 1e-10,
        "rest_to_rest_pass": endpoint_error <= 1e-10,
        "continuity_finite_difference_pass": max_joint_step < .05,
        "visual_acceptance": False,
        "human_mesh_attached": False,
        "cloth_simulation": False,
        "production_asset_approved": False,
    }
    return frames, metrics


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    reports = []
    for side in ("left", "right"):
        frames, metrics = validate_sequence(side)
        path = a.out / f"synthetic-{side}-arm-hand.json"
        path.write_text(json.dumps({"coordinate_system": "right-handed metres; Y-up; Z-forward",
                                    "frames": frames}, indent=2))
        metrics["trajectory_sha256"] = sha(path)
        metrics["trajectory_bytes"] = path.stat().st_size
        reports.append(metrics)
    report = {
        "stage": "V4.2.6-synthetic-kinematics",
        "scope": "deterministic synthetic 3D kinematic rig feasibility only",
        "reports": reports,
        "no_source_video_downloaded": True,
        "no_model_weights_downloaded": True,
        "no_human_video_rendered": True,
        "no_production_files_changed": True,
        "musetalk_changed": False,
        "approved_assets": 0,
        "visual_acceptance": False,
    }
    (a.out / "report.json").write_text(json.dumps(report, indent=2))
    print("V4_2_6_SYNTHETIC_RIG", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
