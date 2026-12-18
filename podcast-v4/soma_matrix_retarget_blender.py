import bpy,json,math
from mathutils import Matrix,Vector
from pathlib import Path
root=Path("soma-matrix-retarget")
d=json.loads((root/"matrix-retarget-data.json").read_text())
pub=d["public_names"];tn=d["target_names"];mapping=[int(x) for x in d["target_to_public"]]
parents=[int(x) for x in d["target_parents"]]
bind=[Matrix(m) for m in d["bind_world"]]
verts=d["frames"][1]["vertices"];faces=[]
# Obtain mesh topology from a neutral SOMA layer export encoded by vertex order; faces supplied separately below.
faces=d["faces"]
frames=d["frames"]
assert len(pub)==78 and len(tn)==110 and len(mapping)==110
assert all(0<=x<len(pub) for x in mapping)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
ad=bpy.data.armatures.new("SOMA_Matrix_Rig");arm=bpy.data.objects.new("SOMA_Matrix_Rig",ad);bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active=arm;arm.select_set(True);bpy.ops.object.mode_set(mode="EDIT")
for i,name in enumerate(tn):
 eb=ad.edit_bones.new(name);eb.matrix=bind[i]
 children=[k for k,p in enumerate(parents) if p==i and k!=i]
 eb.length=max((bind[children[0]].translation-eb.head).length if children else 0.02,0.01)
for i,name in enumerate(tn):
 p=parents[i]
 if p>=0 and p!=i:ad.edit_bones[name].parent=ad.edit_bones[tn[p]];ad.edit_bones[name].use_connect=False
bpy.ops.object.mode_set(mode="OBJECT")
mesh=bpy.data.meshes.new("SOMA_Body");mesh.from_pydata(verts,[],faces);mesh.update()
obj=bpy.data.objects.new("SOMA_Body",mesh);bpy.context.collection.objects.link(obj)
for name in tn:obj.vertex_groups.new(name=name)
# weights need to be included in data for exact skinning
for vi,row in enumerate(d["weights"]):
 for ji,w in enumerate(row):
  if w>1e-8:obj.vertex_groups[ji].add([vi],float(w),"REPLACE")
mod=obj.modifiers.new("SOMA_Armature","ARMATURE");mod.object=arm;obj.parent=arm
neutral=[Matrix(m) for m in frames[1]["public_transforms"]]
results=[]
for frame in frames:
 current=[Matrix(m) for m in frame["public_transforms"]]
 # Public transform indices align with target joint positions at offset 1; target_to_public is explicit and includes root mapping.
 for i,name in enumerate(tn):
  j=mapping[i]
  delta=current[j]@neutral[j].inverted_safe()
  target_world=delta@bind[i]
  p=parents[i]
  target_local=target_world if p<0 or p==i else (current[mapping[p]]@neutral[mapping[p]].inverted_safe()@bind[p]).inverted_safe()@target_world
  pb=arm.pose.bones[name]
  pb.matrix=target_world
 bpy.context.view_layer.update()
 deps=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(deps);me=ev.to_mesh()
 try:actual=[ev.matrix_world@v.co.copy() for v in me.vertices]
 finally:ev.to_mesh_clear()
 expected=[Vector(v) for v in frame["vertices"]]
 delta=[(a-b).length for a,b in zip(actual,expected)]
 results.append({"angle":frame["angle"],"rms":math.sqrt(sum(x*x for x in delta)/len(delta)),
  "max":max(delta),"moved":sum(x>1e-6 for x in delta)})
report={"method":"public transform delta applied to target bind-world matrices",
"index_alignment":"public transforms use Root at index 0; target_to_public mapping applied directly",
"frames":results,"visual_acceptance":False,"production_approved":False,
"note":"This is a candidate retarget hypothesis; numerical/visual validation is required."}
(root/"matrix-retarget-report.json").write_text(json.dumps(report,indent=2)+"\n")
bpy.ops.wm.save_as_mainfile(filepath=str(root/"soma-matrix-retarget.blend"))
print(json.dumps(report,indent=2))
