"""V4.2.6-F synthetic surface diagnostic renders (not production imagery)."""
import argparse
import json
from pathlib import Path

import bpy
from mathutils import Vector


def parse_args():
    import sys
    values = sys.argv
    if "--" not in values:
        raise SystemExit("Expected Blender -- separator")
    p = argparse.ArgumentParser()
    p.add_argument("--blend", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    return p.parse_args(values[values.index("--") + 1:])


def main():
    args = parse_args()
    bpy.ops.wm.open_mainfile(filepath=str(args.blend))
    scene = bpy.context.scene
    meshes = [o for o in scene.objects if o.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one synthetic surface mesh, got {len(meshes)}")
    mesh = meshes[0]
    points = [mesh.matrix_world @ Vector(corner) for corner in mesh.bound_box]
    center = sum(points, Vector()) / len(points)
    radius = max((p - center).length for p in points)
    if radius <= 0:
        raise RuntimeError("Invalid surface bounds")

    material = bpy.data.materials.new("DiagnosticNeutralClay")
    material.diffuse_color = (0.42, 0.46, 0.52, 1.0)
    mesh.data.materials.clear()
    mesh.data.materials.append(material)

    camera_data = bpy.data.cameras.new("DiagnosticCamera")
    camera = bpy.data.objects.new("DiagnosticCamera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = center + Vector((radius * 2.6, -radius * 3.2, radius * 1.7))
    direction = center - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = radius * 2.8
    scene.camera = camera

    light_data = bpy.data.lights.new("DiagnosticKey", "AREA")
    light = bpy.data.objects.new("DiagnosticKey", light_data)
    scene.collection.objects.link(light)
    light.location = center + Vector((radius * 1.5, -radius * 2.0, radius * 3.0))
    light_data.energy = 900
    light_data.shape = "DISK"
    light_data.size = radius * 2.0

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.world.color = (0.08, 0.08, 0.08)
    args.out.mkdir(parents=True, exist_ok=True)

    frames = [1, max(scene.frame_start, (scene.frame_start + scene.frame_end) // 2), scene.frame_end]
    outputs = []
    for frame in frames:
        scene.frame_set(frame)
        scene.render.filepath = str(args.out / f"{args.blend.stem}-frame-{frame:04d}.png")
        bpy.ops.render.render(write_still=True)
        path = Path(scene.render.filepath)
        if not path.is_file() or path.stat().st_size < 1000:
            raise RuntimeError(f"Missing or empty diagnostic render: {path}")
        outputs.append({"frame": frame, "path": str(path), "bytes": path.stat().st_size})
    report = {
        "stage": "V4.2.6-F-synthetic-diagnostic-renders",
        "blend": str(args.blend),
        "frames": outputs,
        "resolution": [640, 640],
        "synthetic_only": True,
        "visual_acceptance": False,
        "production_asset_approved": False,
    }
    (args.out / f"{args.blend.stem}-render-report.json").write_text(json.dumps(report, indent=2))
    print("V4_2_6_F_RENDER", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
