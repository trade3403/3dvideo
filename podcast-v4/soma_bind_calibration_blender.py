import bpy,json
from mathutils import Matrix,Vector
from pathlib import Path
root=Path("soma-bind-calibration")
d=json.loads((root/"bind-calibration-data.json").read_text())
names=d["names"]; parents=[int(x) for x in d["parents"]]
bind=[Matrix(m) for m in d["bind_world"]]
verts=d["vertices"]; faces=d["faces"]; weights=d["weights"]
assert len(names)==len(parents)==len(bind)==110
assert len(weights)==len(verts) and all(len(r)==len(names) for r in weights)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
ad=bpy.data.armatures.new("SOMA_Bind_Rig")
arm=bpy.data.objects.new("SOMA_Bind_Rig",ad);bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active=arm;arm.select_set(True);bpy.ops.object.mode_set(mode="EDIT")
# Set each bone's full world-space rest transform from SOMA's authoritative bind matrix.
for i,name in enumerate(names):
 eb=ad.edit_bones.new(str(name));eb.matrix=bind[i]
 children=[k for k,p in enumerate(parents) if p==i and k!=i]
 if children:
  tail=bind[children[0]].translation
  length=(tail-eb.head).length
  eb.length=max(length,0.01)
 else: eb.length=0.02
# Apply hierarchy after all matrices have been assigned.
for i,name in enumerate(names):
 p=parents[i]
 if p>=0 and p!=i:
  ad.edit_bones[name].parent=ad.edit_bones[names[p]]
  ad.edit_bones[name].use_connect=False
bpy.ops.object.mode_set(mode="OBJECT")
mesh=bpy.data.meshes.new("SOMA_Body");mesh.from_pydata(verts,[],faces);mesh.update()
obj=bpy.data.objects.new("SOMA_Body",mesh);bpy.context.collection.objects.link(obj)
for name in names:obj.vertex_groups.new(name=name)
for vi,row in enumerate(weights):
 for ji,w in enumerate(row):
  if w>1e-8:obj.vertex_groups[ji].add([vi],float(w),"REPLACE")
mod=obj.modifiers.new("SOMA_Armature","ARMATURE");mod.object=arm;obj.parent=arm
bpy.context.view_layer.update()
# Compare armature rest matrix translations with SOMA's exact bind-world translations.
errs=[]
for i,name in enumerate(names):
 actual=arm.data.bones[name].matrix_local.translation
 expected=bind[i].translation
 errs.append((actual-expected).length)
max_err=max(errs)
# Evaluate mesh with armature in neutral pose.
deps=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(deps);me=ev.to_mesh()
try:
 evaluated=[ev.matrix_world@v.co.copy() for v in me.vertices]
finally:ev.to_mesh_clear()
rest_delta=[(Vector(verts[i])-evaluated[i]).length for i in range(len(verts))]
report={"vertices":len(verts),"faces":len(faces),"bones":len(names),
"max_joint_translation_error":max_err,"median_joint_translation_error":sorted(errs)[len(errs)//2],
"neutral_mesh_max_vertex_delta":max(rest_delta),"neutral_mesh_median_vertex_delta":sorted(rest_delta)[len(rest_delta)//2],
"weight_rows_normalized":all(abs(sum(r)-1.0)<1e-3 for r in weights),
"matrix_source":"SOMA bind_pose_world full 4x4","visual_acceptance":False,"production_approved":False}
(root/"blender-bind-calibration-report.json").write_text(json.dumps(report,indent=2)+"\n")
bpy.ops.wm.save_as_mainfile(filepath=str(root/"soma-bind-calibration.blend"))
print(json.dumps(report,indent=2))
