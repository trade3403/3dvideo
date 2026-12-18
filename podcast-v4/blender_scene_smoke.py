"""Headless Blender import, vertex-group binding and animated deformation smoke test.

CI stage V4.2.6-D: validates the actual Blender dependency graph, not just file syntax.
"""
import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def args_after_separator():
    values = sys.argv
    if "--" not in values:
        raise SystemExit("Expected -- followed by --mesh, --weights, --bvh, --out")
    p = argparse.ArgumentParser()
    p.add_argument("--mesh", type=Path, required=True)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--bvh", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    return p.parse_args(values[values.index("--") + 1:])


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.actions:
        if block.users == 0:
            bpy.data.actions.remove(block)


def import_bvh(path):
    before = set(bpy.data.objects)
    bpy.ops.import_anim.bvh(
        filepath=str(path),
        axis_forward="-Z",
        axis_up="Y",
        global_scale=1.0,
        frame_start=1,
        use_fps_scale=False,
        update_scene_fps=True,
        update_scene_duration=True,
        use_cyclic=False,
        rotate_mode="XYZ",
    )
    added = [obj for obj in bpy.data.objects if obj not in before]
    armatures = [obj for obj in added if obj.type == "ARMATURE"]
    if len(armatures) != 1:
        raise RuntimeError(f"Expected one imported armature, got {len(armatures)}")
    return armatures[0]


def import_obj(path):
    before = set(bpy.data.objects)
    if hasattr(bpy.ops.wm, "obj_import"):
        bpy.ops.wm.obj_import(filepath=str(path), forward_axis="NEGATIVE_Z", up_axis="Y")
    else:
        bpy.ops.import_scene.obj(filepath=str(path), axis_forward="-Z", axis_up="Y")
    added = [obj for obj in bpy.data.objects if obj not in before]
    meshes = [obj for obj in added if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one imported mesh, got {len(meshes)}")
    return meshes[0]


def world_vertices(obj, depsgraph=None):
    if depsgraph is None:
        return [obj.matrix_world @ v.co for v in obj.data.vertices]
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        return [evaluated.matrix_world @ v.co for v in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()


def main():
    a = args_after_separator()
    reset_scene()
    armature = import_bvh(a.bvh)
    mesh = import_obj(a.mesh)
    weight_data = json.loads(a.weights.read_text())
    if len(mesh.data.vertices) != weight_data["vertex_count"]:
        raise RuntimeError("OBJ vertex count does not match the exported skin weights")
    bone_names = set(armature.data.bones.keys())
    group_names = set()
    for record in weight_data["joint_influences"]:
        group_names.update(record["joints"])
    missing = sorted(group_names - bone_names)
    if missing:
        raise RuntimeError(f"BVH armature is missing weighted joints: {missing}")
    groups = {name: mesh.vertex_groups.new(name=name) for name in sorted(group_names)}
    for index, record in enumerate(weight_data["joint_influences"]):
        for name, weight in zip(record["joints"], record["weights"]):
            if weight > 0:
                groups[name].add([index], float(weight), "REPLACE")
    modifier = mesh.modifiers.new(name="SyntheticArmatureSkin", type="ARMATURE")
    modifier.object = armature
    # Keep mesh and armature as independent world-space objects; the armature
    # modifier handles the object-space conversion and avoids a double parent transform.

    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 91
    # Compare bind geometry in the armature's actual rest pose, then enable BVH animation.
    armature.data.pose_position = "REST"
    scene.frame_set(1)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    rest_a = world_vertices(mesh)
    rest_b = world_vertices(mesh, depsgraph)
    rest_error = max((a - b).length for a, b in zip(rest_a, rest_b))
    armature.data.pose_position = "POSE"
    scene.frame_set(46)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mid = world_vertices(mesh, depsgraph)
    movement = max((a - b).length for a, b in zip(rest_a, mid))
    if rest_error > 1e-3:
        print("BLENDER_BIND_DEBUG", json.dumps({
            "mesh_matrix_world": [list(row) for row in mesh.matrix_world],
            "armature_matrix_world": [list(row) for row in armature.matrix_world],
            "mesh_vertex0_local": list(mesh.data.vertices[0].co),
            "mesh_vertex0_world": list(rest_a[0]),
            "evaluated_vertex0_world": list(rest_b[0]),
            "armature_root_head_local": list(armature.data.bones["Shoulder"].head_local),
            "armature_root_tail_local": list(armature.data.bones["Shoulder"].tail_local),
            "pose_root_head": list(armature.pose.bones["Shoulder"].head),
            "pose_root_tail": list(armature.pose.bones["Shoulder"].tail),
            "armature_bones": len(armature.data.bones),
        }), flush=True)
        raise RuntimeError(f"Bind-pose mismatch after Blender import: {rest_error}")
    if movement < 1e-3:
        raise RuntimeError(f"Imported animation did not deform mesh: {movement}")
    if len(armature.data.bones) < 23:
        raise RuntimeError(f"Unexpectedly small skeleton: {len(armature.data.bones)} bones")
    if armature.animation_data is None or armature.animation_data.action is None:
        raise RuntimeError("BVH import did not create an animation action")

    a.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out))
    result = {
        "blender_version": bpy.app.version_string,
        "side": a.mesh.stem.replace("synthetic-", "").replace("-rest", ""),
        "armature_bone_count": len(armature.data.bones),
        "mesh_vertex_count": len(mesh.data.vertices),
        "mesh_polygon_count": len(mesh.data.polygons),
        "weighted_joint_count": len(group_names),
        "animation_action": armature.animation_data.action.name,
        "frame_start": scene.frame_start,
        "frame_end": scene.frame_end,
        "bind_pose_max_world_error": rest_error,
        "mid_pose_max_world_displacement": movement,
        "blender_import_pass": True,
        "visual_acceptance": False,
        "production_asset_approved": False,
        "blend_file": str(a.out),
    }
    print("V4_2_6_D_BLENDER_IMPORT", json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
