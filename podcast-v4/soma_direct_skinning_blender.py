import bpy,json,math
from mathutils import Vector
from pathlib import Path
root=Path("soma-direct-skinning")
d=json.loads((root/"direct-skinning-data.json").read_text())
base=d["vertices"];weights=d["weights"];mapping=d["target_to_public"]
assert len(base)==18056 and len(weights)==len(base) and len(mapping)==110
# Use the empirically selected column-vector transform convention:
# skin_i = current_public_i @ inverse(neutral_public_i)
# vertex' = sum_j weight_j * skin_j @ [vertex,1].
neutral=d["frames"][1]["transforms"]
results=[]
for frame in d["frames"]:
 current=frame["transforms"]
 matrices=[]
 for public_index in mapping:
  from mathutils import Matrix
  C=Matrix(current[public_index]);N=Matrix(neutral[public_index])
  matrices.append(C @ N.inverted())
 predicted=[]
 for vi,v in enumerate(base):
  vh=Vector((v[0],v[1],v[2],1.0));acc=Vector((0.0,0.0,0.0,0.0))
  for ji,w in enumerate(weights[vi]):
   if w>1e-8:
    acc += (matrices[ji] @ vh)*float(w)
  predicted.append(acc)
 expected=frame["vertices"]
 delta=[(predicted[i].to_3d()-Vector(expected[i])).length for i in range(len(base))]
 results.append({"angle":frame["angle"],"rms":math.sqrt(sum(x*x for x in delta)/len(delta)),
 "max":max(delta),"median":sorted(delta)[len(delta)//2],"p99":sorted(delta)[int(.99*len(delta))]})
# Build Blender meshes with neutral and two action shape keys for inspection.
mesh=bpy.data.meshes.new("SOMA_DirectSkinning_Mesh")
mesh.from_pydata(base,[],d["faces"]);mesh.update()
obj=bpy.data.objects.new("SOMA_DirectSkinning_Verification",mesh);bpy.context.collection.objects.link(obj)
obj.shape_key_add(name="Basis")
for frame in d["frames"]:
 if frame["angle"]==0:continue
 key=obj.shape_key_add(name=f"LeftArm_{frame['angle']:+.2f}rad")
 for i,v in enumerate(frame["vertices"]):key.data[i].co=Vector(v)
 key.value=1.0
report={"method":"SOMA current transform @ inverse neutral transform; weighted per-vertex matrix blend",
"frames":results,"shape_keys":["Basis","LeftArm_-0.25rad","LeftArm_+0.25rad"],
"visual_acceptance":False,"production_approved":False,
"note":"Direct per-vertex reference reconstruction, not yet a deformable production armature."}
(root/"direct-skinning-blender-report.json").write_text(json.dumps(report,indent=2)+"\n")
bpy.ops.wm.save_as_mainfile(filepath=str(root/"direct-skinning-verification.blend"))
print(json.dumps(report,indent=2))
