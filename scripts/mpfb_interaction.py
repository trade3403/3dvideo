"""Bounded listener-oriented head yaw layered over the accepted forearm candidate."""
import bpy,json,math,hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"] and len(source["samples"])==369
roles={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
names=tuple(n for ns in roles.values() for n in ns)
objects={n:bpy.data.objects[n] for n in names}
rigs={r:next(m.object for m in objects[r].modifiers if m.type=="ARMATURE") for r in roles}
heads={r:rig.pose.bones["head"] for r,rig in rigs.items()}
assert all(b.rotation_mode=="QUATERNION" and not b.constraints for b in heads.values())
oral={r:[bpy.data.objects[r+(".teeth_rigid" if r=="Alex" else ".teeth_contact_baked")],
         bpy.data.objects[r+".tongue_clearance_baked"]] for r in roles}
cross=[(a,b) for a in roles["Alex"] for b in roles["Emma"]]
own=[(ns[i],ns[0]) for ns in roles.values() for i in (1,2)]
pairs=cross+own
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "samples":[],"renders":[]}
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
def expr(r):
    keys=objects[r].data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {k.name:float(k.value) for k in keys if k.name.startswith("!ex-")}
def anchor(r):
    return rigs[r].matrix_world@heads[r].matrix
def arm_matrices(r):
    return {b.name:(rigs[r].matrix_world@b.matrix).copy() for b in rigs[r].pose.bones
            if b.name.lower().startswith(("upperarm","lowerarm","forearm","wrist","hand"))}
def snapshot():
    gs={n:geometry(o) for n,o in objects.items()}
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    og={r:[geometry(o) for o in oral[r]] for r in roles}
    oc={r:[contacts(gs[r],og[r][0])[0],contacts(og[r][0],og[r][1])[0],
           contacts(gs[r],og[r][1])[0]] for r in roles}
    return gs,cs,og,oc
update(2)
assert s.camera
# Use the original camera-facing staging to define the inward yaw sign.
front=s.camera.matrix_world.to_3x3().col[2].copy();front.z=0
assert front.length>.1;front.normalize()
centers={r:anchor(r).translation.copy() for r in roles}
sign={}
for r in roles:
    other=next(x for x in roles if x!=r)
    direction=centers[other]-centers[r];direction.z=0
    assert direction.length>.1;direction.normalize()
    turn=front.cross(direction).z
    assert abs(turn)>.1,(r,turn)
    sign[r]=1 if turn>0 else -1
assert sign["Alex"]==-sign["Emma"]
report["yaw_sign"]=sign;save()
base={};topology={}
for tick in range(2,371):
    update(tick);gs,cs,og,oc=snapshot()
    expected=source["samples"][tick-2]
    assert expected["frame"]==tick/2 and cs==expected["after"],(tick,cs,expected)
    for n,g in gs.items():
        if tick==2:topology[n]=g[3]
        assert topology[n]==g[3]
    row={"contacts":cs,"oral_counts":oc,"anchors":{r:anchor(r).copy() for r in roles},
         "oral":{r:[(g[0],g[3]) for g in og[r]] for r in roles},
         "expr":{r:expr(r) for r in roles},"arms":{r:arm_matrices(r) for r in roles}}
    if tick%2==0:row["q"]={r:heads[r].rotation_quaternion.copy() for r in roles}
    base[tick]=row
    if tick%120==0:print("INTERACTION_BASELINE",tick/2,flush=True)
def pulse(f,a,b):
    return math.sin(math.pi*(f-a)/(b-a))**2 if a<f<b else 0.
# Keep the source actions untouched; every trial starts from a fresh copy
# and the same original per-frame head quaternion, never a previous trial.
original_actions={}
for r,rig in rigs.items():
    assert rig.animation_data and rig.animation_data.action
    original_actions[r]=rig.animation_data.action
def evaluate_trial(scales):
    report["samples"]=[]
    report["active_scales"]=scales.copy()
    for r,rig in rigs.items():
        update(2)
        rig.animation_data.action=original_actions[r].copy()
        prev=None
        for f in range(1,186):
            update(f*2)
            # Stronger orientation during the partner's speaking interval.
            listening=pulse(f,100,180) if r=="Alex" else pulse(f,7,82)
            angle=sign[r]*scales[r]*(2+6*listening)
            world=base[f*2]["anchors"][r]
            axis=(world.to_quaternion().inverted()@Vector((0,0,1))).normalized()
            q=base[f*2]["q"][r]@Quaternion(axis,math.radians(angle))
            if prev is not None and q.dot(prev)<0:q.negate()
            heads[r].rotation_quaternion=q;prev=q.copy()
            heads[r].keyframe_insert(data_path="rotation_quaternion",frame=f,group=heads[r].name)
    maxima={"expression_drift":0.,"oral_follow_error":0.,"arm_matrix_drift":0.}
    yaw={r:0. for r in roles}
    before={a+" vs "+b:0 for a,b in pairs};after=before.copy()
    old_oral={r:np.zeros((369,3),dtype=np.int64) for r in roles}
    new_oral={r:np.zeros((369,3),dtype=np.int64) for r in roles}
    for tick in range(2,371):
        update(tick);gs,cs,og,oc=snapshot();old=base[tick]
        assert all(gs[n][3]==topology[n] for n in names)
        for r in roles:
            values=expr(r);assert values.keys()==old["expr"][r].keys()
            maxima["expression_drift"]=max(maxima["expression_drift"],*(abs(v-old["expr"][r][k]) for k,v in values.items()))
            now=anchor(r);prior=old["anchors"][r];delta=now@prior.inverted()
            yaw[r]=max(yaw[r],math.degrees(now.to_quaternion().rotation_difference(prior.to_quaternion()).angle))
            matrix=np.array(delta,dtype=np.float64)
            for g,(p,key) in zip(og[r],old["oral"][r]):
                assert g[3]==key and g[0].shape==p.shape
                predicted=p@matrix[:3,:3].T+matrix[:3,3]
                maxima["oral_follow_error"]=max(maxima["oral_follow_error"],float(np.linalg.norm(g[0]-predicted,axis=1).max()))
            arms=arm_matrices(r);assert arms.keys()==old["arms"][r].keys()
            maxima["arm_matrix_drift"]=max(maxima["arm_matrix_drift"],*(abs(m[i][j]-old["arms"][r][k][i][j]) for k,m in arms.items() for i in range(4) for j in range(4)))
            old_oral[r][tick-2]=old["oral_counts"][r];new_oral[r][tick-2]=oc[r]
        for k,v in cs.items():
            before[k]+=old["contacts"][k];after[k]+=v
        report["samples"].append({"frame":tick/2,"before":old["contacts"],"after":cs,
                                  "oral_before":old["oral_counts"],"oral_after":oc})
        if tick%60==0:save()
    report["before_totals"]=before;report["after_totals"]=after
    report["maxima"]=maxima;report["max_head_rotation_degrees"]=yaw
    report["oral"]={r:{"before_total":old_oral[r].sum(0).tolist(),
                       "after_total":new_oral[r].sum(0).tolist(),
                       "before_peak":old_oral[r].max(0).tolist(),
                       "after_peak":new_oral[r].max(0).tolist(),
                       "samples_increased":int(np.any(new_oral[r]>old_oral[r],axis=1).sum())}
                    for r in roles}
    save()
    print("INTERACTION_RESULT",json.dumps({k:v for k,v in report.items() if k not in ("samples","trials")}),flush=True)
    assert len(report["samples"])==369
    checks={
        "cross_zero":all(after[a+" vs "+b]==0 for a,b in cross),
        "protected_geometry":max(maxima.values())<1e-5,
        "head_motion":all(1<v<8.1 for v in yaw.values()),
        "oral_non_regression":all(bool(np.all(new_oral[r].sum(0)<=old_oral[r].sum(0)) and np.all(new_oral[r].max(0)<=old_oral[r].max(0))) for r in roles)
    }
    return checks
report["trials"]=[]
selected=None
# Emma's original 8-degree envelope passed the oral checks. Preserve it
# while testing smaller Alex envelopes, from highest to lowest.
for scale in (.875,.75,.625,.5,.375,.25):
    scales={"Alex":scale,"Emma":1.0}
    checks=evaluate_trial(scales)
    summary={"scales":scales,"checks":checks,
             "maxima":report["maxima"].copy(),
             "head_rotation":report["max_head_rotation_degrees"].copy(),
             "oral":report["oral"],"after_totals":report["after_totals"].copy()}
    report["trials"].append(summary);save()
    print("INTERACTION_TRIAL",json.dumps(summary),flush=True)
    if all(checks.values()):
        selected=scales.copy()
        break
    # Remove unused trial actions after restoring originals; keep all
    # original source actions and the accepted candidate intact.
    for r,rig in rigs.items():
        rejected=rig.animation_data.action
        rig.animation_data.action=original_actions[r]
        if rejected.users==0:bpy.data.actions.remove(rejected)
assert selected is not None,"No tested nonzero Alex yaw satisfied all original gates"
report["selected_scales"]=selected
save()
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
for f in (1,35,65,130,170,185):
    update(f*2);path=out/f"interaction-{f:03d}.png"
    s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
    assert path.stat().st_size>0
    report["renders"].append(f);save()
update(26);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"interaction-candidate.blend"))
report["limitations"]="Camera-relative bounded head yaw with descending Alex amplitude trials; not calibrated mutual gaze, eye tracking or naturalness. 369 sample BVH overlap, not signed penetration/continuous collision. Own hair/clothes counts reported, oral aggregate and peak non-regression required, individual samples may vary. Visual and audio acceptance pending."
report["diagnostic_pass"]=True;save()
