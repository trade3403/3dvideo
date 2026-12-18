import bpy,json,math
from mathutils import Matrix,Vector
from pathlib import Path
root=Path("soma-blender-motion-compare")
d=json.loads((root/"motion-reference.json").read_text())
names=d["names"];parents=[int(x) for x in d["parents"]];bind=[Matrix(m) for m in d["bind_world"]]
verts=d["vertices"];faces=d["faces"];weights=d["weights"]
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
ad=bpy.data.armatures.new("SOMA_Motion_Rig");arm=bpy.data.objects.new("SOMA_Motion_Rig",ad);bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active=arm;arm.select_set(True);bpy.ops.object.mode_set(mode="EDIT")
for i,name in enumerate(names):
 eb=ad.edit_bones.new(name);eb.matrix=bind[i]
 children=[k for k,p in enumerate(parents) if p==i and k!=i]
 eb.length=max((bind[children[0]].translation-eb.head).length if children else 0.02,0.01)
for i,name in enumerate(names):
 p=parents[i]
 if p>=0 and p!=i:ad.edit_bones[name].parent=ad.edit_bones[names[p]];ad.edit_bones[name].use_connect=False
bpy.ops.object.mode_set(mode="OBJECT")
mesh=bpy.data.meshes.new("SOMA_Body");mesh.from_pydata(verts,[],faces);mesh.update()
obj=bpy.data.objects.new("SOMA_Body",mesh);bpy.context.collection.objects.link(obj)
for name in names:obj.vertex_groups.new(name=name)
for vi,row in enumerate(weights):
 for ji,w in enumerate(row):
  if w>1e-8:obj.vertex_groups[ji].add([vi],float(w),"REPLACE")
mod=obj.modifiers.new("SOMA_Armature","ARMATURE");mod.object=arm;obj.parent=arm
bpy.context.view_layer.update()
def evaluated():
 deps=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(deps);me=ev.to_mesh()
 try:return [ev.matrix_world@v.co.copy() for v in me.vertices]
 finally:ev.to_mesh_clear()
bone_name=d["pose_joint"];pb=arm.pose.bones[bone_name];pb.rotation_mode="QUATERNION"
axis_candidates=[(axis,sign) for axis in range(3) for sign in (-1,1)]
results=[]
for axis,sign in axis_candidates:
 errors=[]
 for frame in d["frames"]:
  pb.rotation_quaternion=(1,0,0,0)
  angle=frame["angle"]*sign
  q=[math.cos(angle/2),0.0,0.0,0.0]
  q[axis+1]=math.sin(angle/2)
  pb.rotation_quaternion=q
  actual=evaluated();expected=frame["vertices"]
  delta=[(actual[i]-Vector(expected[i])).length for i in range(len(expected))]
  errors.append({"angle":frame["angle"],"rms":math.sqrt(sum(x*x for x in delta)/len(delta)),
                 "max":max(delta),"moved":sum(x>1e-6 for x in delta)})
 score=sum(x["rms"] for x in errors)/len(errors)
 results.append({"axis":"XYZ"[axis],"sign":sign,"mean_rms":score,"frames":errors})
best=min(results,key=lambda x:x["mean_rms"])
report={"joint":bone_name,"pose_tensor_index":d["pose_tensor_index"],
"candidate_axis_sign_tests":results,"best_fit":best,
"interpretation":"Empirical single-joint axis/sign calibration only; not whole-body or visual acceptance.",
"visual_acceptance":False,"production_approved":False}
(root/"blender-motion-comparison-report.json").write_text(json.dumps(report,indent=2)+"\n")
bpy.ops.wm.save_as_mainfile(filepath=str(root/"soma-motion-comparison.blend"))
print(json.dumps({"joint":bone_name,"best_fit":best},indent=2))
