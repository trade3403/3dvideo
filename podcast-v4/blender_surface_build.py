"""V4.2.6-E continuous synthetic arm/hand surface and sleeve proxy.

Builds a watertight voxel-unioned surface from the imported BVH rest skeleton,
adds an upper-arm sleeve proxy, assigns two normalized bone influences, and
checks topology plus animated deformation inside Blender. Synthetic-only.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def parse_args():
    values = sys.argv
    if "--" not in values:
        raise SystemExit("Expected Blender -- separator")
    p = argparse.ArgumentParser()
    p.add_argument("--bvh", type=Path, required=True)
    p.add_argument("--side", choices=("left", "right"), required=True)
    p.add_argument("--out", type=Path, required=True)
    return p.parse_args(values[values.index("--") + 1:])


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def import_armature(path):
    bpy.ops.import_anim.bvh(
        filepath=str(path), axis_forward="-Z", axis_up="Y", global_scale=1.0,
        frame_start=1, use_fps_scale=False, update_scene_fps=True,
        update_scene_duration=True, use_cyclic=False, rotate_mode="XYZ",
    )
    found = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if len(found) != 1:
        raise RuntimeError(f"Expected one armature, got {len(found)}")
    return found[0]


def radius_for(name):
    if name == "Shoulder":
        return 0.034
    if name == "Elbow":
        return 0.029
    if name == "Wrist":
        return 0.019
    if name.endswith("MCP") or name == "ThumbCMC":
        return 0.010
    if name.endswith("PIP"):
        return 0.008
    return 0.006


def append_tube(vertices, faces, p0, p1, radius, segments=10, rings=4):
    p0, p1 = Vector(p0), Vector(p1)
    axis = p1 - p0
    if axis.length < 1e-7:
        raise RuntimeError("Degenerate tube segment")
    axis.normalize()
    ref = Vector((0, 0, 1))
    if abs(axis.dot(ref)) > 0.92:
        ref = Vector((1, 0, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    first = len(vertices)
    for r in range(rings):
        t = r / (rings - 1)
        center = p0.lerp(p1, t)
        rad = radius * (1.0 - 0.18 * t)
        for k in range(segments):
            angle = 2.0 * math.pi * k / segments
            point = center + rad * (math.cos(angle) * u + math.sin(angle) * v)
            vertices.append(tuple(point))
    for r in range(rings - 1):
        for k in range(segments):
            a = first + r * segments + k
            b = first + r * segments + (k + 1) % segments
            c = first + (r + 1) * segments + (k + 1) % segments
            d = first + (r + 1) * segments + k
            faces.append((a, b, c, d))
    faces.append(tuple(first + k for k in range(segments)))
    faces.append(tuple(first + (rings - 1) * segments + k for k in reversed(range(segments))))


def append_uv_sphere(vertices, faces, center, radius, segments=12, rings=8):
    center = Vector(center)
    first = len(vertices)
    for j in range(rings + 1):
        phi = math.pi * j / rings
        for k in range(segments):
            theta = 2.0 * math.pi * k / segments
            vertices.append((
                center.x + radius * math.sin(phi) * math.cos(theta),
                center.y + radius * math.sin(phi) * math.sin(theta),
                center.z + radius * math.cos(phi),
            ))
    for j in range(rings):
        for k in range(segments):
            a = first + j * segments + k
            b = first + j * segments + (k + 1) % segments
            c = first + (j + 1) * segments + (k + 1) % segments
            d = first + (j + 1) * segments + k
            faces.append((a, b, c, d))


def build_continuous_surface(armature):
    verts, faces = [], []
    bones = list(armature.data.bones)
    seen = set()
    for bone in bones:
        append_tube(verts, faces, bone.head_local, bone.tail_local, radius_for(bone.name))
        key = tuple(round(x, 5) for x in bone.head_local)
        if key not in seen:
            seen.add(key)
            append_uv_sphere(verts, faces, bone.head_local, max(0.010, radius_for(bone.name) * 1.35))
    for bone in bones:
        if not bone.children:
            append_uv_sphere(verts, faces, bone.tail_local, max(0.007, radius_for(bone.name)))
    # Palm pad bridges the five metacarpal branches into one continuous hand volume.
    # It is a synthetic geometry proxy, not anatomical or human-derived geometry.
    append_uv_sphere(verts, faces, armature.data.bones["Wrist"].head_local, 0.058, segments=20, rings=12)
    # Distinct upper-arm cloth proxy overlaps the arm tube and both joint caps.
    append_tube(
        verts, faces,
        armature.data.bones["Shoulder"].head_local,
        armature.data.bones["Elbow"].head_local,
        0.048, segments=16, rings=8,
    )
    mesh = bpy.data.meshes.new("ContinuousSyntheticArmHandSurface")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("ContinuousSyntheticArmHandSurface", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    remesh = obj.modifiers.new("VoxelUnionWatertight", "REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = 0.004
    bpy.ops.object.modifier_apply(modifier=remesh.name)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj, bones


def connected_components(mesh):
    adjacency = [[] for _ in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        adjacency[a].append(b)
        adjacency[b].append(a)
    visited = set()
    count = 0
    for start in range(len(mesh.vertices)):
        if start in visited:
            continue
        count += 1
        stack = [start]
        visited.add(start)
        while stack:
            current = stack.pop()
            for nxt in adjacency[current]:
                if nxt not in visited:
                    visited.add(nxt)
                    stack.append(nxt)
    return count


def distance_to_segment(point, start, end):
    segment = end - start
    denom = segment.length_squared
    if denom < 1e-12:
        return (point - start).length
    t = max(0.0, min(1.0, (point - start).dot(segment) / denom))
    return (point - (start + t * segment)).length


def bind_weights(mesh_obj, armature, bones):
    groups = {bone.name: mesh_obj.vertex_groups.new(name=bone.name) for bone in bones}
    segments = [(b.name, b.head_local.copy(), b.tail_local.copy()) for b in bones]
    max_sum_error = 0.0
    min_weight = 1.0
    max_influences = 0
    for vertex in mesh_obj.data.vertices:
        distances = sorted(
            ((distance_to_segment(vertex.co, start, end), name) for name, start, end in segments),
            key=lambda item: item[0],
        )[:2]
        raw = [1.0 / ((distance + 0.012) ** 2) for distance, _ in distances]
        total = sum(raw)
        weights = [value / total for value in raw]
        max_sum_error = max(max_sum_error, abs(sum(weights) - 1.0))
        min_weight = min(min_weight, min(weights))
        max_influences = max(max_influences, len(weights))
        for (_, name), weight in zip(distances, weights):
            groups[name].add([vertex.index], weight, "REPLACE")
    modifier = mesh_obj.modifiers.new("SyntheticArmatureDeform", "ARMATURE")
    modifier.object = armature
    return {
        "weight_sum_max_error": max_sum_error,
        "minimum_influence_weight": min_weight,
        "maximum_influences_per_vertex": max_influences,
        "weighted_bone_count": len(groups),
    }


def evaluated_world_vertices(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        return [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()


def main():
    args = parse_args()
    reset_scene()
    armature = import_armature(args.bvh)
    armature.data.pose_position = "REST"
    surface, bones = build_continuous_surface(armature)
    component_count = connected_components(surface.data)
    edge_map = {tuple(sorted(edge.vertices)): i for i, edge in enumerate(surface.data.edges)}
    incidence = [0] * len(surface.data.edges)
    for polygon in surface.data.polygons:
        for key in polygon.edge_keys:
            incidence[edge_map[tuple(sorted(key))]] += 1
    non_manifold = sum(1 for n in incidence if n != 2)
    weights = bind_weights(surface, armature, bones)

    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, 91
    scene.frame_set(1)
    rest = evaluated_world_vertices(surface)
    armature.data.pose_position = "POSE"
    scene.frame_set(46)
    mid = evaluated_world_vertices(surface)
    displacement = max((a - b).length for a, b in zip(rest, mid))
    if component_count != 1:
        raise RuntimeError(f"Surface has {component_count} disconnected components")
    if non_manifold:
        raise RuntimeError(f"Surface has {non_manifold} non-manifold edges")
    if weights["weight_sum_max_error"] > 1e-9 or weights["maximum_influences_per_vertex"] != 2:
        raise RuntimeError(f"Invalid skin weights: {weights}")
    if displacement < 0.001:
        raise RuntimeError("Continuous surface did not deform under the imported BVH action")
    if len(surface.data.vertices) < 1000:
        raise RuntimeError("Voxel union unexpectedly produced a low-resolution surface")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out))
    result = {
        "stage": "V4.2.6-E-continuous-surface-sleeve",
        "side": args.side,
        "blender_version": bpy.app.version_string,
        "armature_bones": len(bones),
        "surface_vertices": len(surface.data.vertices),
        "surface_polygons": len(surface.data.polygons),
        "connected_components": component_count,
        "non_manifold_edges": non_manifold,
        "voxel_size_m": 0.004,
        "upper_arm_sleeve_proxy": True,
        "weight_metrics": weights,
        "mid_pose_max_displacement_m": displacement,
        "continuous_surface_pass": True,
        "visual_acceptance": False,
        "production_asset_approved": False,
        "blend_file": str(args.out),
    }
    print("V4_2_6_E_SURFACE", json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
