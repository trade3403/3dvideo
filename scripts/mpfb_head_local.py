"""Convert world-baked oral candidates to head-bone-local coordinates.
Preserve the existing 185-frame evaluated world geometry before any new motion.
"""
import bpy,json
import numpy as np
from pathlib import Path
from mathutils import Matrix,Vector
s=bpy.context.scene;out=Path("output");out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"]
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def points(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.array([tuple(e.matrix_world@v.co) for v in e.data.vertices])
def expressions(o):
    k=o.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {v.name:float(v.value) for v in k if v.name.startswith("!ex-")}
def anchor(rig,bone):
    return rig.matrix_world@bone.matrix@Matrix.Translation((0,bone.length,0))
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,"production_rig":False,"objects":{}}
for role in ("Alex","Emma"):
    body=bpy.data.objects[role]
    rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    bones=[b for b in rig.pose.bones if b.name.lower() in ("head","head01")]
    assert len(bones)==1
    bone=bones[0]
    names=[role+".tongue_clearance_baked"]
    if role=="Emma":names.append("Emma.teeth_contact_baked")
    for name in names:
        ob=bpy.data.objects[name]
        assert ob.parent is None and not ob.modifiers and ob.data.users==1
        keys=ob.data.shape_keys.key_blocks
        assert len(keys)==185 and keys[0].name=="Basis"
        original={};local={};express={};matrices={}
        for f in range(1,186):
            update(f);p=points(ob)
            assert np.isfinite(p).all() and len(p)==len(ob.data.vertices)
            a=anchor(rig,bone)
            matrices[f]=a.copy()
            original[f]=p
            local[f]=[a.inverted()@Vector(v) for v in p]
            express[f]=expressions(body)
        # Bone parenting uses the bone-tail transform in Blender. Verify
        # the actual matrix after binding; never assume a silent offset.
        update(1)
        ob.parent=rig;ob.parent_type="BONE";ob.parent_bone=bone.name
        ob.matrix_parent_inverse=Matrix.Identity(4);ob.matrix_basis=Matrix.Identity(4)
        bpy.context.view_layer.update()
        actual=ob.matrix_world.copy()
        bind=matrices[1].inverted()@actual
        assert max(abs(bind[i][j]-float(i==j)) for i in range(4) for j in range(4))<1e-5
        for f in range(1,186):
            key=keys[0] if f==1 else keys[f"Frame_{f:04d}"]
            for v,p in zip(key.data,local[f]):v.co=p
        err=drift=matrix_err=0.
        for f in range(1,186):
            update(f);p=points(ob)
            assert p.shape==original[f].shape and np.isfinite(p).all()
            err=max(err,float(np.linalg.norm(p-original[f],axis=1).max()))
            delta=matrices[f].inverted()@ob.matrix_world
            matrix_err=max(matrix_err,max(abs(delta[i][j]-float(i==j)) for i in range(4) for j in range(4)))
            values=expressions(body);drift=max(drift,max(abs(values[k]-v) for k,v in express[f].items()))
        report["objects"][name]={"head_bone":bone.name,"max_world_error":err,"max_parent_matrix_error":matrix_err,"source_expression_drift":drift}
        assert err<1e-5 and matrix_err<1e-5 and drift<1e-5,report["objects"][name]
# Test actual attachment response to a temporary head rotation, then restore.
from mathutils import Quaternion
for role in ("Alex","Emma"):
    body=bpy.data.objects[role];rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    bone=next(b for b in rig.pose.bones if b.name.lower() in ("head","head01"))
    update(23 if role=="Alex" else 129)
    assert not bone.constraints
    before=bone.matrix_basis.copy();mode=bone.rotation_mode
    obs=[bpy.data.objects[n] for n in report["objects"] if n.startswith(role+".")]
    old_anchor=anchor(rig,bone);old={o.name:points(o) for o in obs}
    try:
        bone.rotation_mode="QUATERNION";bone.matrix_basis=before
        bone.rotation_quaternion=bone.rotation_quaternion@Quaternion((1,0,0),.0872664626)
        bpy.context.view_layer.update()
        transform=anchor(rig,bone)@old_anchor.inverted()
        for o in obs:
            expected=np.array([tuple(transform@Vector(v)) for v in old[o.name]])
            actual=points(o)
            err=float(np.linalg.norm(actual-expected,axis=1).max())
            motion=float(np.linalg.norm(actual-old[o.name],axis=1).max())
            report["objects"][o.name].update({"head_stress_error":err,"head_stress_motion":motion})
            assert err<1e-5 and motion>.0001
    finally:
        bone.rotation_mode=mode;bone.matrix_basis=before;bpy.context.view_layer.update()
    for o in obs:
        assert float(np.linalg.norm(points(o)-old[o.name],axis=1).max())<1e-5
report["diagnostic_pass"]=True
report["limitations"]="Only existing integer-frame tongue and Emma tooth bakes migrated. Temporary 5 degree head stress checks attachment following, not body/face/teeth collision or production rig. No new head action."
(out/"report.json").write_text(json.dumps(report,indent=2))
print("HEAD_LOCAL_SUMMARY",json.dumps(report))
update(13);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str((out/"head-local.blend").resolve()))
