"""Bounded diagnostic for the migrated official-assets fixture, not a visual pass."""
import bpy
import json
import math
import time
from pathlib import Path
from mathutils import Quaternion

out = Path("output").resolve()
out.mkdir(exist_ok=True)
scene = bpy.context.scene
roles = {"Alex": ("short01", "male_casualsuit01"),
         "Emma": ("long01", "female_casualsuit01")}
report = {"blender": bpy.app.version_string, "visual_acceptance": False,
          "collision_test": False, "characters": {}, "frames": [], "renders": []}
problems = []
pairs = []

def update(frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()

def points(obj):
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [ev.matrix_world @ v.co for v in ev.data.vertices]

def image_nodes(tree, seen):
    if tree is None or tree.as_pointer() in seen:
        return
    seen.add(tree.as_pointer())
    for node in tree.nodes:
        if node.type == "TEX_IMAGE":
            yield node.image
        elif node.type == "GROUP":
            yield from image_nodes(node.node_tree, seen)

def texture_audit(obj):
    images = {}
    for material in obj.data.materials:
        if material and material.use_nodes:
            for im in image_nodes(material.node_tree, set()):
                if im is None:
                    problems.append(obj.name + ": empty texture node")
                    continue
                packed = bool(im.packed_file) or bool(im.packed_files)
                images[im.name] = {"source": im.source, "packed": packed,
                                   "size": list(im.size)}
                if im.source == "FILE" and (not packed or min(im.size) == 0):
                    problems.append(obj.name + ": missing/unpacked " + im.name)
    return images

def mesh_metrics(obj):
    coords = points(obj)
    assert coords and all(math.isfinite(x) for v in coords for x in v), obj.name
    return {"vertices": len(coords),
            "bounds": [[min(v[i] for v in coords) for i in range(3)],
                       [max(v[i] for v in coords) for i in range(3)]]}

update(13)
for role, names in roles.items():
    body = bpy.data.objects[role]
    rig = next(m.object for m in body.modifiers if m.type == "ARMATURE")
    assets = [bpy.data.objects[role + "." + name] for name in names]
    row = {"body_textures": texture_audit(body), "assets": [],
           "visible_related_objects": [o.name for o in scene.objects
               if o.name.startswith(role) and not o.hide_render],
           "hidden_related_objects": [o.name for o in scene.objects
               if o.name.startswith(role) and o.hide_render]}
    report["characters"][role] = row
    deform = {b.name for b in rig.data.bones if b.use_deform}
    for obj in assets:
        assert not obj.hide_render and any(m.type == "ARMATURE" and m.object == rig
                                           for m in obj.modifiers), obj.name
        groups = {g.index for g in obj.vertex_groups if g.name in deform}
        weights = [sum(g.weight for g in v.groups if g.group in groups)
                   for v in obj.data.vertices]
        unweighted = sum(w <= 1e-8 for w in weights)
        if unweighted:
            problems.append(f"{obj.name}: {unweighted} unweighted vertices")
        row["assets"].append({"name": obj.name, "vertices": len(weights),
                              "unweighted": unweighted,
                              "max_weight_sum_error": max(abs(w-1) for w in weights),
                              "textures": texture_audit(obj)})
    pairs.append((body, rig, assets))

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 16
scene.cycles.use_denoising = False
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

def render(name):
    scene.render.filepath = str(out / (name + ".png"))
    start = time.monotonic()
    bpy.ops.render.render(write_still=True)
    report["renders"].append({"name": name, "seconds": time.monotonic()-start,
                              "exposure": scene.view_settings.exposure})

for frame in (1, 13, 48, 93, 139, 185):
    update(frame)
    row = {"frame": frame, "characters": {}}
    for body, rig, assets in pairs:
        jaw = body.data.shape_keys.key_blocks["!ex-jawOpen"]
        row["characters"][body.name] = {"jaw": float(jaw.value),
            "geometry": {o.name: mesh_metrics(o) for o in [body, *assets]}}
    report["frames"].append(row)
    if frame in (13, 93, 185):
        render(f"baseline-{frame:03d}")

update(13)
original_exposure = scene.view_settings.exposure
try:
    scene.view_settings.exposure = original_exposure - 0.65
    render("exposure-minus-065")
finally:
    scene.view_settings.exposure = original_exposure

# Stress the same bone as the previous prototype, but on the official assets.
# Vertex displacement measures deformation, NOT whether clothing intersects skin.
stress = []
saved = []
try:
    for body, rig, assets in pairs:
        garment = assets[1]
        before = points(garment)
        bone = rig.pose.bones["upperarm01.L"]
        saved.append((bone, bone.rotation_mode, bone.matrix_basis.copy()))
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = bone.rotation_quaternion @ Quaternion((0,0,1), math.radians(15))
        bpy.context.view_layer.update()
        after = points(garment)
        assert len(before) == len(after), garment.name
        delta = max((a-b).length for a,b in zip(before,after))
        if delta <= 1e-5:
            problems.append(garment.name + ": no measurable stress deformation")
        stress.append({"role": body.name, "garment": garment.name,
                       "max_displacement_scene_units": delta})
    render("arm-stress")
finally:
    for bone, mode, matrix in saved:
        bone.rotation_mode = mode
        bone.matrix_basis = matrix
    bpy.context.view_layer.update()

report["stress"] = stress
report["problems"] = problems
report["diagnostic_pass"] = not problems
(out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("OFFICIAL_REVIEW", json.dumps(report))
if problems:
    raise RuntimeError("; ".join(problems))
