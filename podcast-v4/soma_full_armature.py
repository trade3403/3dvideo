import bpy, json, numpy as np
from pathlib import Path
from mathutils import Matrix, Vector
out=Path("full-armature");out.mkdir(exist_ok=True)
d=json.loads(Path("full-transform-export/full-transforms.json").read_text())
names=d["names"]; parents=d["parents"]; frames=d["frames"]
weights=np.array(d["weights"]); bind=np.array(frames[0]["bind"])
assert len(names)==110 and len(set(names))==110 and parents[0]==0
assert all(0<=p<i for i,p in enumerate(parents) if i)
assert len(frames)==21 and all(np.allclose(f["bind"],bind,atol=1e-7,rtol=0) for f in frames)
assert np.max(abs(weights.sum(1)-1))<1e-5
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh=bpy.data.meshes.new("SOMA");mesh.from_pydata(frames[0]["rest"],[],d["faces"]);mesh.update()
obj=bpy.data.objects.new("SOMA",mesh);bpy.context.collection.objects.link(obj)
arm=bpy.data.armatures.new("SOMA full");rig=bpy.data.objects.new("SOMA full",arm);bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig
rig.select_set(True);bpy.ops.object.mode_set(mode="EDIT")
for i,name in enumerate(names):
    b=arm.edit_bones.new(name)
    b.head=(0,0,0);b.tail=(0,.025,0)
    b.matrix=Matrix(bind[i].tolist())
    if i:
        b.parent=arm.edit_bones[names[parents[i]]];b.use_connect=False
bpy.ops.object.mode_set(mode="OBJECT")
assert len(arm.bones)==110 and sum(b.parent is not None for b in arm.bones)==109
for i,name in enumerate(names):
    vg=obj.vertex_groups.new(name=name)
    for v in np.flatnonzero(weights[:,i]>0):
        vg.add([int(v)],float(weights[v,i]),"REPLACE")
mod=obj.modifiers.new("Native linear skinning","ARMATURE");mod.object=rig;mod.use_deform_preserve_volume=False
obj.shape_key_add(name="Basis")
for f in frames:
    key=obj.shape_key_add(name="Corrective_%02d"%f["frame"])
    key.data.foreach_set("co",np.asarray(f["rest"],dtype=np.float32).ravel())
    for t in range(1,22):
        key.value=float(t==f["frame"]);key.keyframe_insert(data_path="value",frame=t)
for f in frames:
    t=f["frame"];world=np.array(f["world"]);delta=world@np.linalg.inv(bind)
    desired=[Matrix(delta[i].tolist())@arm.bones[n].matrix_local for i,n in enumerate(names)]
    for i,n in enumerate(names):
        pb=rig.pose.bones[n];pb.rotation_mode="QUATERNION"
        kw=dict(parent_matrix=desired[parents[i]],parent_matrix_local=pb.parent.bone.matrix_local) if i else {}
        pb.matrix_basis=pb.bone.convert_local_to_pose(desired[i],pb.bone.matrix_local,invert=True,**kw)
        for prop in ("location","rotation_quaternion","scale"):
            pb.keyframe_insert(data_path=prop,frame=t)
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=21;scene.render.fps=30
scene.frame_set(11)
path=out/"soma-full-armature.blend";bpy.ops.wm.save_as_mainfile(filepath=str(path.resolve()))
bpy.ops.wm.open_mainfile(filepath=str(path.resolve()))
obj=bpy.data.objects["SOMA"];rig=bpy.data.objects["SOMA full"];scene=bpy.context.scene
assert len(rig.data.bones)==110
for i,n in enumerate(names):
    b=rig.data.bones[n];assert (b.parent.name if b.parent else None)==(names[parents[i]] if i else None)
metrics=[]
for f in frames:
    scene.frame_set(f["frame"]);bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    actual=np.empty(len(m.vertices)*3,dtype=np.float32);m.vertices.foreach_get("co",actual);ev.to_mesh_clear()
    actual=actual.reshape(-1,3)
    rest=np.array(f["rest"]);hom=np.c_[rest,np.ones(len(rest))]
    delta=np.array(f["world"])@np.linalg.inv(bind)
    expected=np.einsum("vj,jab,vb->va",weights,delta,hom,optimize=True)[:,:3]
    e=np.linalg.norm(actual-np.array(f["vertices"]),axis=1)
    metrics.append(dict(frame=f["frame"],rms=float(np.sqrt(np.mean(e**2))),p99=float(np.quantile(e,.99)),maximum=float(e.max()),reference_max=float(np.linalg.norm(actual-expected,axis=1).max())))
(out/"audit.json").write_text(json.dumps(dict(bones=110,parent_links=109,frames=metrics,visual_acceptance=False),indent=2))
print(metrics)
assert all(m["rms"]<=.001 and m["p99"]<=.005 and m["maximum"]<=.02 and m["reference_max"]<=1e-4 for m in metrics)
