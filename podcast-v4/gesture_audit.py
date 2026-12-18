#!/usr/bin/env python3
"""V4.2.5 full-frame gesture continuity audit.

This is a diagnostic only. It never downloads source video, uploads raw landmarks,
renders a human clip, approves an asset, or changes the production pipeline.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import re
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import numpy as np

OSF_HOSTS = {"api.osf.io", "osf.io", "files.osf.io", "waterbutler.osf.io"}
KEY_FIELDS = ("video_index", "annotation_number", "frame_index")
PARENTS = [-1, 0, 1, 2, 3, 0, 5, 6, 7, 0, 9, 10, 11, 0, 13, 14, 15, 0, 17, 18, 19]
BONE_NAMES = [
    "wrist-thumb_cmc", "thumb_cmc-thumb_mcp", "thumb_mcp-thumb_ip", "thumb_ip-thumb_tip",
    "wrist-index_mcp", "index_mcp-index_pip", "index_pip-index_dip", "index_dip-index_tip",
    "wrist-middle_mcp", "middle_mcp-middle_pip", "middle_pip-middle_dip", "middle_dip-middle_tip",
    "wrist-ring_mcp", "ring_mcp-ring_pip", "ring_pip-ring_dip", "ring_dip-ring_tip",
    "wrist-pinky_mcp", "pinky_mcp-pinky_pip", "pinky_pip-pinky_dip", "pinky_dip-pinky_tip",
]
ASPECT_ASSUMPTIONS = (1.0, 4.0 / 3.0, 16.0 / 9.0)
LICENSED_VIDEO_IDS = {
    "1Politician_id1_AOC_vid1_speechCongress2019": "public_domain",
    "1Politician_id3_Boebert_vid1": "licensed_noncommercial_academic_research",
    "2Clinician_id1_vid1": "permission_recorded_for_dataset",
    "3Educator_id1_Psych_vid1": "CC_BY_NC_SA_4.0",
    "3Educator_id1_law": "licensed_noncommercial",
    "3Educator_id1_Politics_vid1": "licensed_noncommercial",
}
UNLICENSED_VIDEO_IDS = {
    "1Politician_id2_Obama_vid1_2004DNC",
    "1Politician_id2_Obama_vid2_2020DNC",
    "1Politician_id1_AOC_vid2_SXSW",
    "1Politician_id3_Boebert_vid2",
    "2Clinician_id2_vid1",
    "2Clinician_id3_vid1",
}
METADATA_FIELDS = (
    "id", "id_short", "unit_id", "handedness", "start_t", "end_t", "duration",
    "group", "type", "lexeme", "annotation_number",
)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def href(value):
    if isinstance(value, dict):
        return value.get("href")
    return value if isinstance(value, str) else None

def osf_get(url, limit, byte_range=None):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in OSF_HOSTS:
        raise ValueError("Unexpected OSF host or non-HTTPS URL")
    headers = {"User-Agent": "3dvideo-v4.2.5-gesture-audit/1.0", "Accept-Encoding": "identity"}
    if byte_range is not None:
        start, end = byte_range
        headers["Range"] = f"bytes={start}-{end}"
    with urlopen(Request(url, headers=headers), timeout=90) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("OSF response exceeds configured byte limit")
        return data, response.status, response.headers.get("Content-Range")

def pages(url, max_pages=20):
    for _ in range(max_pages):
        if not url:
            return
        payload, _, _ = osf_get(url, 2 * 1024 * 1024)
        obj = json.loads(payload)
        yield from obj["data"]
        url = href(obj.get("links", {}).get("next"))
    if url:
        raise RuntimeError("OSF pagination exceeded safety bound")

def integer_id(raw):
    from decimal import Decimal, InvalidOperation
    try:
        value = Decimal(str(raw).strip())
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Invalid numeric identifier") from exc
    if not value.is_finite() or value != value.to_integral_value() or not 0 <= value <= 10**12:
        raise ValueError("Nonintegral, nonfinite or out-of-range identifier")
    return int(value)

def row_key(row):
    return tuple(integer_id(row[name]) for name in KEY_FIELDS)

def xyz_points(row, count):
    values = np.array(
        [[float(row[f"point_{i}_{axis}"]) for axis in "xyz"] for i in range(count)],
        dtype=np.float64,
    )
    if values.shape != (count, 3) or not np.isfinite(values).all():
        raise ValueError("Invalid or nonfinite landmark coordinates")
    return values

def confidence_points(row):
    values = np.array(
        [[float(row[f"point_{i}_{name}"]) for name in ("visibility", "presence")] for i in range(33)],
        dtype=np.float64,
    )
    if values.shape != (33, 2) or not np.isfinite(values).all():
        raise ValueError("Invalid or nonfinite pose confidence")
    return values

def unit(vector):
    norm = float(np.linalg.norm(vector))
    if not math.isfinite(norm) or norm <= 1e-10:
        raise ValueError("Degenerate bone direction")
    return vector / norm

def signed_angle(a, b):
    a = unit(np.asarray(a, dtype=np.float64))
    b = unit(np.asarray(b, dtype=np.float64))
    cross = a[0] * b[1] - a[1] * b[0]
    dot = float(np.dot(a, b))
    return math.atan2(cross, dot)

def angle_deg(a, b):
    return abs(math.degrees(signed_angle(a, b)))

def rotate(vector, angle):
    c, s = math.cos(float(angle)), math.sin(float(angle))
    return np.array([c * vector[0] - s * vector[1], s * vector[0] + c * vector[1]])

def repair_isolated_reversals(vectors):
    """Repair only a one-frame reversal bracketed by mutually agreeing neighbours.

    The raw data is retained in the audit. This diagnostic repair changes direction
    only; downstream target bone lengths are reconstructed from fixed rest lengths.
    """
    raw = np.asarray(vectors, dtype=np.float64)
    repaired = raw.copy()
    flags = np.zeros(raw.shape[:2], dtype=bool)
    frames, bones, _ = raw.shape
    for bone in range(bones):
        for frame in range(1, frames - 1):
            before, current, after = raw[frame - 1, bone], raw[frame, bone], raw[frame + 1, bone]
            try:
                if (angle_deg(before, current) >= 90.0
                        and angle_deg(current, after) >= 90.0
                        and angle_deg(before, after) <= 30.0):
                    direction = unit(unit(before) + unit(after))
                    repaired[frame, bone] = direction * np.linalg.norm(current)
                    flags[frame, bone] = True
            except ValueError:
                continue
    return repaired, flags

def angle_steps(vectors):
    vectors = np.asarray(vectors, dtype=np.float64)
    result = np.zeros(vectors.shape[:2], dtype=np.float64)
    for frame in range(1, len(vectors)):
        for bone in range(vectors.shape[1]):
            result[frame, bone] = angle_deg(vectors[frame - 1, bone], vectors[frame, bone])
    return result

def relative_angles(reference_vectors, vectors):
    result = np.zeros(vectors.shape[:2], dtype=np.float64)
    for bone in range(vectors.shape[1]):
        values = np.array([signed_angle(reference_vectors[bone], vectors[f, bone]) for f in range(len(vectors))])
        result[:, bone] = np.unwrap(values)
    return result

def target_rest(control_dir, host):
    path = Path(control_dir) / f"{host}-face_only_negative_control-track.json"
    control = json.loads(path.read_text())
    if control.get("summary", {}).get("host") != host or control["summary"].get("driver_eligible") is not False:
        raise ValueError(f"Unexpected or driver-eligible control track for {host}")
    for frame in control["frames"]:
        pose = frame.get("pose_pixel_xy_visibility")
        if pose is None:
            continue
        pose = np.asarray(pose, dtype=np.float64)
        if pose.shape != (33, 3) or not np.isfinite(pose).all():
            continue
        if pose[[11, 12, 14, 16], 2].min() < 0.45:
            continue
        shoulder_span = float(np.linalg.norm(pose[11, :2] - pose[12, :2]))
        if shoulder_span < 60:
            continue
        hands = [np.asarray(item, dtype=np.float64) for item in frame.get("hands_pixel_xy", [])]
        hands = [item for item in hands if item.shape == (21, 2) and np.isfinite(item).all()]
        if not hands:
            continue
        hand = min(hands, key=lambda item: np.linalg.norm(item[0] - pose[16, :2]))
        wrist_right = float(np.linalg.norm(hand[0] - pose[16, :2]))
        wrist_left = float(np.linalg.norm(hand[0] - pose[15, :2]))
        if wrist_right > 0.35 * shoulder_span or wrist_right + 0.1 * shoulder_span >= wrist_left:
            continue
        arm = np.stack([pose[12, :2], pose[14, :2], hand[0]])
        if min(np.linalg.norm(np.diff(arm, axis=0), axis=1)) < 1.0:
            continue
        hand_vectors = np.stack([hand[j] - hand[PARENTS[j]] for j in range(1, 21)])
        if np.min(np.linalg.norm(hand_vectors, axis=1)) < 1.0:
            continue
        return {
            "arm_rest": arm,
            "hand_rest": hand,
            "shoulder_span": shoulder_span,
            "rest_frame": frame.get("frame"),
        }
    raise RuntimeError(f"No valid fixed right-arm rest geometry for {host}")

def notebook_evidence(root_items):
    result = {"status": "not_found", "files": [], "horizontal_flip_calls": [], "coordinate_excerpts": []}
    folder = next((x for x in root_items if x.get("attributes", {}).get("name", "").lower() == "05code"), None)
    if not folder:
        return result
    items = list(pages(href(folder["relationships"]["files"]["links"]["related"])))
    wanted = {"hand_detection_gestures.ipynb", "pose_detection_gestures.ipynb"}
    for item in items:
        name = item.get("attributes", {}).get("name", "")
        if name not in wanted:
            continue
        data, _, _ = osf_get(href(item["links"]["download"]), 12 * 1024 * 1024)
        notebook = json.loads(data)
        source = []
        for cell in notebook.get("cells", []):
            source.extend(cell.get("source", []))
        text = "".join(source)
        result["files"].append({"name": name, "sha256": sha256(data), "bytes": len(data)})
        for line in text.splitlines():
            if re.search(r"cv2\.flip|np\.fliplr|flipud|flip\(", line, re.I):
                result["horizontal_flip_calls"].append({"file": name, "line": line.strip()[:240]})
            if re.search(r"landmark\.(x|y|z)|point_\{?i\}?_(x|y|z)|CAP_PROP_(FPS|FRAME_WIDTH|FRAME_HEIGHT)", line, re.I):
                if len(result["coordinate_excerpts"]) < 40:
                    result["coordinate_excerpts"].append({"file": name, "line": line.strip()[:240]})
    result["status"] = "inspected" if result["files"] else "not_found"
    result["horizontal_flip_state"] = "flip_call_found" if result["horizontal_flip_calls"] else "no_flip_call_found_in_inspected_lines"
    return result

def normalize_handedness(value):
    side = re.sub(r"[^a-z]", "", str(value or "").strip().lower())
    if side in {"l", "lh", "left", "lefthand"}:
        return "left"
    if side in {"r", "rh", "right", "righthand"}:
        return "right"
    if side in {"both", "bothhands", "bilateral"}:
        return "both"
    return None

def metadata_for_candidate(rows_by_annotation, candidate):
    ann = int(candidate["annotation_number"])
    rows = rows_by_annotation.get(ann, [])
    if len(rows) > 1:
        exact = [row for row in rows if str(row.get("id", "")).strip() == str(candidate["video_index"])]
        if len(exact) == 1:
            rows = exact
    if len(rows) != 1:
        return {"match_count": len(rows), "fields": {}, "handedness_match": None,
                "handedness_status": "missing_or_ambiguous", "video_license_status": "unresolved"}
    row = rows[0]
    fields = {name: str(row.get(name, "")).strip() for name in METADATA_FIELDS if row.get(name) not in (None, "")}
    annotated_side = normalize_handedness(row.get("handedness"))
    candidate_side = candidate["side"]
    handedness_match = (annotated_side == candidate_side) if annotated_side in {"left", "right"} else None
    handedness_status = (
        "match" if handedness_match is True else
        "mismatch" if handedness_match is False else
        "both_ambiguous" if annotated_side == "both" else
        "missing_or_unrecognized"
    )
    values = " ".join(fields.values()).lower()
    video_license = "unresolved"
    for identifier, status in LICENSED_VIDEO_IDS.items():
        if identifier.lower() in values:
            video_license = status
            break
    if video_license == "unresolved":
        for identifier in UNLICENSED_VIDEO_IDS:
            if identifier.lower() in values:
                video_license = "not_licensed_for_redistribution"
                break
    return {
        "match_count": 1,
        "fields": fields,
        "annotated_handedness": annotated_side,
        "handedness_match": handedness_match,
        "handedness_status": handedness_status,
        "video_license_status": video_license,
    }

def project_candidate(candidate, hand_map, pose_map, host, rest, aspect, frame_rows, bone_rows):
    frames = list(range(int(candidate["first_frame"]), int(candidate["last_frame"]) + 1))
    keys = [(int(candidate["video_index"]), int(candidate["annotation_number"]), frame) for frame in frames]
    pose_indices = (11, 13) if candidate["side"] == "left" else (12, 14)
    mirror = -1.0 if candidate["side"] == "left" else 1.0
    scale = np.array([mirror * aspect, 1.0], dtype=np.float64)

    source_arm = []
    source_hand = []
    source_conf = []
    hand_depth = []
    for key in keys:
        pose, conf = pose_map[key]
        hand = hand_map[key]
        source_arm.append(np.stack([pose[pose_indices[0], :2], pose[pose_indices[1], :2], hand[0, :2]]) * scale)
        source_hand.append(hand[:, :2] * scale)
        source_conf.append(float(conf[list(pose_indices)].min()))
        hand_depth.append(float(hand[0, 2]))
    source_arm = np.asarray(source_arm)
    source_hand = np.asarray(source_hand)
    source_conf = np.asarray(source_conf)
    arm_vectors = np.diff(source_arm, axis=1)
    finger_vectors = np.stack(
        [source_hand[:, j] - source_hand[:, PARENTS[j]] for j in range(1, 21)], axis=1
    )
    raw_steps = angle_steps(finger_vectors)
    fixed_vectors, repair_flags = repair_isolated_reversals(finger_vectors)
    repaired_steps = angle_steps(fixed_vectors)
    arm_steps = angle_steps(arm_vectors)

    arm_angles = relative_angles(arm_vectors[0], arm_vectors)
    finger_angles = relative_angles(fixed_vectors[0], fixed_vectors)
    arm_rest_vectors = np.diff(rest["arm_rest"], axis=0)
    finger_rest_vectors = np.stack(
        [rest["hand_rest"][j] - rest["hand_rest"][PARENTS[j]] for j in range(1, 21)]
    )

    target_arm = np.zeros((len(keys), 3, 2), dtype=np.float64)
    target_arm[:, 0, :] = rest["arm_rest"][0]
    for bone in range(2):
        moved = np.stack([rotate(arm_rest_vectors[bone], angle) for angle in arm_angles[:, bone]])
        target_arm[:, bone + 1, :] = target_arm[:, bone, :] + moved

    target_hand = np.zeros((len(keys), 21, 2), dtype=np.float64)
    target_hand[:, 0, :] = target_arm[:, 2, :]
    moved_fingers = np.stack([
        np.stack([rotate(finger_rest_vectors[bone], angle) for angle in finger_angles[:, bone]])
        for bone in range(20)
    ], axis=1)
    for joint in range(1, 21):
        target_hand[:, joint, :] = target_hand[:, PARENTS[joint], :] + moved_fingers[:, joint - 1, :]

    target_arm_lengths = np.linalg.norm(np.diff(target_arm, axis=1), axis=2)
    expected_arm_lengths = np.linalg.norm(arm_rest_vectors, axis=1)
    target_hand_lengths = np.stack([
        np.linalg.norm(target_hand[:, j, :] - target_hand[:, PARENTS[j], :], axis=1)
        for j in range(1, 21)
    ], axis=1)
    expected_hand_lengths = np.linalg.norm(finger_rest_vectors, axis=1)
    arm_error = float(np.max(np.abs(target_arm_lengths - expected_arm_lengths[None, :])))
    hand_error = float(np.max(np.abs(target_hand_lengths - expected_hand_lengths[None, :])))
    if arm_error > 1e-6 or hand_error > 1e-6:
        raise AssertionError("Fixed target bone lengths drifted beyond tolerance")

    target_shoulder_span = float(rest["shoulder_span"])
    wrist_steps = np.zeros(len(keys))
    elbow_steps = np.zeros(len(keys))
    if len(keys) > 1:
        wrist_steps[1:] = np.linalg.norm(np.diff(target_arm[:, 2, :], axis=0), axis=1) / target_shoulder_span
        elbow_steps[1:] = np.linalg.norm(np.diff(target_arm[:, 1, :], axis=0), axis=1) / target_shoulder_span
    elbow_angle = []
    for frame in range(len(keys)):
        a = unit(target_arm[frame, 0] - target_arm[frame, 1])
        b = unit(target_arm[frame, 2] - target_arm[frame, 1])
        elbow_angle.append(math.degrees(math.acos(float(np.clip(np.dot(a, b), -1.0, 1.0)))))
    elbow_angle = np.asarray(elbow_angle)
    wrist_excursion = float(np.max(np.linalg.norm(target_arm[:, 2, :] - target_arm[0, 2, :], axis=1)) / target_shoulder_span)
    raw_max = float(np.max(raw_steps[1:])) if len(keys) > 1 else 0.0
    repaired_max = float(np.max(repaired_steps[1:])) if len(keys) > 1 else 0.0
    raw_where = np.unravel_index(int(np.argmax(raw_steps[1:])) , raw_steps[1:].shape) if len(keys) > 1 else (0, 0)
    repaired_where = np.unravel_index(int(np.argmax(repaired_steps[1:])), repaired_steps[1:].shape) if len(keys) > 1 else (0, 0)
    repair_count = int(repair_flags.sum())
    hand_bone_lengths = np.linalg.norm(finger_vectors, axis=2)
    hand_length_cv = np.std(hand_bone_lengths, axis=0) / np.maximum(np.mean(hand_bone_lengths, axis=0), 1e-9)
    max_hand_length_cv = float(np.max(hand_length_cv))
    max_wrist_step = float(np.max(wrist_steps))
    max_elbow_step = float(np.max(elbow_steps))

    for i, frame in enumerate(frames):
        step_idx = i
        step_max_bone = int(np.argmax(repaired_steps[i])) if i else 0
        repairs = [BONE_NAMES[j] for j in np.where(repair_flags[i])[0]]
        frame_rows.append({
            "video_index": candidate["video_index"],
            "annotation_number": candidate["annotation_number"],
            "source_side": candidate["side"],
            "host": host,
            "aspect_assumption": f"{aspect:.6f}",
            "frame_index": frame,
            "pose_confidence_min": f"{source_conf[i]:.6f}",
            "raw_wrist_depth_z": f"{hand_depth[i]:.8f}",
            "wrist_step_shoulder_units": f"{wrist_steps[i]:.8f}",
            "elbow_step_shoulder_units": f"{elbow_steps[i]:.8f}",
            "elbow_angle_deg": f"{elbow_angle[i]:.5f}",
            "max_finger_direction_step_deg": f"{repaired_steps[i, step_max_bone]:.5f}" if i else "0",
            "max_finger_bone": BONE_NAMES[step_max_bone] if i else "",
            "isolated_reversal_repairs": ";".join(repairs),
            "arm_bone_length_error_px": f"{arm_error:.12g}",
            "hand_bone_length_error_px": f"{hand_error:.12g}",
        })
        if i:
            for bone in range(20):
                bone_rows.append({
                    "video_index": candidate["video_index"],
                    "annotation_number": candidate["annotation_number"],
                    "source_side": candidate["side"],
                    "host": host,
                    "aspect_assumption": f"{aspect:.6f}",
                    "from_frame": frames[i - 1],
                    "to_frame": frame,
                    "bone": BONE_NAMES[bone],
                    "raw_direction_step_deg": f"{raw_steps[i, bone]:.6f}",
                    "repaired_direction_step_deg": f"{repaired_steps[i, bone]:.6f}",
                    "isolated_reversal_repaired": bool(repair_flags[i, bone]),
                })

    return {
        "host": host,
        "aspect_assumption": aspect,
        "max_raw_finger_direction_step_deg": raw_max,
        "max_raw_finger_bone": BONE_NAMES[int(raw_where[1])],
        "max_raw_finger_step_to_frame": frames[int(raw_where[0]) + 1] if len(keys) > 1 else frames[0],
        "max_repaired_finger_direction_step_deg": repaired_max,
        "max_repaired_finger_bone": BONE_NAMES[int(repaired_where[1])],
        "max_repaired_finger_step_to_frame": frames[int(repaired_where[0]) + 1] if len(keys) > 1 else frames[0],
        "isolated_reversal_repairs": repair_count,
        "max_wrist_step_shoulder_units": max_wrist_step,
        "max_wrist_step_frame": frames[int(np.argmax(wrist_steps))],
        "max_elbow_step_shoulder_units": max_elbow_step,
        "max_elbow_step_frame": frames[int(np.argmax(elbow_steps))],
        "max_wrist_excursion_shoulder_units": wrist_excursion,
        "max_hand_source_bone_length_cv": max_hand_length_cv,
        "max_arm_bone_length_error_px": arm_error,
        "max_hand_bone_length_error_px": hand_error,
        "fixed_target_lengths_pass": arm_error <= 1e-6 and hand_error <= 1e-6,
        "frame_count": len(frames),
    }

def write_csv(path, rows):
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--validated", type=Path, required=True)
    parser.add_argument("--controls", type=Path, required=True)
    parser.add_argument("--screened", type=Path, required=True)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)

    validation = json.loads(args.validated.read_text())
    screened = json.loads(args.screened.read_text())
    projection = json.loads(args.projection.read_text())
    if validation.get("stage") != "V4.2.2" or screened.get("stage") != "V4.2.3" or projection.get("stage") != "V4.2.4":
        raise ValueError("Unexpected source artifact stage")
    if projection.get("engineering_pass") is not True or projection.get("approved_assets") != 0:
        raise ValueError("V4.2.4 source report failed provenance gates or changed approval state")
    candidates = projection.get("continuous_candidates", [])
    if len(candidates) != 10 or candidates != screened.get("continuous_candidates"):
        raise ValueError("The ten screened candidates do not exactly match V4.2.4")
    if projection.get("real_video_downloaded") or projection.get("new_video_rendered") or projection.get("musetalk_changed"):
        raise ValueError("Unexpected source-video, render, or MuseTalk state")

    roots = list(pages("https://api.osf.io/v2/nodes/9zkfm/files/osfstorage/"))
    root_by_name = {x.get("attributes", {}).get("name"): x for x in roots}
    tracking_folder = root_by_name.get("04Tracking_data")
    if not tracking_folder:
        raise RuntimeError("GESRes tracking folder not found")
    tracking_items = {
        x.get("attributes", {}).get("name"): x
        for x in pages(href(tracking_folder["relationships"]["files"]["links"]["related"]))
    }

    exact_license_results = []
    expected_license = {x["name"]: x["sha256"] for x in projection["exact_case_license_documents"]}
    for name in ("license.txt", "LICENSE.txt"):
        item = root_by_name.get(name)
        if not item:
            raise RuntimeError(f"Missing exact-case license file: {name}")
        data, _, _ = osf_get(href(item["links"]["download"]), 40000)
        digest = sha256(data)
        if digest != expected_license.get(name):
            raise RuntimeError(f"License hash mismatch for {name}")
        exact_license_results.append({
            "name": name,
            "sha256": digest,
            "bytes": len(data),
            "interpretation": (
                "dataset-level CC BY-NC-SA 4.0; non-commercial and ShareAlike conditions apply"
                if name == "license.txt" else
                "Apache-2.0 code license; not a substitute for the dataset data license"
            ),
        })

    metadata_item = root_by_name.get("GESRes_dataset.csv")
    if not metadata_item:
        raise RuntimeError("GESRes_dataset.csv missing")
    metadata_bytes, _, _ = osf_get(href(metadata_item["links"]["download"]), 2 * 1024 * 1024)
    metadata_sha = sha256(metadata_bytes)
    if metadata_sha != projection["annotation_metadata"]["sha256"]:
        raise RuntimeError("Annotation metadata SHA256 mismatch")
    metadata_reader = csv.DictReader(io.StringIO(metadata_bytes.decode("utf-8-sig")))
    metadata_columns = metadata_reader.fieldnames or []
    wanted_annotations = {int(c["annotation_number"]) for c in candidates}
    metadata_rows = defaultdict(list)
    metadata_row_count = 0
    for row in metadata_reader:
        metadata_row_count += 1
        try:
            ann = integer_id(row.get("annotation_number"))
        except ValueError:
            continue
        if ann in wanted_annotations:
            metadata_rows[ann].append(row)

    hand_item = tracking_items.get("hand_detection_results.csv")
    pose_item = tracking_items.get("pose_detection_results_v2.csv")
    if not hand_item or not pose_item:
        raise RuntimeError("Pinned hand/pose tracking CSV missing")
    hand_bytes, _, _ = osf_get(href(hand_item["links"]["download"]), 20 * 1024 * 1024)
    hand_size = len(hand_bytes)
    expected_hand_sha = validation["hand_track"]["sha256"]
    if hand_size != 13443012 or sha256(hand_bytes) != expected_hand_sha:
        raise RuntimeError("Hand tracking CSV size or SHA256 mismatch")

    pose_size = 441542164
    if int(pose_item["attributes"]["size"]) != pose_size:
        raise RuntimeError("Pose CSV declared size changed")
    expected_pose_sha = projection["pose_transport"]["sha256"]
    pose_url = href(pose_item["links"]["download"])
    pose_file = tempfile.TemporaryFile(mode="w+b")
    digest = hashlib.sha256()
    chunk_size = 32 * 1024 * 1024
    chunk_count = 0
    for start in range(0, pose_size, chunk_size):
        end = min(pose_size, start + chunk_size) - 1
        expected_range = f"bytes {start}-{end}/{pose_size}"
        for attempt in range(3):
            try:
                chunk, status, content_range = osf_get(pose_url, end - start + 1, (start, end))
                if status != 206 or content_range != expected_range or len(chunk) != end - start + 1:
                    raise ValueError("Pose CSV byte-range response did not match requested range")
                break
            except (OSError, TimeoutError):
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        pose_file.write(chunk)
        digest.update(chunk)
        chunk_count += 1
        print(f"V4_2_5_POSE_RANGE {end + 1}/{pose_size}", flush=True)
    if pose_file.tell() != pose_size or digest.hexdigest() != expected_pose_sha:
        raise RuntimeError("Full pose CSV byte coverage or SHA256 verification failed")
    pose_file.seek(0)

    wanted_keys = set()
    candidate_keys = {}
    for candidate in candidates:
        frames = range(int(candidate["first_frame"]), int(candidate["last_frame"]) + 1)
        keys = [(int(candidate["video_index"]), int(candidate["annotation_number"]), frame) for frame in frames]
        candidate_keys[(int(candidate["video_index"]), int(candidate["annotation_number"]), int(candidate["first_frame"]))] = keys
        wanted_keys.update(keys)

    hand_map = {}
    hand_reader = csv.DictReader(io.StringIO(hand_bytes.decode("utf-8-sig")))
    for row in hand_reader:
        try:
            key = row_key(row)
        except (ValueError, KeyError):
            continue
        if key not in wanted_keys:
            continue
        if key in hand_map:
            raise RuntimeError(f"Duplicate hand row in selected candidate frame: {key}")
        hand_map[key] = xyz_points(row, 21)
    del hand_bytes

    pose_map = {}
    pose_rows = 0
    pose_invalid_keys = 0
    pose_duplicate_keys = 0
    pose_stream = io.TextIOWrapper(pose_file, encoding="utf-8-sig", newline="")
    pose_reader = csv.DictReader(pose_stream)
    if pose_reader.fieldnames != validation["pose_track_sample"]["headers"]:
        raise RuntimeError("Pose CSV header changed from validated source")
    for row in pose_reader:
        pose_rows += 1
        try:
            key = row_key(row)
        except (ValueError, KeyError):
            pose_invalid_keys += 1
            continue
        if key not in wanted_keys:
            continue
        if key in pose_map:
            pose_duplicate_keys += 1
            continue
        pose_map[key] = (xyz_points(row, 33), confidence_points(row))
    pose_stream.close()

    missing_hand = sorted(wanted_keys - set(hand_map))
    missing_pose = sorted(wanted_keys - set(pose_map))
    if missing_hand or missing_pose or pose_duplicate_keys:
        raise RuntimeError(
            f"Selected candidate frame coverage failed: missing_hand={len(missing_hand)}, "
            f"missing_pose={len(missing_pose)}, duplicate_pose={pose_duplicate_keys}"
        )

    code_evidence = notebook_evidence(roots)
    pdf_text = validation.get("licensing_documents", {}).get("Licensing_information.pdf", {}).get("text_excerpt", "")
    license_ids_found = [identifier for identifier in list(LICENSED_VIDEO_IDS) + sorted(UNLICENSED_VIDEO_IDS)
                         if identifier.lower() in pdf_text.lower()]

    frame_rows = []
    bone_rows = []
    candidate_summaries = []
    all_projection_results = []
    target_rests = {host: target_rest(args.controls, host) for host in ("Alex", "Emma")}
    metadata_fields_lower = {str(x).strip().lower() for x in metadata_columns}
    fps_columns = sorted(x for x in metadata_fields_lower if re.search(r"(fps|frame.?rate)", x))
    width_columns = sorted(x for x in metadata_fields_lower if re.search(r"(video|frame|source).*width|width.*(video|frame|source|px)", x))
    height_columns = sorted(x for x in metadata_fields_lower if re.search(r"(video|frame|source).*height|height.*(video|frame|source|px)", x))
    global_fps_verified = bool(fps_columns)
    global_aspect_verified = bool(width_columns and height_columns)

    for candidate in candidates:
        ann = int(candidate["annotation_number"])
        key = (int(candidate["video_index"]), ann, int(candidate["first_frame"]))
        keys = candidate_keys[key]
        if len(keys) != int(candidate["frames"]):
            raise AssertionError("Candidate frame count mismatch")
        meta = metadata_for_candidate(metadata_rows, candidate)
        per_candidate = []
        for host in ("Alex", "Emma"):
            for aspect in ASPECT_ASSUMPTIONS:
                result = project_candidate(
                    candidate, hand_map, pose_map, host, target_rests[host], aspect, frame_rows, bone_rows
                )
                per_candidate.append(result)
        all_projection_results.extend(per_candidate)
        max_raw = max(x["max_raw_finger_direction_step_deg"] for x in per_candidate)
        max_repaired = max(x["max_repaired_finger_direction_step_deg"] for x in per_candidate)
        max_wrist_step = max(x["max_wrist_step_shoulder_units"] for x in per_candidate)
        max_wrist_excursion = max(x["max_wrist_excursion_shoulder_units"] for x in per_candidate)
        max_elbow_step = max(x["max_elbow_step_shoulder_units"] for x in per_candidate)
        repair_count = max(x["isolated_reversal_repairs"] for x in per_candidate)
        max_arm_error = max(x["max_arm_bone_length_error_px"] for x in per_candidate)
        max_hand_error = max(x["max_hand_bone_length_error_px"] for x in per_candidate)
        quality_flags = []
        if max_raw >= 90.0:
            quality_flags.append("raw_finger_direction_reversal_ge_90deg")
        if max_repaired >= 90.0:
            quality_flags.append("unrepaired_finger_direction_step_ge_90deg")
        if max_wrist_step >= 0.5:
            quality_flags.append("wrist_step_ge_0.5_shoulder_width")
        if max_wrist_excursion >= 1.0:
            quality_flags.append("wrist_excursion_ge_1_shoulder_width")
        if repair_count:
            quality_flags.append("isolated_reversal_repair_applied_in_diagnostic_only")
        if meta.get("handedness_match") is False:
            quality_flags.append("source_handedness_mismatch")
        elif meta.get("handedness_match") is not True:
            quality_flags.append("source_handedness_not_confirmed")
        if not global_fps_verified:
            quality_flags.append("source_fps_unverified")
        if not global_aspect_verified:
            quality_flags.append("source_aspect_unverified")
        if meta.get("video_license_status") != "public_domain":
            quality_flags.append("source_video_rights_not_cleared_for_asset_use")
        worst_raw = max(per_candidate, key=lambda x: x["max_raw_finger_direction_step_deg"])
        worst_repaired = max(per_candidate, key=lambda x: x["max_repaired_finger_direction_step_deg"])
        worst_wrist = max(per_candidate, key=lambda x: x["max_wrist_step_shoulder_units"])
        candidate_summaries.append({
            "video_index": candidate["video_index"],
            "annotation_number": candidate["annotation_number"],
            "source_side_from_tracking": candidate["side"],
            "first_frame": candidate["first_frame"],
            "last_frame": candidate["last_frame"],
            "frames": candidate["frames"],
            "metadata_match_count": meta.get("match_count"),
            "metadata_fields": meta.get("fields", {}),
            "annotated_handedness": meta.get("annotated_handedness"),
            "handedness_match": meta.get("handedness_match"),
            "handedness_status": meta.get("handedness_status", "missing_or_ambiguous"),
            "source_video_license_status": meta.get("video_license_status", "unresolved"),
            "max_raw_finger_direction_step_deg": max_raw,
            "worst_raw_finger_bone": worst_raw["max_raw_finger_bone"],
            "worst_raw_finger_frame": worst_raw["max_raw_finger_step_to_frame"],
            "worst_raw_finger_aspect": worst_raw["aspect_assumption"],
            "max_repaired_finger_direction_step_deg": max_repaired,
            "worst_repaired_finger_bone": worst_repaired["max_repaired_finger_bone"],
            "worst_repaired_finger_frame": worst_repaired["max_repaired_finger_step_to_frame"],
            "max_wrist_step_shoulder_units": max_wrist_step,
            "max_wrist_step_frame": worst_wrist["max_wrist_step_frame"],
            "max_wrist_step_host": worst_wrist["host"],
            "max_wrist_step_aspect": worst_wrist["aspect_assumption"],
            "max_wrist_excursion_shoulder_units": max_wrist_excursion,
            "max_elbow_step_shoulder_units": max_elbow_step,
            "isolated_reversal_repairs_per_projection_max": repair_count,
            "max_arm_bone_length_error_px": max_arm_error,
            "max_hand_bone_length_error_px": max_hand_error,
            "fixed_target_bone_lengths_pass": max_arm_error <= 1e-6 and max_hand_error <= 1e-6,
            "quality_flags": quality_flags,
            "human_motion_approved": False,
            "render_eligible": False,
        })

    # Metadata can verify source fps/aspect only if the source row contains actual values.
    handedness_counts = Counter(x["handedness_status"] for x in candidate_summaries)
    coordinate_excerpts = code_evidence.get("coordinate_excerpts", [])
    normalized_landmark_detected = any("NormalizedLandmark" in x["line"] for x in coordinate_excerpts)
    fps_excerpts = [x for x in coordinate_excerpts if "fps" in x["line"].lower() or "cap_prop_fps" in x["line"].lower()]
    coordinate_evidence = {
        "source_notebooks": code_evidence,
        "tracking_coordinate_policy": projection.get("coordinate_policy"),
        "mediapipe_normalized_landmark_serialization_detected": normalized_landmark_detected,
        "x_y_are_normalized_image_coordinates": normalized_landmark_detected,
        "z_is_metric_depth": False,
        "z_reference_origin_verified": False,
        "fps_handling_code_excerpts": fps_excerpts,
        "source_fps_verified_from_metadata": global_fps_verified,
        "source_aspect_verified_from_metadata": global_aspect_verified,
        "left_right_mapping_verified": False,
        "left_right_mapping_status": "mismatch_detected" if handedness_counts.get("mismatch", 0) else "unverified",
        "handedness_crosscheck_counts": dict(handedness_counts),
        "note": "No source video was downloaded. The pose notebook contains an FPS fallback of 30 when capture FPS is unavailable; the hand notebook reads capture FPS. Neither actual per-source FPS nor source width/height is persisted in the metadata used here. No flip call was found in the inspected notebooks, but that alone does not prove anatomical left/right mapping.",
        "metadata_columns_with_dimensions_or_rate": sorted(set(fps_columns + width_columns + height_columns)),
        "generic_height_column_excluded": "height is a gesture annotation attribute, not verified source-video height",
    }
    annotation_license = {
        "files": exact_license_results,
        "dataset_license": "CC BY-NC-SA 4.0",
        "tracking_file_license_verified": False,
        "commercial_use_allowed": False,
        "source_video_rights_document": "Licensing_information.pdf",
        "source_video_license_ids_found_in_document": license_ids_found,
        "interpretation": (
            "The lowercase license.txt is the dataset-level CC BY-NC-SA 4.0 notice. "
            "The uppercase LICENSE.txt is Apache-2.0 and applies to code, not automatically to the tracking data. "
            "Video permissions are separately scoped; a dataset inclusion or non-commercial research permission "
            "does not grant commercial use or approval as a character-motion asset."
        ),
    }

    write_csv(args.out / "candidate_summary.csv", candidate_summaries)
    write_csv(args.out / "frame_audit.csv", frame_rows)
    write_csv(args.out / "bone_step_audit.csv", bone_rows)
    (args.out / "license_audit.json").write_text(json.dumps(annotation_license, indent=2, ensure_ascii=False))
    (args.out / "coordinate_audit.json").write_text(json.dumps(coordinate_evidence, indent=2, ensure_ascii=False))

    total_frames = sum(int(x["frames"]) for x in candidates)
    audit_complete = (
        len(candidate_summaries) == 10
        and len(hand_map) == len(wanted_keys)
        and len(pose_map) == len(wanted_keys)
        and len(frame_rows) == total_frames * 2 * len(ASPECT_ASSUMPTIONS)
    )
    fixed_lengths_pass = all(x["fixed_target_bone_lengths_pass"] for x in candidate_summaries)
    severe_raw = sum("raw_finger_direction_reversal_ge_90deg" in x["quality_flags"] for x in candidate_summaries)
    severe_unrepaired = sum("unrepaired_finger_direction_step_ge_90deg" in x["quality_flags"] for x in candidate_summaries)
    report = {
        "stage": "V4.2.5",
        "source_run": 50208100215,
        "source_artifact": 17187588965,
        "source_head": "18617f8478e352ddf9c0b42a5d1bf6ff39770783",
        "source_artifact_sha256": "4d52600ab3e49480d874f6e53ea42defd30a5b9507745520ae11c8af9304d702",
        "validation_run": 50068637522,
        "screening_run": 50205815213,
        "candidate_count": len(candidate_summaries),
        "candidate_frames_audited": total_frames,
        "per_frame_rows": len(frame_rows),
        "per_bone_step_rows": len(bone_rows),
        "hand_tracking": {
            "bytes": hand_size,
            "sha256": expected_hand_sha,
            "selected_candidate_frames": len(hand_map),
        },
        "pose_tracking": {
            "bytes": pose_size,
            "sha256": expected_pose_sha,
            "range_chunks": chunk_count,
            "complete_file_byte_coverage": True,
            "complete_csv_rows_scanned": pose_rows,
            "invalid_key_rows": pose_invalid_keys,
            "selected_candidate_frames": len(pose_map),
        },
        "metadata": {
            "sha256": metadata_sha,
            "rows": metadata_row_count,
            "columns": metadata_columns,
        },
        "annotation_license": annotation_license,
        "coordinate_audit": coordinate_evidence,
        "fixed_target_lengths_pass": fixed_lengths_pass,
        "raw_finger_candidates_with_ge_90deg_step": severe_raw,
        "candidates_with_unrepaired_ge_90deg_step": severe_unrepaired,
        "source_fps_verified": global_fps_verified,
        "source_aspect_verified": global_aspect_verified,
        "left_right_mapping_verified": False,
        "handedness_crosscheck": dict(handedness_counts),
        "tracking_file_license_verified": False,
        "metric_3d_reconstruction": False,
        "real_video_downloaded": False,
        "new_human_video_rendered": False,
        "skeleton_video_rendered": False,
        "lan_deployed": False,
        "musetalk_changed": False,
        "approved_recorded_drivers": 0,
        "approved_assets": 0,
        "audit_complete": audit_complete,
        "engineering_pass": audit_complete and fixed_lengths_pass,
        "motion_quality_pass": False,
        "visual_acceptance": False,
        "render_gate_pass": False,
        "raw_external_coordinates_uploaded": False,
        "production_modified": False,
        "next": (
            "Use the per-frame and per-bone audit to reject or isolate tracking discontinuities. "
            "Do not render a human candidate until source fps, aspect ratio, handedness and source-video rights "
            "are independently established and a rights-cleared full-upper-body Alex/Emma appearance source exists. "
            "Then evaluate a controllable pose-conditioned renderer; do not infer visual acceptance from fixed-bone geometry."
        ),
        "candidate_summaries": candidate_summaries,
    }
    (args.out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    (args.out / "README.txt").write_text(
        "V4.2.5 is a full-frame tracking diagnostic only. CSV files contain derived motion metrics, not raw landmarks. "
        "No source video was downloaded, no human video was rendered, no asset was approved, and no production or MuseTalk files were changed.\n"
    )
    print("V4_2_5_AUDIT", json.dumps({
        "audit_complete": audit_complete,
        "candidate_count": len(candidate_summaries),
        "candidate_frames_audited": total_frames,
        "frame_rows": len(frame_rows),
        "bone_rows": len(bone_rows),
        "fixed_target_lengths_pass": fixed_lengths_pass,
        "raw_finger_candidates_ge_90deg": severe_raw,
        "unrepaired_candidates_ge_90deg": severe_unrepaired,
        "fps_verified": global_fps_verified,
        "aspect_verified": global_aspect_verified,
        "left_right_verified": False,
        "approved_assets": 0,
        "new_human_video_rendered": False,
    }, ensure_ascii=False), flush=True)
    if not audit_complete or not fixed_lengths_pass:
        raise AssertionError("V4.2.5 audit execution or fixed target-length invariant failed")

if __name__ == "__main__":
    main()
