import bpy, numpy as np, json
from mathutils import Vector
from pathlib import Path
root=Path("soma-rig-poc")
d=np.load(root/"body-rig-data.npz")
verts=d["vertices"]; faces=d["faces"]; weights=d["weights"]; parents=d["parents"]; names=d["names"].tolist(); bind=d["bind_world"]
assert weights.shape==(len(verts),len(names))
assert len(parents)==len(names)==len(bind)
assert np.isfinite(weights).all() and np.isfinite(verts).all()
assert np.max(np.abs(weights.sum(axis=1)-1.0))<1e-3, "skin weights are not normalized"
# Construct rest bones from authoritative bind-world joint positions.
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
arm_data=bpy.data.armatures.new("SOMA_Rig")
arm=bpy.data.objects.new("SOMA_Rig",arm_data); bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active=arm; arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
heads=[Vector(bind[i,:3,3].tolist()) for i in range(len(names))]
for i,name in enumerate(names):
    child=[k for k,p in enumerate(parents) if int(p)==i]
    if child: tail=heads[child[0]]
    else: tail=heads[i]+Vector((0,0.02,0))
    if (tail-heads[i]).length<1e-5: tail=heads[i]+Vector((0,0.02,0))
    bone=arm_data.edit_bones.new(str(name)); bone.head=heads[i]; bone.tail=tail
    p=int(parents[i])
    if p>=0: bone.parent=arm_data.edit_bones.get(str(names[p]))
bpy.ops.object.mode_set(mode="OBJECT")
mesh=bpy.data.meshes.new("SOMA_Body"); mesh.from_pydata(verts.tolist(),[],faces.tolist()); mesh.update()
obj=bpy.data.objects.new("SOMA_Body",mesh); bpy.context.collection.objects.link(obj)
for i,name in enumerate(names): obj.vertex_groups.new(name=str(name))
for vi,row in enumerate(weights):
    for ji,w in enumerate(row):
        if float(w)>1e-6: obj.vertex_groups[ji].add([vi],float(w),"REPLACE")
mod=obj.modifiers.new("SOMA_Armature","ARMATURE"); mod.object=arm
obj.parent=arm
# Confirm neutral pose does not move geometry materially.
bpy.context.view_layer.update()
before=np.array([obj.matrix_world@v.co for v in obj.data.vertices])
# Apply a small test rotation to an upper-arm bone with sufficient descendants.
candidate=next((n for n in names if n.endswith("Arm") and "ForeArm" not in n),None)
assert candidate, "No upper-arm target bone found"
pb=arm.pose.bones[candidate]
pb.rotation_mode="XYZ"; pb.rotation_euler[1]=0.08
bpy.context.view_layer.update()
after=np.array([obj.matrix_world@v.co for v in obj.data.vertices])
delta=np.linalg.norm(after-before,axis=1)
moved=int((delta>1e-6).sum()); max_delta=float(delta.max())
assert moved>10 and max_delta>1e-5, "Pose test did not deform mesh"
report={"vertices":len(verts),"faces":len(faces),"bones":len(names),
 "normalized_weights":True,"pose_test_bone":candidate,"moved_vertices":moved,
 "max_vertex_displacement":max_delta,
 "neutral_vs_bind_pose_note":"Rest-bone construction uses bind-world translations; orientation equivalence requires visual inspection.",
 "visual_acceptance":False,"production_approved":False}
(root/"blender-rig-report.json").write_text(json.dumps(report,indent=2)+"\n")
bpy.ops.wm.save_as_mainfile(filepath=str(root/"soma-rig-poc.blend"))
print(json.dumps(report,indent=2))
