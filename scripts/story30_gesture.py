"""Bounded story-driven outer forearm accents; preserve facial and oral geometry.
All integer and half-frame samples are checked against the accepted clearance scene.
"""
import bpy,json,hashlib,math,re
import numpy as np
from pathlib import Path
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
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
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert source["historical_oral_peak_limits"]==limits
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,
        "phoneme_sync_verified":False,"bones":{},"samples":[],"renders":[]}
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
for tick in range(2,1441):
    update(tick);gs,cs,oc,protected,ex,heads=sample()
    for n,g in gs.items():
        if tick==2:topology[n]=g[3]
        assert topology[n]==g[3],(tick,n,"baseline topology changed")
    expected=source["samples"][tick-2]
    assert expected["frame"]==tick/2 and cs==expected["contacts"] and oc==expected["oral_after"]
    assert s.camera.name==expected["camera"]
    for r in roles:assert len(gs[r][0])==len(masks[r]),(tick,r,len(gs[r][0]),len(masks[r]))
    base[tick]={"contacts":cs,"oral":oc,"protected":protected,"expressions":ex,"heads":heads,
                "body":{r:gs[r][0] for r in roles},"camera":s.camera.name}
    if tick%240==0:print("STORY_GESTURE_BASELINE",tick/2,flush=True)
# One modest sin-squared accent per speaking turn, zero at both boundaries.
# Use the previously tested camera-forward bending axis, no root/head motion.
amplitudes=[2.5,2.0,2.0,3.0,2.5,2.0]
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
room=bpy.data.collections["Original Dialogue Interior"]
def raw_surface(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices])
        t=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        return p,t
    finally:ev.to_mesh_clear()
depth=max(float((raw_surface(o)[0]@B0[2]).max()) for o in room.objects)
shots={f:x for x in timeline["shots"] for f in range(x["start"],x["end"]+1)}
assert sorted(shots)==list(range(1,721))
motion={r:0. for r in roles};non_target=0.;head_error=0.;min_gap=float("inf")
before={a+" vs "+b:0 for a,b in pairs};after=before.copy()
before_peak=before.copy();after_peak=before.copy()
close_checks=0;intrusions=0;head_failures=0
# In addition to all contact checks, recheck integer-frame camera framing
# including other actor triangles and all visible actor/room depth separation.
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
for tick in range(2,1441):
    update(tick);gs,cs,oc,protected,ex,heads=sample();old=base[tick]
    assert all(gs[n][3]==topology[n] for n in gs),(tick,"candidate topology changed")
    f=tick//2;shot=shots[f];cam=s.camera
    assert cam.name==old["camera"]==shot["camera"]
    assert oc==old["oral"] and ex==old["expressions"] and protected==old["protected"],(tick,"protected geometry/expression drift")
    assert all(cs[a+" vs "+b]==0 for a,b in cross)
    for r in roles:
        assert all(a<=b for a,b in zip(oc[r],limits[r]))
        delta=np.linalg.norm(gs[r][0]-old["body"][r],axis=1)
        non_target=max(non_target,float(delta[~masks[r]].max()))
        motion[r]=max(motion[r],float(delta.max()))
        head_error=max(head_error,float(np.abs(heads[r]-old["heads"][r]).max()))
    for k,v in cs.items():
        before[k]+=old["contacts"][k];after[k]+=v
        before_peak[k]=max(before_peak[k],old["contacts"][k]);after_peak[k]=max(after_peak[k],v)
    if tick%2==0:
        view=shot["view"]
        B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        cx,cy,_=B@np.array(cam.matrix_world.translation)
        w=float(cam.data.ortho_scale);hh=w*9/16/2
        if view!="dual":close_checks+=1
        for r in roles:
            for o in visible[r]:
                p,t=raw_surface(o)
                gap=float((p@B0[2]).min())-depth
                min_gap=min(min_gap,gap)
                if view!="dual" and view!=r:
                    z=(p@B.T)[t];lo=z.min(1);hi=z.max(1)
                    intrusions+=int(np.count_nonzero((lo[:,0]<=cx+w/2)&(hi[:,0]>=cx-w/2)&(lo[:,1]<=cy+hh)&(hi[:,1]>=cy-hh)))
            if view in ("dual",r):
                p=gs[r][0];top=p[:,2].max();h=top-p[:,2].min()
                hair=gs[names[r][1]][0]
                p=np.concatenate([p[p[:,2]>=top-.16*h],hair[hair[:,2]>=top-.16*h]])
                ndc=np.array([tuple(world_to_camera_view(s,cam,Vector(v))) for v in p])
                lo,hi=ndc.min(0),ndc.max(0)
                if lo[0]<=.015 or lo[1]<=.015 or hi[0]>=.985 or hi[1]>=.985 or lo[2]<=0:head_failures+=1
    report["samples"].append({"frame":tick/2,"camera":cam.name,"contacts":cs,"oral_after":oc,
                              "angles":{r:angle(r,tick/2) for r in roles}})
    if tick%120==0:save();print("STORY_GESTURE_CHECK",tick/2,flush=True)
report.update({"body_motion":motion,"non_target_drift":non_target,"head_matrix_drift":head_error,
               "contact_totals_before":before,"contact_totals_after":after,"contact_peaks_before":before_peak,
               "contact_peaks_after":after_peak,"closeup_checks":close_checks,"possible_other_triangles":intrusions,
               "head_framing_failures":head_failures,"min_actor_room_gap":min_gap,"oral_gate_pass":True,
               "cross_gate_pass":True,"protected_scene_checks":1439,"evaluated_weight_mask_checks":2878})
report["own_contact_gate_pass"]=all(after[k]<=before[k] and after_peak[k]<=before_peak[k] for k in before)
save()
expected_close={"begin_again_030":424,"begin_again_060_part2":372}[timeline["story_id"]]
assert expected_close==sum(x["end"]-x["start"]+1 for x in timeline["shots"] if x["view"]!="dual")
assert len(report["samples"])==1439 and close_checks==expected_close
assert non_target<1e-5 and head_error<1e-5 and all(.001<v<.06 for v in motion.values())
assert intrusions==0 and head_failures==0 and min_gap>1.3
assert report["own_contact_gate_pass"],(before,after,before_peak,after_peak)
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=True
s.render.image_settings.file_format="PNG"
for i,line in enumerate(timeline["lines"]):
    f=(line["start"]+line["end"])//2
    update(f*2);assert s.camera.name==shots[f]["camera"]
    path=out/f"accent-{i+1:02d}-{f:03d}.png";s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True);assert path.stat().st_size>0
    report["renders"].append({"frame":f,"role":line["role"],"camera":s.camera.name,"angle":angle(line["role"],f)})
update(2);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"story30-gesture-candidate.blend"))
bpy.ops.wm.open_mainfile(filepath=str(out/"story30-gesture-candidate.blend"));s=bpy.context.scene
reload=[]
for tick in sorted({2,3,1439,1440}|{2*x["frame"] for x in report["renders"]}|{2*x["frame"]+1 for x in report["renders"]}):
    update(tick);expected=report["samples"][tick-2];assert s.camera.name==expected["camera"]
    gs={n:geometry(bpy.data.objects[n]) for ns in names.values() for n in ns}
    assert {a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}==expected["contacts"]
    for r in roles:
        t=geometry(bpy.data.objects[r+".story_teeth_rigid"]);u=geometry(bpy.data.objects[r+".story_tongue"])
        assert [contacts(gs[r],t)[0],contacts(t,u)[0],contacts(gs[r],u)[0]]==expected["oral_after"][r]
    reload.append(tick/2)
report["reload_checks"]=reload
report["limitations"]="Six bounded outer forearm accents only; no anatomical IK, head motion, full self-collision, continuous collision, audio listening, or phoneme acceptance. Own garment/hair triangle counts are nonincrease gates, not penetration depth. Six stills, not full video. Render authorization remains false pending final preflight."
report["diagnostic_pass"]=True;save()
print("STORY_GESTURE_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
