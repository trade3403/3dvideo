"""Bounded sparse oral correction on the rigid-tooth story.
First chapter: original five half-frame tongue targets. Second chapter:
11 half-frame tongue targets and one integer rigid-tooth translation.
Preserve all non-target samples and original oral thresholds.
"""
import bpy,json,hashlib,math,itertools
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
timeline=json.loads(Path("story/timeline.json").read_text())
assert source["diagnostic_pass"] and source["rigid_gate_pass"] and source["cross_gate_pass"]
assert not source["oral_gate_pass"] and not source["ready_for_render"]
assert len(source["samples"])==1439 and timeline["frames"]==720
roles=("Alex","Emma")
bodies={r:bpy.data.objects[r] for r in roles}
teeth={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
tongue={r:bpy.data.objects[r+".story_tongue"] for r in roles}
names={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
cross=[(a,b) for a in names["Alex"] for b in names["Emma"]]
own=[(ns[i],ns[0]) for ns in names.values() for i in (1,2)]
pairs=cross+own
visible=[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)]
assert len(visible)==16
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert source["historical_oral_peak_limits"]==limits
targets={(int(x["frame"]*2),r) for x in source["samples"] for r in roles
         if any(a>b for a,b in zip(x["oral_after"][r],limits[r]))}
chapter02=timeline["story_id"]=="begin_again_060_part2"
trio2=timeline["story_id"]=="small_steps_trio_060_part2"
trio=timeline["story_id"] in ("small_steps_trio_030","small_steps_trio_060_part2")
if trio:
    assert source["story_id"]==timeline["story_id"] and source["human_only_diagnostic"]
    assert source["source_oral_gate_pass"] and not source["source_violation_diagnostic_opt_in"]
    assert not source["robot_integrated"] and not source["director_timeline_rewritten"]
    assert source["source_timeline_sha256"]==hashlib.sha256(Path("story/timeline.json").read_bytes()).hexdigest()
    assert source["source_audio_sha256"]==hashlib.sha256(Path("story/dialogue.wav").read_bytes()).hexdigest()
    assert source["candidate_blend_sha256"]==hashlib.sha256(Path("previous/story30-rigid-diagnostic.blend").read_bytes()).hexdigest()
    expected={(79,"Alex"):[0,391,0],(83,"Alex"):[0,395,0],
              (295,"Emma"):[44,388,0],(303,"Emma"):[40,392,0],
              (805,"Alex"):[0,391,0],(813,"Alex"):[0,395,0],
              (1061,"Emma"):[44,388,0],(1069,"Emma"):[40,396,0]}
    if trio2:
        assert source["source_half_samples_reproduced"]==719 and len(source["reload_checks"])==1439 and not source["raw_oral_zero_pass"]
        expected={(65,"Alex"):[0,397,0],(1041,"Emma"):[40,394,0]}
        assert source["remaining_historical_violations"]==[{"frame":32.5,"role":"Alex","counts":[0,397,0]},{"frame":520.5,"role":"Emma","counts":[40,394,0]}]
    assert targets==set(expected),targets
    assert all(source["samples"][t-2]["oral_after"][r]==counts for (t,r),counts in expected.items())
    tooth_targets=set()
elif chapter02:
    assert targets=={(113,"Alex"),(141,"Alex"),(308,"Emma"),(603,"Alex"),
                     (781,"Emma"),(1021,"Alex"),(1049,"Alex"),(1063,"Alex"),
                     (1101,"Alex"),(1277,"Emma"),(1281,"Emma"),(1297,"Emma")},targets
    tooth_targets={(308,"Emma")}
else:
    assert timeline["story_id"]=="begin_again_030"
    assert targets=={(117,"Alex"),(559,"Alex"),(561,"Alex"),(1053,"Alex"),(1317,"Emma")},targets
    tooth_targets=set()
tongue_targets=targets-tooth_targets
assert all(t%2 for t,r in tongue_targets)
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,
        "phoneme_sync_verified":False,"historical_oral_peak_limits":limits,"corrections":[],"samples":[]}
if trio:
    report.update({"story_id":timeline["story_id"],"human_only_diagnostic":True,
                   "robot_integrated":False,"director_timeline_rewritten":False,
                   "source_timeline_sha256":source["source_timeline_sha256"],
                   "source_audio_sha256":source["source_audio_sha256"],
                   "source_blend_sha256":source["candidate_blend_sha256"]})
if trio2:
    report.update(raw_oral_zero_pass=False,original_rigidity_gate_pass=False,original_zero_overlap_gate_waived=False,new_asset_accepted=False,motion_naturalness_approved=False,explicit_linear_corrections=[],exact_reloaded_state_matches=0)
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
        return p,ids,polygons,key,b,p.min(0),p.max(0),t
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

def sample():
    gs={n:geometry(bpy.data.objects[n]) for ns in names.values() for n in ns}
    tg={r:geometry(tongue[r]) for r in roles}
    dg={r:geometry(teeth[r]) for r in roles}
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    oc={r:[contacts(gs[r],dg[r])[0],contacts(dg[r],tg[r])[0],contacts(gs[r],tg[r])[0]] for r in roles}
    protected={n:signature(g) for n,g in gs.items()}
    
    for o in visible:
        if o.name not in protected and o.name not in {x.name for x in list(tongue.values())+list(teeth.values())}:
            protected[o.name]=signature(geometry(o))
    return gs,tg,dg,cs,oc,protected,expr()
base={}
update(2)
for r,o in tongue.items():
    assert not o.modifiers and o.data.shape_keys and o.data.shape_keys.use_relative
    assert o.data.users==1
topology={};tooth_topology={}
for tick in range(2,1441):
    update(tick);gs,tg,dg,cs,oc,protected,ex=sample()
    expected=source["samples"][tick-2]
    assert expected["frame"]==tick/2 and cs==expected["contacts"] and oc==expected["oral_after"],(tick,"reload mismatch",oc,expected["oral_after"])
    assert s.camera.name==expected["camera"]
    for r in roles:
        if tick==2:topology[r]=tg[r][3];tooth_topology[r]=dg[r][3]
        assert tg[r][3]==topology[r] and dg[r][3]==tooth_topology[r]
    base[tick]={"contacts":cs,"oral":oc,"protected":protected,"expressions":ex,
                "camera":s.camera.name,"tongue":{r:g[0] for r,g in tg.items()},
                "teeth":{r:g[0] for r,g in dg.items()},"tooth_hash":{r:signature(g) for r,g in dg.items()}}
    if tick%240==0:print("STORY_TONGUE_BASELINE",tick/2,flush=True)
# Trial transforms operate on evaluated arrays; then verify the actual Blender
# shape-key result before accepting. All translations are in scene coordinates.
MAX_DISPLACEMENT=.002
def candidate_counts(p,g,b,t):
    tree=BVHTree.FromPolygons([Vector(v) for v in p],g[7],all_triangles=True,epsilon=0)
    return len(t[4].overlap(tree)),len(b[4].overlap(tree))
def search(p,g,b,t,limit):
    center=p.mean(0)
    offsets=[np.zeros(3)]
    for mag in (.0001,.00025,.0005,.00075,.001,.0015,.002):
        for direction in itertools.product((-1,0,1),repeat=3):
            if not any(direction):continue
            v=np.array(direction,dtype=float)
            offsets.append(v/np.linalg.norm(v)*mag)
    candidates=[];tested=0
    for scale in (1.,.9975,.995,.99,.985,.98,.97,.96,.95,.93,.90):
        shrunk=center+(p-center)*scale
        for offset in offsets:
            q=shrunk+offset
            disp=float(np.linalg.norm(q-p,axis=1).max())
            if not 1e-8<disp<=MAX_DISPLACEMENT:continue
            tested+=1
            tc,bc=candidate_counts(q,g,b,t)
            if tc<=limit and bc==0:
                candidates.append((disp,tc,float(scale),offset,q))
    candidates.sort(key=lambda x:(x[0],x[1],x[2],tuple(x[3])))
    return candidates,tested
def tooth_search(p,g,b,u,before,limit):
    # Move the entire rigid tooth set by a common world-space translation.
    # No scale, no per-vertex deformation, no change to facial or tongue keys.
    trials=[];tested=0
    for mag in (.00005,.0001,.0002,.00035,.0005,.00075,.001,.0015,.002):
        for direction in itertools.product((-1,0,1),repeat=3):
            if not any(direction):continue
            v=np.array(direction,dtype=float);offset=v/np.linalg.norm(v)*mag
            q=p+offset
            tree=BVHTree.FromPolygons([Vector(x) for x in q],g[7],all_triangles=True,epsilon=0)
            counts=[len(b[4].overlap(tree)),len(tree.overlap(u[4])),before[2]]
            tested+=1
            if all(a<=min(c,l) for a,c,l in zip(counts,before,limit)):
                trials.append((mag,counts,offset,q))
    trials.sort(key=lambda x:(x[0],x[1],tuple(x[2])))
    return trials,tested
def tooth_correct(tick,r):
    ob=teeth[r]
    mod=next(m for m in ob.modifiers if m.type=="ARMATURE")
    rig=mod.object
    assert len(rig.pose.bones)==33 and all(not p.parent and not p.constraints for p in rig.pose.bones)
    assert rig.animation_data and rig.animation_data.action
    times=(tick-1,tick,tick+1)
    assert times[0]>=2 and times[-1]<=1440
    update(tick)
    g=geometry(ob);b=geometry(bodies[r]);u=geometry(tongue[r])
    p=g[0];before=base[tick]["oral"][r]
    assert np.array_equal(p,base[tick]["teeth"][r])
    trials,tested=tooth_search(p,g,b,u,before,limits[r])
    audit={"frame":tick/2,"role":r,"kind":"rigid_teeth_translation","before":before,
           "method":"independent_parent_translation","tested":tested,
           "feasible_array_trials":len(trials),"selected":None}
    report["corrections"].append(audit);save()
    assert trials,(tick,r,"no bounded rigid translation")
    # Move the mesh and armature together under a new identity parent.
    # This leaves their relative transforms and every original bone F-curve
    # untouched, unlike inserting a fractional key into an existing action.
    action=rig.animation_data.action
    assert ob.parent is None and rig.parent is None
    assert not ob.constraints and not rig.constraints
    for obj in (ob,rig):
        assert np.array_equal(np.array(obj.matrix_world),np.eye(4)),obj.name
    carrier=bpy.data.objects.new(r+".StoryTeethClearanceCarrier",None)
    s.collection.objects.link(carrier)
    assert carrier.animation_data is None
    for obj in (ob,rig):
        obj.parent=carrier
    bpy.context.view_layer.update()
    assert np.array_equal(geometry(ob)[0],p),"identity carrier changed source mesh"
    for mag,counts,offset,q in trials:
        carrier.location=Vector(offset)
        bpy.context.view_layer.update()
        actual=geometry(ob)
        error=float(np.linalg.norm(actual[0]-q,axis=1).max())
        disp=float(np.linalg.norm(actual[0]-p,axis=1).max())
        count=[contacts(b,actual)[0],contacts(actual,u)[0],before[2]]
        if error<1e-6 and 0<disp<=MAX_DISPLACEMENT+1e-7 and all(a<=min(c,l) for a,c,l in zip(count,before,limits[r])):
            audit["selected"]={"offset":offset.tolist(),"after":count,"max_displacement":disp,"geometry_error":error}
            break
    save()
    assert audit["selected"],(tick,r,"evaluated rigid translation failed")
    # The new action has zero-valued endpoints and adjacent half-frame anchors.
    # No original pose-bone action is edited, and no corrective displacement
    # can propagate beyond this independent triangular pulse.
    chosen=Vector(audit["selected"]["offset"])
    for t in sorted({2,*times,1440}):
        carrier.location=chosen if t==tick else Vector((0,0,0))
        carrier.keyframe_insert("location",frame=t/2,group="Sparse rigid clearance")
    assert rig.animation_data.action==action
    for t in sorted({2,1440,*range(tick-4,tick+5)}):
        update(t)
        actual=geometry(ob)
        expected=base[t]["teeth"][r]+(np.array(chosen) if t==tick else 0)
        assert float(np.linalg.norm(actual[0]-expected,axis=1).max())<1e-6,(t,r,"carrier isolation")
        if t!=tick:
            assert tuple(carrier.location)==(0.,0.,0.),(t,"nonzero carrier")
            assert signature(actual)==base[t]["tooth_hash"][r],(t,"non-target tooth hash")
    audit["carrier"]=carrier.name
    audit["isolation_probe_ticks"]=sorted({2,1440,*range(tick-4,tick+5)})
    save()
    print("STORY_TOOTH_CORRECTION",json.dumps(audit),flush=True)
prefs=bpy.context.preferences.edit
previous_interp=prefs.keyframe_new_interpolation_type
prefs.keyframe_new_interpolation_type="LINEAR"
try:
    for tick,r in sorted(tooth_targets):
        tooth_correct(tick,r)
    for tick,r in sorted(tongue_targets):
        update(tick)
        b=geometry(bodies[r]);t=geometry(teeth[r]);g=geometry(tongue[r])
        p=g[0];assert np.array_equal(p,base[tick]["tongue"][r])
        before=base[tick]["oral"][r]
        trials,tested=search(p,g,b,t,limits[r][1])
        audit={"frame":tick/2,"role":r,"kind":"tongue","before":before,"tested":tested,"feasible_array_trials":len(trials),"selected":None}
        report["corrections"].append(audit);save()
        assert trials,(r,tick,"no bounded tongue correction")
        ob=tongue[r];keys=ob.data.shape_keys
        basis=keys.key_blocks[0]
        coords=np.array([tuple(v.co) for v in basis.data])
        inv=np.linalg.inv(np.array(ob.matrix_world.to_3x3()))
        k=ob.shape_key_add(name=f"Clearance_half_{tick:04d}",from_mix=False)
        k.relative_key=basis;k.slider_min=0;k.slider_max=1
        for disp,tc,scale,offset,q in trials:
            corrected=coords+(q-p)@inv.T
            k.data.foreach_set("co",corrected.ravel())
            k.value=1.;ob.data.update();keys.update_tag()
            bpy.context.view_layer.update()
            actual=geometry(ob)
            error=float(np.linalg.norm(actual[0]-q,axis=1).max())
            actual_disp=float(np.linalg.norm(actual[0]-p,axis=1).max())
            count=[before[0],contacts(t,actual)[0],contacts(b,actual)[0]]
            if error<1e-5 and actual_disp<=MAX_DISPLACEMENT+1e-7 and all(a<=min(c,l) for a,c,l in zip(count,before,limits[r])):
                audit["selected"]={"scale":scale,"offset":offset.tolist(),"array_overlap":tc,
                                   "after":count,"max_displacement":actual_disp,"geometry_error":error}
                break
        save()
        assert audit["selected"],(r,tick,"all evaluated trials failed")
        # Exactly zero at adjacent integer frames and at all other sampled
        # half frames. Default linear interpolation is set above.
        for f,v in ((tick/2-.5,0.),(tick/2,1.),(tick/2+.5,0.)):
            k.value=v;k.keyframe_insert("value",frame=f,group="Sparse clearance")
        if trio2:
            ad=keys.animation_data;assert ad and ad.action and ad.action_slot
            path=k.path_from_id("value");fc=[]
            for layer in ad.action.layers:
                for strip in layer.strips:
                    if strip.type=="KEYFRAME":
                        bag=strip.channelbag(ad.action_slot)
                        if bag:fc.extend(c for c in bag.fcurves if c.data_path==path)
            assert len(fc)==1 and len(fc[0].keyframe_points)==3
            for point in fc[0].keyframe_points:point.interpolation="LINEAR"
            fc[0].update()
            assert [(float(q.co.x),float(q.co.y),q.interpolation) for q in fc[0].keyframe_points]==[(tick/2-.5,0.,"LINEAR"),(tick/2,1.,"LINEAR"),(tick/2+.5,0.,"LINEAR")]
            report["explicit_linear_corrections"].append({"role":r,"frame":tick/2,"path":path,"keys":3})
        update(tick)
        assert abs(float(k.value)-1)<1e-6
        print("STORY_TONGUE_CORRECTION",json.dumps(audit),flush=True)
finally:prefs.keyframe_new_interpolation_type=previous_interp
peaks={r:np.zeros(3,dtype=int) for r in roles}
totals={r:np.zeros(3,dtype=int) for r in roles}
max_unchanged=0.;max_changed=0.;max_tooth_unchanged=0.;max_tooth_changed=0.
edge_error={r:0. for r in roles}
edges={r:np.array([tuple(e.vertices) for e in teeth[r].data.edges],dtype=np.int64) for r in roles}
lengths={r:np.linalg.norm(base[2]["teeth"][r][edges[r][:,0]]-base[2]["teeth"][r][edges[r][:,1]],axis=1) for r in roles}
valid={r:lengths[r]>1e-5 for r in roles}
assert all(v.any() for v in valid.values())
for tick in range(2,1441):
    update(tick);gs,tg,dg,cs,oc,protected,ex=sample()
    old=base[tick]
    assert cs==old["contacts"] and protected==old["protected"] and ex==old["expressions"]
    assert s.camera.name==old["camera"]
    assert all(cs[a+" vs "+b]==0 for a,b in cross)
    row={"frame":tick/2,"camera":s.camera.name,"contacts":cs,"oral_before":old["oral"],"oral_after":oc,"tongue_displacement":{},"tooth_displacement":{}}
    for r in roles:
        assert tg[r][3]==topology[r] and dg[r][3]==tooth_topology[r]
        tp=dg[r][0];original=old["teeth"][r]
        td=float(np.linalg.norm(tp-original,axis=1).max())
        row["tooth_displacement"][r]=td
        e=edges[r];v=valid[r];l=np.linalg.norm(tp[e[:,0]]-tp[e[:,1]],axis=1)
        err=float(np.abs(l[v]/lengths[r][v]-1).max())
        edge_error[r]=max(edge_error[r],err)
        assert err<.005,(tick,r,"rigidity",err)
        if (tick,r) in tooth_targets:
            max_tooth_changed=max(max_tooth_changed,td)
            assert 0<td<=MAX_DISPLACEMENT+1e-7
            delta=tp-original
            assert float(np.linalg.norm(delta-delta.mean(0),axis=1).max())<1e-6
        else:
            max_tooth_unchanged=max(max_tooth_unchanged,td)
            assert td<1e-6,(tick,r,"non-target tooth drift",td)
            assert signature(dg[r])==old["tooth_hash"][r],(tick,r,"non-target tooth hash")
        disp=float(np.linalg.norm(tg[r][0]-old["tongue"][r],axis=1).max())
        row["tongue_displacement"][r]=disp
        if (tick,r) in tongue_targets:
            max_changed=max(max_changed,disp)
            assert 0<disp<=MAX_DISPLACEMENT+1e-7
        else:
            max_unchanged=max(max_unchanged,disp)
            assert disp<1e-6,(tick,r,disp)
            if (tick,r) not in tooth_targets:assert oc[r]==old["oral"][r],(tick,r,oc[r],old["oral"][r])
        assert all(a<=min(b,l) for a,b,l in zip(oc[r],old["oral"][r],limits[r])),(tick,r,oc[r],old["oral"][r])
        peaks[r]=np.maximum(peaks[r],oc[r]);totals[r]+=oc[r]
    if trio2:
        row["oral_mesh_hashes"]={r:{"tongue":signature(tg[r]),"teeth":signature(dg[r])} for r in roles}
    report["samples"].append(row)
    if tick%120==0:save();print("STORY_TONGUE_CHECK",tick/2,flush=True)
assert len(report["samples"])==1439
report.update({"oral_peaks":{r:v.tolist() for r,v in peaks.items()},"oral_totals":{r:v.tolist() for r,v in totals.items()},
               "max_unchanged_tongue_drift":max_unchanged,"max_changed_tongue_displacement":max_changed,
               "max_unchanged_tooth_drift":max_tooth_unchanged,"max_changed_tooth_displacement":max_tooth_changed,
               "rigid_edge_error":edge_error,"protected_scene_checks":1439,"oral_gate_pass":True,"cross_gate_pass":True})
save()
update(2);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"story30-clearance-candidate.blend"))
# Reopen to verify all corrected half frames, adjacent integers and endpoints.
bpy.ops.wm.open_mainfile(filepath=str(out/"story30-clearance-candidate.blend"))
s=bpy.context.scene
reload=[]
if trio2:
    bodies={r:bpy.data.objects[r] for r in roles}
    teeth={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
    tongue={r:bpy.data.objects[r+".story_tongue"] for r in roles}
    visible=[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)]
    assert len(visible)==16
for tick in (range(2,1441) if trio2 else sorted({2,1440}|{t+i for t,r in targets for i in (-1,0,1)})):
    update(tick);expected=report["samples"][tick-2]
    assert s.camera.name==expected["camera"]
    for r in roles:
        b=geometry(bpy.data.objects[r]);t=geometry(bpy.data.objects[r+".story_teeth_rigid"]);u=geometry(bpy.data.objects[r+".story_tongue"])
        c=[contacts(b,t)[0],contacts(t,u)[0],contacts(b,u)[0]]
        assert c==expected["oral_after"][r],(tick,r,c,expected["oral_after"][r])
        e=edges[r];v=valid[r];l=np.linalg.norm(t[0][e[:,0]]-t[0][e[:,1]],axis=1)
        assert float(np.abs(l[v]/lengths[r][v]-1).max())<.005
    if trio2:
        gs,tg,dg,cs,oc,protected,ex=sample()
        assert cs==expected["contacts"] and oc==expected["oral_after"] and protected==base[tick]["protected"] and ex==base[tick]["expressions"]
        assert all(tg[r][3]==topology[r] and dg[r][3]==tooth_topology[r] for r in roles)
        assert {r:{"tongue":signature(tg[r]),"teeth":signature(dg[r])} for r in roles}==expected["oral_mesh_hashes"]
        report["exact_reloaded_state_matches"]+=1
        if tick%240==0:save();print("TRIO_CHAPTER2_CLEARANCE_RELOAD",tick/2,flush=True)
    reload.append(tick/2)
report["reload_checks"]=reload
if trio2:
    assert len(reload)==report["exact_reloaded_state_matches"]==1439
    report["raw_oral_zero_pass"]=all(not np.any(peaks[r]) for r in roles)
report["limitations"]="Sparse bounded 0.002 scene unit tongue translations/scaling and optional single integer whole rigid-tooth translation. Non-target sampled geometry and contacts protected; not an anatomical oral controller, continuous collision or phoneme/visual acceptance. Frozen body remains; no complete render permission."
if trio:
    report["candidate_blend_sha256"]=hashlib.sha256((out/"story30-clearance-candidate.blend").read_bytes()).hexdigest()
    report["limitations"]+=(" Human-only chapter two candidate: two measured half-frame tongue corrections only; all 1439 samples reloaded." if trio2 else " Human-only trio candidate: eight measured half-frame tongue corrections only;")+" No signed gap or inter-tooth collision clearance, no Pip or final trio cameras."
report["diagnostic_pass"]=True;save()
print("STORY_TONGUE_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
