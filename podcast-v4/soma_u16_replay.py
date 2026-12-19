import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Matrix

root = Path("u15-motion-export")
out = Path("u16-replay")
out.mkdir(exist_ok=True)
d = json.loads((root/"full-transforms.json").read_text())
frames = d["frames"]
bpy.ops.wm.open_mainfile(filepath=str(Path("u16-armature/soma-u16-armature.blend").resolve()))
scene = bpy.context.scene
obj = bpy.data.objects["SOMA"]
rig = bpy.data.objects["SOMA full"]
assert rig.type == "ARMATURE" and len(obj.data.polygons) > 0
names=d["names"]; parents=d["parents"]
assert len(rig.data.bones)==len(names)==110
for i,name in enumerate(names):
    bone = rig.data.bones[name]
    assert (bone.parent.name if bone.parent else None)==(names[parents[i]] if i else None)
assert rig.animation_data and rig.animation_data.action
assert any(m.type == "ARMATURE" and m.object == rig for m in obj.modifiers)
weights=np.asarray(d["weights"],dtype=float)
metrics=[]
for i,f in enumerate(frames):
    scene.frame_set(i+1)
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    actual = np.array([tuple(v.co) for v in evaluated.data.vertices])
    delta = np.asarray(f["world"]) @ np.linalg.inv(np.asarray(f["bind"]))
    base=np.asarray(f["rest"]); hom=np.c_[base,np.ones(len(base))]
    expected = np.einsum("vb,bij,vj->vi",weights,delta,hom,optimize=True)[:,:3]
    err = np.linalg.norm(actual-expected,axis=1)
    original = np.linalg.norm(actual-np.asarray(f["vertices"]),axis=1)
    metrics.append(dict(frame=i+1,maximum=float(err.max()),rms=float(np.sqrt(np.mean(original**2))),p99=float(np.quantile(original,.99)),original_max=float(original.max())))
(out/"replay-audit.json").write_text(json.dumps(dict(frames=metrics,bones=110,parent_links=109,visual_acceptance=False),indent=2))
assert len(metrics)==61
assert all(m["maximum"]<=1e-4 and m["rms"]<=.001 and m["p99"]<=.005 and m["original_max"]<=.02 for m in metrics)
# Compare evaluated wrist joint positions with native FK, not just mesh error.
wrist_audit=[]
for f in frames:
    scene.frame_set(f["frame"])
    bpy.context.view_layer.update()
    row={"frame":f["frame"]}
    for side in ("Left","Right"):
        n=side+"Hand"
        i=names.index(n)
        bone=rig.pose.bones[n]
        expected=Matrix(f["world"][i]) @ Matrix(f["bind"][i]).inverted() @ bone.bone.matrix_local
        err=(bone.matrix.translation-expected.translation).length
        row[side+"_matrix_error"]=err
        row[side+"_native_wrist"]=f["wrist_positions"][side]
        assert err<=1e-4,(f["frame"],side,err)
    wrist_audit.append(row)
(out/"wrist-audit.json").write_text(json.dumps(wrist_audit,indent=2))
allv = np.concatenate([np.asarray(f["vertices"]) for f in frames])
center = Vector((allv.min(axis=0)+allv.max(axis=0))/2)
span = float(np.max(np.ptp(allv,axis=0)))
assert span > 0
for p in obj.data.polygons:
    p.use_smooth = True
obj.color = (.62,.68,.75,1)
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "OBJECT"
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = True
scene.render.resolution_x = 640
scene.render.resolution_y = 640
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.fps = 30
camera_data = bpy.data.cameras.new("AuditCamera")
camera = bpy.data.objects.new("AuditCamera",camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.ortho_scale = span*1.25
# SOMA Y-up: confirm head-to-foot extent and use explicit camera up.
extent = np.ptp(allv,axis=0)
assert extent[1] > extent[2], extent
up = Vector((0,1,0))
for name, direction in (("axis_y",(0,0,1)),("axis_x",(1,0,0)),("oblique",(1,0.15,1))):
    back = Vector(direction).normalized()
    right = up.cross(back).normalized()
    camera_up = back.cross(right).normalized()
    camera.location = center + back*span*3
    camera.rotation_euler = Matrix((right,camera_up,back)).transposed().to_euler()
    assert camera_up.dot(up) > .95
    for i in range(1,62):
        scene.frame_set(i)
        scene.render.filepath = str((out/f"{name}-{i:03d}.png").resolve())
        bpy.ops.render.render(write_still=True)
