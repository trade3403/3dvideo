import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix

root = Path("soma-continuous-motion")
d = json.loads((root / "continuous-motion-data.json").read_text())
frames = d["frames"]
assert len(frames) == 21
neutral = frames[len(frames)//2]
base = np.asarray(neutral["vertices"], dtype=np.float64)
rest = np.asarray(neutral["transforms"], dtype=np.float64)
weights = np.asarray(d["weights"], dtype=np.float64)
mapping = np.asarray(d["target_to_public"], dtype=int).reshape(-1)
assert weights.shape == (len(base), len(mapping))
assert np.all(mapping >= 0) and np.all(mapping < len(rest))
assert np.all(weights >= 0) and np.allclose(weights.sum(axis=1), 1, atol=1e-4)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
arm = bpy.data.armatures.new("SOMA")
rig = bpy.data.objects.new("SOMA", arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
for j in sorted(set(mapping.tolist())):
    bone = arm.edit_bones.new(f"joint_{j}")
    bone.head = (0, 0, 0)
    bone.tail = (0, .05, 0)
    bone.matrix = Matrix(rest[j].tolist())
bpy.ops.object.mode_set(mode="OBJECT")
mesh = bpy.data.meshes.new("SOMA_mesh")
mesh.from_pydata(base.tolist(), [], d.get("faces", []))
mesh.update()
obj = bpy.data.objects.new("SOMA_mesh", mesh)
bpy.context.collection.objects.link(obj)
for j in sorted(set(mapping.tolist())):
    group = obj.vertex_groups.new(name=f"joint_{j}")
    combined = weights[:, mapping == j].sum(axis=1)
    for i in np.flatnonzero(combined > 0):
        group.add([int(i)], float(combined[i]), "REPLACE")
mod = obj.modifiers.new("SOMA linear skinning", "ARMATURE")
mod.object = rig
mod.use_deform_preserve_volume = False
mod.use_vertex_groups = True
mod.use_bone_envelopes = False
inverse = np.linalg.inv(rest)
hom = np.column_stack([base, np.ones(len(base))])
metrics = []
def measure(a, b):
    e = np.linalg.norm(a-b, axis=1)
    return dict(rms=float(np.sqrt(np.mean(e**2))), p99=float(np.quantile(e,.99)), maximum=float(e.max()))
for index, f in enumerate(frames):
    bpy.context.scene.frame_set(index+1)
    delta = np.asarray(f["transforms"], dtype=np.float64) @ inverse
    for j in sorted(set(mapping.tolist())):
        pb = rig.pose.bones[f"joint_{j}"]
        pb.matrix = Matrix(delta[j].tolist()) @ pb.bone.matrix_local
        pb.rotation_mode = "QUATERNION"
        for channel in ("location", "rotation_quaternion", "scale"):
            pb.keyframe_insert(data_path=channel, frame=index+1)
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    actual = np.array([tuple(v.co) for v in evaluated.data.vertices])
    predicted = np.einsum("vb,bij,vj->vi", weights, delta[mapping], hom, optimize=True)[:,:3]
    metrics.append(dict(frame=f["frame"], reference=measure(actual,predicted), original=measure(actual,np.asarray(f["vertices"]))))
bpy.context.scene.frame_start = 1
bpy.context.scene.frame_end = len(frames)
bpy.ops.wm.save_as_mainfile(filepath=str((root/"soma-armature.blend").resolve()))
report = dict(frames=metrics, visual_acceptance=False, hierarchy="independent public joint transforms", face_count=len(mesh.polygons))
(root/"armature-audit.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
assert all(m["reference"]["maximum"] <= 1e-4 for m in metrics)
assert all(m["original"]["rms"] <= .001 and m["original"]["p99"] <= .005 and m["original"]["maximum"] <= .02 for m in metrics)
