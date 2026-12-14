"""Four bounded outer forearm accents in the accepted trio spatial diagnostic.
No render permission; preserve all facial geometry and the unresolved oral gate.
"""
import bpy,json,hashlib,math,re,itertools
import numpy as np
from pathlib import Path
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
spatial=json.loads(Path("spatial/report.json").read_text())
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
assert spatial["diagnostic_pass"] and spatial["candidate_saved"] and spatial["human_dialogue_integrated"]
assert all(spatial[k] for k in ("cross_actor_gate_pass","robot_nonattachment_gate_pass","environment_gate_pass","camera_gate_pass"))
assert not spatial["ready_for_render"] and not spatial["human_inter_island_gate_pass"] and not spatial["oral_gate_waived"]
assert sha(bpy.data.filepath)==sha("spatial/trio-spatial-diagnostic.blend")==spatial["blend_sha256"]
assert sha("previous/story30-clearance-candidate.blend")==source["candidate_blend_sha256"]==spatial["source_human_blend_sha256"]
assert sha("story/timeline.json")==source["source_timeline_sha256"]==spatial["timeline_sha256"]
assert sha("story/dialogue.wav")==source["source_audio_sha256"]==spatial["audio_sha256"]
assert len(spatial["samples"])==1439
timeline=json.loads(Path("story/timeline.json").read_text())
assert source["diagnostic_pass"] and source["oral_gate_pass"] and source["cross_gate_pass"]
assert len(source["samples"])==1439 and timeline["frames"]==720 and len(timeline["lines"])==6
roles=("Alex","Emma")
bodies={r:bpy.data.objects[r] for r in roles}
rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
teeth={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
tongue={r:bpy.data.objects[r+".story_tongue"] for r in roles}
names={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
cross=[(a,b) for a in names["Alex"] for b in names["Emma"]]
own=[(ns[i],ns[0]) for ns in names.values() for i in (1,2)]
pairs=cross+own
visible={r:[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(r)] for r in roles}
assert sum(map(len,visible.values()))==16
assert all(sorted(o.name for o in visible[r])==spatial["human_mesh_names"][r] for r in roles)
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert source["historical_oral_peak_limits"]==limits
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,
        "phoneme_sync_verified":False,"bones":{},"samples":[],"human_inter_island_gate_pass":False,"oral_gate_waived":False,"source_spatial_sha256":spatial["blend_sha256"],"timeline_sha256":spatial["timeline_sha256"],"audio_sha256":spatial["audio_sha256"]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def geometry(o,groupids=None):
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
        # Read weights from the same evaluated mesh as the world-space vertices.
        # Modifiers can change vertex count and ordering relative to o.data.
        mask=None
        if groupids is not None:
            mask=np.array([any(g.group in groupids and g.weight>1e-8 for g in v.groups)
                           for v in mesh.vertices],dtype=bool)
            assert len(mask)==len(p) and mask.sum()>20 and (~mask).sum()>100,(o.name,len(p),int(mask.sum()))
        return p,ids,polygons,key,b,p.min(0),p.max(0),t,mask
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



def expr():
    dg=bpy.context.evaluated_depsgraph_get()
    return {r:{k.name:float(k.value) for k in bodies[r].data.shape_keys.evaluated_get(dg).key_blocks
               if k.name.startswith("!ex-") or k.name=="Corrective_mouthClose_jaw"} for r in roles}
def signature(g):
    return hashlib.sha256(g[0].tobytes()).hexdigest()


update(2)
right=s.camera.matrix_world.to_3x3().col[0].normalized()
toward=s.camera.matrix_world.to_3x3().col[2].normalized()
B0=np.array([tuple(s.camera.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
centers={r:Vector(tuple(geometry(bodies[r])[0].mean(0))) for r in roles}
bones={};rest={};axes={};masks={};affected_groups={};body_topology={}
for r,rig in rigs.items():
    other=next(x for x in roles if x!=r)
    sign=1 if (centers[r]-centers[other]).dot(right)>0 else -1
    upper=max([rig.pose.bones["upperarm01."+side] for side in ("L","R")],
              key=lambda b:sign*(rig.matrix_world@b.tail-centers[r]).dot(right))
    side=upper.name.rsplit(".",1)[-1]
    assert side=={"Alex":"R","Emma":"L"}[r],(r,side)
    queue=[(upper,[upper.name])];candidates=[]
    while queue:
        parent,path=queue.pop(0)
        for child in parent.children:
            stem,_,suffix=child.name.lower().rpartition(".")
            if suffix!=side.lower():continue
            if stem.startswith("upperarm"):queue.append((child,path+[child.name]))
            elif stem.startswith(("lowerarm","forearm")):candidates.append((child,path+[child.name]))
    assert len(candidates)==1,(r,candidates)
    bone,path=candidates[0];assert bone.bone.use_deform and not bone.constraints
    assert bone.name=="lowerarm01."+side
    bones[r]=bone;rest[r]=bone.matrix_basis.copy()
    world=rig.matrix_world@bone.matrix
    direction=(rig.matrix_world@bone.tail-rig.matrix_world@bone.head).normalized()
    axis=direction.cross(toward);assert axis.length>.1
    axes[r]=(world.to_quaternion().inverted()@axis.normalized()).normalized()
    affected={bone.name}|{b.name for b in bone.children_recursive}
    groupids={g.index for g in bodies[r].vertex_groups if g.name in affected}
    assert groupids,(r,affected)
    affected_groups[r]=groupids
    raw_mask=np.array([any(g.group in groupids and g.weight>1e-8 for g in v.groups)
                       for v in bodies[r].data.vertices],dtype=bool)
    assert raw_mask.any() and not raw_mask.all()
    evaluated=geometry(bodies[r],groupids)
    masks[r]=evaluated[8];body_topology[r]=evaluated[3]
    report["bones"][r]={"path":path,"axis":list(axes[r]),
                        "source_vertices":len(raw_mask),"source_affected_vertices":int(raw_mask.sum()),
                        "evaluated_vertices":len(masks[r]),"affected_vertices":int(masks[r].sum()),
                        "protected_vertices":int((~masks[r]).sum()),
                        "affected_groups":sorted(affected),"mask_source":"evaluated_mesh"}
    print("STORY_GESTURE_MASK",r,json.dumps(report["bones"][r]),flush=True)
save()
# Preserve oral, face attachments and hair exactly; only the body and clothing
# may move in this experiment. Capture the original body positions per sample.
def sample():
    gs={n:geometry(bpy.data.objects[n],affected_groups.get(n)) for ns in names.values() for n in ns}
    for r in roles:
        assert gs[r][3]==body_topology[r],(r,"evaluated topology changed")
        assert np.array_equal(gs[r][8],masks[r]),(r,"evaluated weight mask changed")
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    oc={};protected={}
    for r in roles:
        t=geometry(teeth[r]);u=geometry(tongue[r])
        oc[r]=[contacts(gs[r],t)[0],contacts(t,u)[0],contacts(gs[r],u)[0]]
        for o in visible[r]:
            if o.name not in (r,names[r][2]):
                g=gs.get(o.name)
                if g is None:g=geometry(o)
                protected[o.name]=signature(g)
    heads={r:np.array(rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix) for r in roles}
    return gs,cs,oc,protected,expr(),heads
base={};topology={}
robot_names=sorted(o.name for o in s.objects if o.type=="MESH" and o.name.startswith("Robot."));assert len(robot_names)==27
env_names=("Trio.StudioFloor","Trio.StudioBackdrop")
robot_baseline={};camera_baseline={}
def matrix(o):return np.array(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world)
def robot_state():
    return {n:{"matrix":matrix(bpy.data.objects[n]).tolist(),"hidden":bool(bpy.data.objects[n].hide_render)} for n in robot_names}
def camera_state():
    return {n:{"matrix":matrix(bpy.data.objects[n]).tolist(),"scale":float(bpy.data.objects[n].data.ortho_scale)} for n in ("Layout.TrioWide","Layout.PipSolo","Layout.AlexSolo","Layout.EmmaSolo")}
env_hash={n:signature(geometry(bpy.data.objects[n])) for n in env_names}
for tick in range(2,1441):
    update(tick);gs,cs,oc,protected,ex,heads=sample()
    for n,g in gs.items():
        if tick==2:topology[n]=g[3]
        assert topology[n]==g[3],(tick,n,"baseline topology changed")
    expected=source["samples"][tick-2]
    assert expected["frame"]==tick/2 and cs==expected["contacts"] and oc==expected["oral_after"]
    assert s.camera.name==spatial["samples"][tick-2]["camera"]
    for r in roles:assert len(gs[r][0])==len(masks[r]),(tick,r,len(gs[r][0]),len(masks[r]))
    base[tick]={"contacts":cs,"oral":oc,"protected":protected,"expressions":ex,"heads":heads,
                "body":{r:gs[r][0] for r in roles},"camera":s.camera.name}
    robot_baseline[tick]=robot_state();camera_baseline[tick]=camera_state()
    if tick%240==0:print("TRIO_GESTURE_BASELINE",tick/2,flush=True)
# One modest sin-squared accent per speaking turn, zero at both boundaries.
# Use the previously tested camera-forward bending axis, no root/head motion.
amplitudes=[2.5,2.0,0.0,3.0,2.5,0.0]
assert [x["role"] for x in timeline["lines"]]==["Alex","Emma","Pip"]*2
report["speech_accents"]=[{"role":x["role"],"start":x["start"],"end":x["end"],"degrees":a} for x,a in zip(timeline["lines"],amplitudes) if a]
def angle(r,f):
    for line,a in zip(timeline["lines"],amplitudes):
        lo,hi=line["start"],line["end"]
        if line["role"]==r and lo<f<hi:
            return a*math.sin(math.pi*(f-lo)/(hi-lo))**2
    return 0.
prefs=bpy.context.preferences.edit;interp=prefs.keyframe_new_interpolation_type
prefs.keyframe_new_interpolation_type="LINEAR"
try:
    update(2)
    for r,rig in rigs.items():
        assert not rig.animation_data or rig.animation_data.action is None
        b=bones[r];b.rotation_mode="QUATERNION";b.matrix_basis=rest[r]
        q0=b.rotation_quaternion.copy();previous=None
        for f in range(1,721):
            q=q0@Quaternion(axes[r],math.radians(angle(r,f)))
            if previous is not None and q.dot(previous)<0:q.negate()
            b.rotation_quaternion=q;previous=q.copy()
            b.keyframe_insert("rotation_quaternion",frame=f,group=b.name)
finally:prefs.keyframe_new_interpolation_type=interp
# Recheck the entire three-actor surface and camera envelope, not only
# the original two-human gesture gates. Use lazy BVHs for broad-phase rejects.
def surface(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        t=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(t) and np.isfinite(p).all()
        return [p,t,p.min(0),p.max(0),None]
    finally:ev.to_mesh_clear()
def tree(g):
    if g[4] is None:g[4]=BVHTree.FromPolygons([Vector(v) for v in g[0]],g[1].tolist(),all_triangles=True,epsilon=0.)
    return g[4]
def hits(a,b):
    if np.any(a[3]<b[2]) or np.any(b[3]<a[2]):return 0
    return len(tree(a).overlap(tree(b)))
def ndc(p,cam):
    if cam.data.type=="ORTHO" and abs(cam.data.shift_x)<1e-12 and abs(cam.data.shift_y)<1e-12:
        B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        q=(p-np.array(cam.matrix_world.translation))@B.T
        w=float(cam.data.ortho_scale)
        xy=np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16)))
        ref=world_to_camera_view(s,cam,Vector(p[0]))
        if abs(ref.x-xy[0,0])<1e-5 and abs(ref.y-xy[0,1])<1e-5:
            assert (-q[:,2]>cam.data.clip_start).all() and (-q[:,2]<cam.data.clip_end).all()
            return xy
    q=np.array([tuple(world_to_camera_view(s,cam,Vector(v))) for v in p])
    assert (q[:,2]>cam.data.clip_start).all() and (q[:,2]<cam.data.clip_end).all()
    return q[:,:2]
def margin(q):return float(min(q.min(),1-q.max()))
def outside(q):return bool(q[:,0].min()>1 or q[:,0].max()<0 or q[:,1].min()>1 or q[:,1].max()<0)
def xyz(g):return [g[0],np.array(g[7],dtype=np.int64),g[5],g[6],g[4]]
def check(tick):
    update(tick);gs,cs,oc,protected,ex,heads=sample();old=base[tick];sp=spatial["samples"][tick-2]
    cue=timeline["cues"][tick//2-1]
    assert s.camera.name==old["camera"]==sp["camera"]==cue["camera"]
    assert oc==old["oral"]==sp["oral"] and ex==old["expressions"] and protected==old["protected"],(tick,"protected geometry/expression drift")
    assert robot_state()==robot_baseline[tick] and camera_state()==camera_baseline[tick],(tick,"robot or camera drift")
    assert all(signature(geometry(bpy.data.objects[n]))==env_hash[n] for n in env_names)
    assert all(gs[n][3]==topology[n] for n in gs)
    assert all(cs[a+" vs "+b]==0 for a,b in cross)
    motion={};non_target=0.;head_error=0.
    for r in roles:
        assert all(a<=b for a,b in zip(oc[r],limits[r]))
        d=np.linalg.norm(gs[r][0]-old["body"][r],axis=1)
        motion[r]=float(d.max())
        non_target=max(non_target,float(d[~masks[r]].max()))
        head_error=max(head_error,float(np.abs(heads[r]-old["heads"][r]).max()))
    assert non_target<1e-5 and head_error<1e-5
    # Keep both non-speaking humans at their baseline body pose outside
    # the authored integer-key interval (half-frames use interpolated keys).
    for r in roles:
        if angle(r,tick//2)==0 and angle(r,min(720,(tick+1)//2))==0:
            assert motion[r]<1e-5,(tick,r,"idle body drift")
    groups={r:{o.name:xyz(gs[o.name]) if o.name in gs else surface(o) for o in visible[r]} for r in roles}
    active=[n for n in robot_names if not bpy.data.objects[n].hide_render]
    assert len(active)==25 and [n for n in active if n.startswith("Robot.Mouth.")]==["Robot.Mouth."+cue["robot_state"]]
    groups["Pip"]={n:surface(bpy.data.objects[n]) for n in active}
    expected=set(sum([list(g) for g in groups.values()],[]))|set(env_names)
    assert expected=={o.name for o in s.objects if o.type=="MESH" and not o.hide_render}
    cross_count=0;checks=0
    for a,b in itertools.combinations(groups,2):
        for x in groups[a].values():
            for y in groups[b].values():checks+=1;cross_count+=hits(x,y)
    env=[surface(bpy.data.objects[n]) for n in env_names]
    environment=sum(hits(g,e) for x in groups.values() for g in x.values() for e in env)
    floor_top=float(env[0][3][2])
    floor_gap=min(float(g[2][2])-floor_top for x in groups.values() for g in x.values())
    hp=np.concatenate([g[0] for r in roles for g in groups[r].values()])
    rp=np.concatenate([g[0] for g in groups["Pip"].values()])
    wide=bpy.data.objects["Layout.TrioWide"];solo=bpy.data.objects["Layout.PipSolo"]
    wm=margin(ndc(np.concatenate([hp,rp]),wide));sm=margin(ndc(rp,solo))
    human_intrusion=float(ndc(hp,solo)[:,0].max())
    close=None
    if s.camera.name in ("Layout.AlexSolo","Layout.EmmaSolo"):
        r="Alex" if s.camera.name=="Layout.AlexSolo" else "Emma"
        mouth=np.concatenate([groups[r][r+suffix][0] for suffix in (".story_teeth_rigid",".story_tongue")])
        close={"role":r,"mouth_margin":margin(ndc(mouth,s.camera)),"pip_outside":outside(ndc(rp,s.camera))}
    assert checks==464
    return {"frame":tick/2,"camera":s.camera.name,"contacts":cs,"oral":oc,"motion":motion,"non_target_drift":non_target,"head_matrix_drift":head_error,
      "cross_pair_checks":checks,"cross_triangle_pairs":cross_count,"environment_triangle_pairs":environment,"floor_gap":floor_gap,
      "wide_margin":wm,"pip_margin":sm,"pip_human_max_x":human_intrusion,"human_closeup":close,
      "angles":{r:angle(r,tick/2) for r in roles}}
for tick in range(2,1441):
    report["samples"].append(check(tick))
    if tick%120==0:save();print("TRIO_GESTURE_PROGRESS",tick/2,flush=True)
rows=report["samples"];assert len(rows)==1439
before={k:sum(base[t]["contacts"][k] for t in base) for k in base[2]["contacts"]}
after={k:sum(x["contacts"][k] for x in rows) for k in before}
before_peak={k:max(base[t]["contacts"][k] for t in base) for k in before}
after_peak={k:max(x["contacts"][k] for x in rows) for k in before}
report.update({"sample_count":len(rows),"body_motion":{r:max(x["motion"][r] for x in rows) for r in roles},
 "non_target_drift":max(x["non_target_drift"] for x in rows),"head_matrix_drift":max(x["head_matrix_drift"] for x in rows),
 "contact_totals_before":before,"contact_totals_after":after,"contact_peaks_before":before_peak,"contact_peaks_after":after_peak,
 "cross_pair_checks":sum(x["cross_pair_checks"] for x in rows),"cross_actor_gate_pass":all(x["cross_triangle_pairs"]==0 for x in rows),
 "environment_gate_pass":all(x["environment_triangle_pairs"]==0 and x["floor_gap"]>=-1e-6*spatial["placement"]["human_height"] for x in rows),
 "camera_gate_pass":all(x["wide_margin"]>.035 and x["pip_margin"]>.035 and x["pip_human_max_x"]<-.01 and (x["human_closeup"] is None or (x["human_closeup"]["mouth_margin"]>.035 and x["human_closeup"]["pip_outside"])) for x in rows),
 "own_contact_gate_pass":all(after[k]<=before[k] and after_peak[k]<=before_peak[k] for k in before),
 "protected_scene_checks":1439,"evaluated_weight_mask_checks":2878,"robot_matrix_visibility_checks":1439,"camera_transform_checks":1439})
report["motion_gate_pass"]=all(.001<v<.06 for v in report["body_motion"].values())
report["diagnostic_pass"]=True
report["limitations"]="Four small external forearm accents only. No head/root/leg motion, no full self-collision or continuous collision. Robot matrices and visibility preserved; source mechanical gate not rerun independently. Human oral historical counts unchanged; inter-island gate remains false. No render, phoneme or listening acceptance."
report["candidate_saved"]=False;report["reload_checks"]=[]
save()
if all(report[k] for k in ("cross_actor_gate_pass","environment_gate_pass","camera_gate_pass","own_contact_gate_pass","motion_gate_pass")):
    update(2)
    blend=out/"trio-gesture-diagnostic.blend";bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
    visible={r:[bpy.data.objects[n] for n in spatial["human_mesh_names"][r]] for r in roles}
    bodies={r:bpy.data.objects[r] for r in roles}
    rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
    teeth={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
    tongue={r:bpy.data.objects[r+".story_tongue"] for r in roles}
    ticks={2,3,1439,1440}|{2*x["start"] for x in timeline["shots"]}|{2*x["end"] for x in timeline["shots"]}
    for l in report["speech_accents"]:
        f=(l["start"]+l["end"])//2;ticks.update((2*f,2*f+1))
    for tick in sorted(ticks):
        assert check(tick)==rows[tick-2],(tick,"reload mismatch")
        report["reload_checks"].append(tick/2)
    report.update(candidate_saved=True,blend_sha256=sha(blend))
assert sha("spatial/trio-spatial-diagnostic.blend")==report["source_spatial_sha256"]
assert sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
save()
print("TRIO_GESTURE_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
