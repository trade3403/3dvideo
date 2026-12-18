import bpy,json,math
from mathutils import Vector
from pathlib import Path
root=Path("soma-rig-poc")
d=json.loads((root/"body-rig-data.json").read_text())
verts=d["vertices"]; faces=d["faces"]; weights=d["weights"]; parents=d["parents"]; names=d["names"]; bind=d["bind_world"]
assert len(weights)==len(verts) and all(len(r)==len(names) for r in weights)
assert len(parents)==len(names)==len(bind)
assert all(abs(sum(r)-1.0)<1e-3 for r in weights)
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
ad=bpy.data.armatures.new("SOMA_Rig"); arm=bpy.data.objects.new("SOMA_Rig",ad); bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active=arm; arm.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
heads=[Vector((m[0][3],m[1][3],m[2][3])) for m in bind]
for i,name in enumerate(names):
 children=[k for k,p in enumerate(parents) if int(p)==i]
 tail=heads[children[0]] if children else heads[i]+Vector((0,0.02,0))
 if (tail-heads[i]).length<1e-5:tail=heads[i]+Vector((0,0.02,0))
 bone=ad.edit_bones.new(str(name)); bone.head=heads[i]; bone.tail=tail
 p=int(parents[i])
 if p>=0:bone.parent=ad.edit_bones.get(str(names[p]))
bpy.ops.object.mode_set(mode="OBJECT")
mesh=bpy.data.meshes.new("SOMA_Body"); mesh.from_pydata(verts,[],faces); mesh.update()
obj=bpy.data.objects.new("SOMA_Body",mesh); bpy.context.collection.objects.link(obj)
for name in names:obj.vertex_groups.new(name=str(name))
for vi,row in enumerate(weights):
 for ji,w in enumerate(row):
  if w>1e-6:obj.vertex_groups[ji].add([vi],float(w),"REPLACE")
mod=obj.modifiers.new("SOMA_Armature","ARMATURE"); mod.object=arm; obj.parent=arm
bpy.context.view_layer.update()
before=[obj.matrix_world@v.co for v in obj.data.vertices]
candidate=next((n for n in names if n.endswith("Arm") and "ForeArm" not in n),None)
assert candidate,"No upper-arm bone found"
pb=arm.pose.bones[candidate]; pb.rotation_mode="XYZ"; pb.rotation_euler[1]=0.08
bpy.context.view_layer.update()
after=[obj.matrix_world@v.co for v in obj.data.vertices]
delta=[(a-b).length for a,b in zip(after,before)]
moved=sum(x>1e-6 for x in delta); max_delta=max(delta)
assert moved>10 and max_delta>1e-5,"Pose test did not deform mesh"
report={"vertices":len(verts),"faces":len(faces),"bones":len(names),"normalized_weights":True,
 "pose_test_bone":candidate,"moved_vertices":moved,"max_vertex_displacement":max_delta,
 "visual_acceptance":False,"production_approved":False}
(root/"blender-rig-report.json").write_text(json.dumps(report,indent=2)+"\n")
bpy.ops.wm.save_as_mainfile(filepath=str(root/"soma-rig-poc.blend"))
print(json.dumps(report,indent=2))
