"""Bounded outer forearm posture and speech accent, with half-frame regression."""
import bpy,json,math,hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
prior=json.loads(Path("preview/preflight/report.json").read_text())
assert source["diagnostic_pass"] and prior["diagnostic_pass"] and len(prior["samples"])==369
roles={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
names=tuple(n for ns in roles.values() for n in ns)
objects={n:bpy.data.objects[n] for n in names}
cross=[(a,b) for a in roles["Alex"] for b in roles["Emma"]]
own=[(ns[i],ns[0]) for ns in roles.values() for i in (1,2)]
pairs=cross+own
rigs={r:next(m.object for m in objects[r].modifiers if m.type=="ARMATURE") for r in roles}
oral={r:[bpy.data.objects[r+(".teeth_rigid" if r=="Alex" else ".teeth_contact_baked")],
         bpy.data.objects[r+".tongue_clearance_baked"]] for r in roles}
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "bones":{},"samples":[],"renders":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def geometry(o):
    evaluated=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        p=np.array([tuple(evaluated.matrix_world@v.co) for v in mesh.vertices])
        t=[tuple(x.vertices) for x in mesh.loop_triangles]
        ids=np.array([x.polygon_index for x in mesh.loop_triangles],dtype=np.int64)
        polygons=tuple(tuple(x.vertices) for x in mesh.polygons)
        assert len(p) and t and np.isfinite(p).all()
        key=(len(p),hashlib.sha256(repr(polygons).encode()).hexdigest())
        b=BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0)
        return p,ids,polygons,key,b,p.min(0),p.max(0)
    finally:
        evaluated.to_mesh_clear()
def contacts(a,b):
    if np.any(a[6]<b[5]) or np.any(b[6]<a[5]):
        return 0,set()
    hits=a[4].overlap(b[4])
    return len(hits),{(int(a[1][i]),int(b[1][j])) for i,j in hits}


def update(tick):
    f,half=divmod(tick,2)
    s.frame_set(f,subframe=.5*half);bpy.context.view_layer.update()
def points(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])
        assert len(p) and np.isfinite(p).all()
        return p
    finally:e.to_mesh_clear()
def expr(r):
    k=objects[r].data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {v.name:float(v.value) for v in k if v.name.startswith("!ex-")}
def dist(a,b):
    assert a.shape==b.shape
    return float(np.linalg.norm(a-b,axis=1).max())
def snapshot():
    gs={n:geometry(o) for n,o in objects.items()}
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    return gs,cs
update(2)
assert s.camera
right=s.camera.matrix_world.to_3x3().col[0].normalized()
toward=s.camera.matrix_world.to_3x3().col[2].normalized()
centers={r:Vector(tuple(points(objects[r]).mean(0))) for r in roles}
bones={}
for r,rig in rigs.items():
    other=next(x for x in roles if x!=r)
    side_sign=1 if (centers[r]-centers[other]).dot(right)>0 else -1
    upper=[rig.pose.bones["upperarm01."+side] for side in ("L","R")]
    # Locate outer arm in camera coordinates, not by assuming left/right staging.
    selected=max(upper,key=lambda b:side_sign*(rig.matrix_world@b.tail-centers[r]).dot(right))
    # MPFB splits the upper arm into multiple deform segments. Traverse only
    # same-side upper-arm segments and stop at the proximal forearm.
    side=selected.name.rsplit(".",1)[-1]
    queue=[(selected,[selected.name])]
    visited=set()
    candidates=[]
    audit=[]
    while queue:
        parent,path=queue.pop(0)
        assert parent.name not in visited,(r,parent.name,"repeated bone")
        visited.add(parent.name)
        for child in parent.children:
            stem,sep,suffix=child.name.lower().rpartition(".")
            kind=("upper" if stem.startswith("upperarm") else
                  "forearm" if stem.startswith(("lowerarm","forearm")) else "other")
            child_path=path+[child.name]
            same_side=bool(sep and suffix==side.lower())
            audit.append({"path":child_path,"kind":kind,"same_side":same_side,
                          "deform":bool(child.bone.use_deform)})
            if not same_side:continue
            if kind=="upper":
                queue.append((child,child_path))
            elif kind=="forearm":
                candidates.append((child,child_path))
    report["bones"][r]={"upper":selected.name,"children":[b.name for b in selected.children],
        "hierarchy_audit":audit,"candidate_forearms":[b.name for b,path in candidates]}
    save()
    assert len(candidates)==1,(r,report["bones"][r])
    bone,path=candidates[0]
    report["bones"][r]["selected_path"]=path
    save()
    assert bone.bone.use_deform and not bone.constraints,(r,bone.name)
    print("POSTURE_BONE_PATH",r,json.dumps(path),flush=True)
    bones[r]=bone
    report["bones"][r]["selected"]=bone.name
    report["bones"][r]["rotation_mode_before"]=bone.rotation_mode
save()
base={};topology={}
for tick in range(2,371):
    update(tick);gs,cs=snapshot()
    expected=prior["samples"][tick-2]
    assert expected["frame"]==tick/2 and cs==expected["contacts"],(tick,cs,expected)
    for n,g in gs.items():
        if tick==2:topology[n]=g[3]
        assert topology[n]==g[3]
    heads={r:rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix for r in roles}
    face={r:np.where(gs[r][0][:,2]>=heads[r].translation.z)[0] for r in roles}
    assert all(len(v)>100 for v in face.values())
    row={"contacts":cs,"body":{r:gs[r][0] for r in roles},"face":face,
        "head":{r:m.copy() for r,m in heads.items()},
        "oral":{r:[points(o) for o in oral[r]] for r in roles},
        "expr":{r:expr(r) for r in roles}}
    if tick%2==0:
        row["basis"]={r:bones[r].matrix_basis.copy() for r in roles}
        row["axis"]={}
        for r,b in bones.items():
            world=rigs[r].matrix_world@b.matrix
            direction=(rigs[r].matrix_world@b.tail-rigs[r].matrix_world@b.head).normalized()
            axis=direction.cross(toward)
            assert axis.length>.1,(r,"forearm aligned to camera")
            row["axis"][r]=(world.to_quaternion().inverted()@axis.normalized()).normalized()
    base[tick]=row
    if tick%120==0:print("POSTURE_BASELINE",tick/2,flush=True)
def pulse(f,a,b):
    return math.sin(math.pi*(f-a)/(b-a))**2 if a<f<b else 0.
for r,rig in rigs.items():
    update(2)
    assert rig.animation_data and rig.animation_data.action
    rig.animation_data.action=rig.animation_data.action.copy()
    bones[r].rotation_mode="QUATERNION"
    prev=None
    for f in range(1,186):
        update(f*2)
        bone=bones[r];bone.matrix_basis=base[f*2]["basis"][r]
        # Modest constant forward flex plus a small speech-window accent.
        env=pulse(f,7,82) if r=="Alex" else pulse(f,100,180)
        angle=4+3*env
        q=bone.rotation_quaternion@Quaternion(base[f*2]["axis"][r],math.radians(angle))
        if prev is not None and q.dot(prev)<0:q.negate()
        bone.rotation_quaternion=q;prev=q.copy()
        bone.keyframe_insert(data_path="rotation_quaternion",frame=f,group=bone.name)
maxima={k:0. for k in ("face_drift","head_matrix_drift","oral_drift","expression_drift")}
motion={r:0. for r in roles}
before={a+" vs "+b:0 for a,b in pairs};after=before.copy()
for tick in range(2,371):
    update(tick);gs,cs=snapshot();old=base[tick]
    assert all(gs[n][3]==topology[n] for n in names)
    for r in roles:
        p=gs[r][0];idx=old["face"][r]
        maxima["face_drift"]=max(maxima["face_drift"],dist(p[idx],old["body"][r][idx]))
        motion[r]=max(motion[r],dist(p,old["body"][r]))
        values=expr(r);assert values.keys()==old["expr"][r].keys()
        maxima["expression_drift"]=max(maxima["expression_drift"],*(abs(v-old["expr"][r][k]) for k,v in values.items()))
        mat=rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix
        maxima["head_matrix_drift"]=max(maxima["head_matrix_drift"],*(abs(mat[i][j]-old["head"][r][i][j]) for i in range(4) for j in range(4)))
        maxima["oral_drift"]=max(maxima["oral_drift"],*(dist(points(o),p) for o,p in zip(oral[r],old["oral"][r])))
    for k,v in cs.items():
        before[k]+=old["contacts"][k];after[k]+=v
    report["samples"].append({"frame":tick/2,"before":old["contacts"],"after":cs})
    if tick%60==0:save()
report["before_totals"]=before;report["after_totals"]=after
report["maxima"]=maxima;report["body_motion"]=motion
save()
print("POSTURE_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
assert len(report["samples"])==369
assert all(after[a+" vs "+b]==0 for a,b in cross),after
assert max(maxima.values())<1e-5,maxima
assert all(.001<v<.10 for v in motion.values()),motion
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
for f in (1,35,65,130,170,185):
    update(f*2);path=out/f"posture-{f:03d}.png"
    s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
    assert path.stat().st_size>0
    report["renders"].append(f);save()
update(26);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"posture-candidate.blend"))
report["limitations"]="Outer forearm only, 4-7 degrees based on camera-forward direction, not anatomical IK or measured naturalness. Half-frame sampled BVH only; own garment and hair contacts reported, no proof of absence of self-intersections. No new spine, leg or finger motion. Visual acceptance pending."
report["diagnostic_pass"]=True;save()
