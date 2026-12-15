"""Replace library tooth shape interpolation with rigid per-island actions.
Compare the old and new candidates at all integer and half frames.
Diagnostic only: no new body gesture, tongue control or render permission.
"""
import bpy,json,hashlib,math,os
import numpy as np
from pathlib import Path
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
timeline=json.loads(Path("story/timeline.json").read_text())
assert source["diagnostic_pass"] and len(source["frames"])==720
assert source["cross_gate_pass"] and source["framing_gate_pass"]
# Explicit opt-in for diagnostic fitting of a known non-passing source.
# The original path remains fail-closed, and output never grants render permission.
allow_source_violation=os.environ.get("RIGID_DIAGNOSTIC_ALLOW_SOURCE_VIOLATION")=="1"
assert source["oral_gate_pass"] or allow_source_violation
if not source["oral_gate_pass"]:
    assert timeline["story_id"]=="begin_again_060_part2"
    assert [(row["frame"],r,v["oral"]) for row in source["frames"]
            for r,v in row["roles"].items()
            if any(a>b for a,b in zip(v["oral"],source["historical_oral_peak_limits"][r]))]==[(154,"Emma",[58,348,0])]
assert timeline["frames"]==720 and timeline["fps"]==24 and len(timeline["shots"])==13
roles=("Alex","Emma")
bodies={r:bpy.data.objects[r] for r in roles}
teeth={r:bpy.data.objects[r+".story_teeth"] for r in roles}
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
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,
        "phoneme_sync_verified":False,"roles":{},"samples":[],
        "source_oral_gate_pass":source["oral_gate_pass"],"source_violation_diagnostic_opt_in":allow_source_violation}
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



def components(mesh):
    adjacent=[[] for v in mesh.vertices]
    for e in mesh.edges:
        a,b=e.vertices;adjacent[a].append(b);adjacent[b].append(a)
    seen=set();result=[]
    for i in range(len(adjacent)):
        if i in seen:continue
        stack=[i];seen.add(i);group=[]
        while stack:
            a=stack.pop();group.append(a)
            for b in adjacent[a]:
                if b not in seen:seen.add(b);stack.append(b)
        result.append(np.array(sorted(group),dtype=np.int64))
    return result
def fit(ref,target):
    a,b=ref.mean(0),target.mean(0)
    u,_,vt=np.linalg.svd((ref-a).T@(target-b))
    R=vt.T@u.T
    if np.linalg.det(R)<0:
        vt[-1,:]*=-1;R=vt.T@u.T
    assert abs(np.linalg.det(R)-1)<1e-8
    t=b-R@a
    return R,t,float(np.linalg.norm(ref@R.T+t-target,axis=1).max())
def expr():
    dg=bpy.context.evaluated_depsgraph_get()
    return {r:{k.name:float(k.value) for k in bodies[r].data.shape_keys.evaluated_get(dg).key_blocks
               if k.name.startswith("!ex-") or k.name=="Corrective_mouthClose_jaw"} for r in roles}
def signature(g):
    return hashlib.sha256(g[0].tobytes()).hexdigest()
def sample(teeth_objects):
    gs={n:geometry(bpy.data.objects[n]) for ns in names.values() for n in ns}
    tg={r:geometry(tongue[r]) for r in roles}
    dg={r:geometry(teeth_objects[r]) for r in roles}
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    oc={r:[contacts(gs[r],dg[r])[0],contacts(dg[r],tg[r])[0],contacts(gs[r],tg[r])[0]] for r in roles}
    # Preserve body/clothing/hair/tongue and all four other visible face attachments.
    protected={n:signature(g) for n,g in gs.items()}
    protected.update({tongue[r].name:signature(tg[r]) for r in roles})
    for o in visible:
        if o.name not in protected and o.name not in {x.name for x in teeth.values()}:
            protected[o.name]=signature(geometry(o))
    return dg,cs,oc,protected,expr()
update(2)
ref={r:geometry(teeth[r])[0] for r in roles}
topology={r:geometry(teeth[r])[3] for r in roles}
groups={r:components(teeth[r].data) for r in roles}
edges={r:np.array([tuple(e.vertices) for e in teeth[r].data.edges],dtype=np.int64) for r in roles}
lengths={r:np.linalg.norm(ref[r][edges[r][:,0]]-ref[r][edges[r][:,1]],axis=1) for r in roles}
valid={r:lengths[r]>1e-5 for r in roles}
for r in roles:
    assert len(groups[r])==33,(r,len(groups[r]))
    assert valid[r].any()
    report["roles"][r]={"islands":len(groups[r]),"edge_count":int(valid[r].sum()),
                        "max_integer_fit_error":0.,"max_integer_reconstruction_error":0.,
                        "baseline_edge_error":{"integer":0.,"half":0.},
                        "rigid_edge_error":{"integer":0.,"half":0.}}
save()
def edge_error(r,p):
    e=edges[r];l=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)
    return float(np.abs(l[valid[r]]/lengths[r][valid[r]]-1).max())
# Match the explicit human-only camera mapping of story30_face, without
# mutating the source director timeline or weakening older story gates.
chapter2=timeline.get("story_id")=="small_steps_trio_060_part2"
trio=timeline.get("story_id") in ("small_steps_trio_030","small_steps_trio_060_part2")
if trio:
    assert source["story_id"]==timeline["story_id"] and source["human_only_diagnostic"]
    assert not source["robot_integrated"] and not source["director_timeline_rewritten"]
    assert not allow_source_violation and source["oral_gate_pass"]
    assert source["source_timeline_sha256"]==hashlib.sha256(Path("story/timeline.json").read_bytes()).hexdigest()
    assert source["source_audio_sha256"]==hashlib.sha256(Path("story/dialogue.wav").read_bytes()).hexdigest()
    assert source["candidate_blend_sha256"]==hashlib.sha256(Path("previous/story30-face-diagnostic.blend").read_bytes()).hexdigest()
    assert [x["role"] for x in timeline["lines"]]==["Alex","Emma","Pip"]*2
    assert [x["speaker"] for x in timeline["cues"]]==[x["speaker"] for x in source["frames"]]
    director={"wide":"Layout.TrioWide","Alex":"Layout.AlexSolo","Emma":"Layout.EmmaSolo","Pip":"Layout.PipSolo"}
    human_camera={"wide":"Camera.001","Pip":"Camera.001","Alex":"Dialogue_CU_Alex","Emma":"Dialogue_CU_Emma"}
    assert all(x["camera"]==director[x["view"]] for x in timeline["shots"])
    assert source["closeup_checks"]==(187 if chapter2 else 211)==sum(x["end"]-x["start"]+1 for x in timeline["shots"] if x["view"] in roles)
    if chapter2:
        assert source["half_sample_count"]==len(source["half_frames"])==719 and source["half_cross_gate_pass"]
        assert not source["half_historical_oral_gate_pass"] and not source["raw_oral_zero_pass"]
        violations=[(row["frame"],r,v["oral"]) for row in source["half_frames"] for r,v in row["roles"].items() if any(a>b for a,b in zip(v["oral"],limits[r]))]
        assert violations==[(32.5,"Alex",[0,399,0]),(520.5,"Emma",[40,394,0])]
        report["source_half_violations"]=violations
        report.update(original_rigidity_gate_pass=False,original_zero_overlap_gate_waived=False,new_asset_accepted=False,motion_naturalness_approved=False)
    report.update({"story_id":timeline["story_id"],"human_only_diagnostic":True,
                   "robot_integrated":False,"director_timeline_rewritten":False,
                   "source_timeline_sha256":source["source_timeline_sha256"],
                   "source_audio_sha256":source["source_audio_sha256"],
                   "source_blend_sha256":source["candidate_blend_sha256"]})
def view_at(f):
    shot=next(x for x in timeline["shots"] if x["start"]<=f<=x["end"])
    return human_camera[shot["view"]] if trio else shot["camera"]
if trio:
    assert all(view_at(x["frame"])==x["camera"] for x in source["frames"])
save()
base={};integer={r:{} for r in roles}
poses={r:{} for r in roles}
for tick in range(2,1441):
    update(tick);f=tick//2;kind="half" if tick%2 else "integer"
    assert s.camera.name==view_at(f)
    g,cs,oc,protected,ex=sample(teeth)
    row={"frame":tick/2,"camera":s.camera.name,"contacts":cs,"oral":oc,"protected":protected,"expressions":ex}
    base[tick]=row
    for r in roles:
        assert g[r][3]==topology[r]
        metrics=report["roles"][r]
        metrics["baseline_edge_error"][kind]=max(metrics["baseline_edge_error"][kind],edge_error(r,g[r][0]))
        if chapter2 and tick%2:
            expected_half=source["half_frames"][f-1]
            assert expected_half["frame"]==tick/2 and expected_half["camera"]==s.camera.name
            assert oc[r]==expected_half["roles"][r]["oral"] and abs(ex[r]["!ex-jawOpen"]-expected_half["roles"][r]["jaw"])<1e-6
            assert sum(cs[k] for k in cs if k in {a+" vs "+b for a,b in cross})==expected_half["cross_triangle_pairs"]
        if tick%2==0:
            expected=source["frames"][f-1]
            assert cs==expected["contacts"] and oc[r]==expected["roles"][r]["oral"],(f,r,"reload contact mismatch")
            assert abs(ex[r]["!ex-jawOpen"]-expected["roles"][r]["jaw"])<1e-6
            integer[r][f]=g[r][0]
            i=expected["roles"][r]["library_frame"]
            if i not in poses[r]:
                fits=[fit(ref[r][ids],g[r][0][ids]) for ids in groups[r]]
                poses[r][i]=fits
                metrics["max_integer_fit_error"]=max(metrics["max_integer_fit_error"],max(x[2] for x in fits))
    if tick%240==0:print("STORY_RIGID_BASELINE",tick/2,flush=True);save()
# Ensure the source integer poses themselves are rigid to numerical tolerance.
for r in roles:
    assert report["roles"][r]["max_integer_fit_error"]<1e-5,(r,report["roles"][r])
    assert report["roles"][r]["baseline_edge_error"]["integer"]<.005
save()
# Reuse the tested rigid-island armature pattern, with quaternion continuity.
update(2);rigid={}
prefs=bpy.context.preferences.edit;previous_interp=prefs.keyframe_new_interpolation_type
prefs.keyframe_new_interpolation_type="LINEAR"
try:
    for r in roles:
        old=teeth[r]
        mesh=old.data.copy()
        ob=bpy.data.objects.new(r+".story_teeth_rigid",mesh);s.collection.objects.link(ob)
        if mesh.shape_keys:ob.shape_key_clear()
        assert mesh.shape_keys is None
        mesh.vertices.foreach_set("co",ref[r].ravel());mesh.update()
        arm=bpy.data.armatures.new(r+".StoryTeethArmature")
        rig=bpy.data.objects.new(r+".StoryTeethRig",arm);s.collection.objects.link(rig)
        bpy.ops.object.select_all(action="DESELECT");rig.select_set(True);bpy.context.view_layer.objects.active=rig
        bpy.ops.object.mode_set(mode="EDIT")
        bone_names=[]
        for i,ids in enumerate(groups[r]):
            name=f"island_{i:03d}";bone_names.append(name)
            b=arm.edit_bones.new(name);b.head=Vector(tuple(ref[r][ids].mean(0)));b.tail=b.head+Vector((0,.01,0));b.use_deform=True
        bpy.ops.object.mode_set(mode="OBJECT")
        for name,ids in zip(bone_names,groups[r]):
            vg=ob.vertex_groups.new(name=name);vg.add(ids.tolist(),1.,"REPLACE")
        mod=ob.modifiers.new("Rigid tooth islands","ARMATURE");mod.object=rig;mod.use_vertex_groups=True
        last={}
        # Only emit frames at changes and adjacent endpoint holds.
        sequence=[x["roles"][r]["library_frame"] for x in source["frames"]]
        keyframes={1,720}
        for f in range(2,721):
            if sequence[f-1]!=sequence[f-2]:keyframes.update((f-1,f))
        for f in sorted(keyframes):
            fits=poses[r][sequence[f-1]]
            for name,(R,t,_) in zip(bone_names,fits):
                pb=rig.pose.bones[name];rest=pb.bone.matrix_local
                world=Matrix(R.tolist()).to_4x4();world.translation=Vector(tuple(t))
                transform=rest.inverted()@world@rest
                q=transform.to_quaternion()
                if name in last and q.dot(last[name])<0:q.negate()
                last[name]=q.copy()
                pb.rotation_mode="QUATERNION";pb.rotation_quaternion=q;pb.location=transform.translation
                pb.keyframe_insert("location",frame=f,group=name)
                pb.keyframe_insert("rotation_quaternion",frame=f,group=name)
        if chapter2:
            ad=rig.animation_data;assert ad and ad.action and ad.action_slot
            fcurves=[]
            for layer in ad.action.layers:
                for strip in layer.strips:
                    if strip.type=="KEYFRAME":
                        bag=strip.channelbag(ad.action_slot)
                        if bag:fcurves.extend(bag.fcurves)
            assert len(fcurves)==33*7
            count=0;nonlinear=0
            for fc in fcurves:
                assert len(fc.keyframe_points)==len(keyframes)
                for key in fc.keyframe_points:
                    count+=1;nonlinear+=int(key.interpolation!="LINEAR");key.interpolation="LINEAR"
                fc.update()
                assert all(key.interpolation=="LINEAR" for key in fc.keyframe_points)
            report["roles"][r]["explicit_linear_keys"]=count
            report["roles"][r]["original_non_linear_keys"]=nonlinear
        old.hide_render=True;old.hide_viewport=True;rigid[r]=ob
        report["roles"][r]["rig_keyframes"]=len(keyframes)
        report["roles"][r]["unique_library_poses"]=len(poses[r])
finally:prefs.keyframe_new_interpolation_type=previous_interp
assert len([o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)])==16
peaks={r:{"before":np.zeros(3,dtype=int),"after":np.zeros(3,dtype=int)} for r in roles}
totals={r:{"before":np.zeros(3,dtype=int),"after":np.zeros(3,dtype=int)} for r in roles}
violations={r:{"before":0,"after":0} for r in roles}
cross_total={a+" vs "+b:0 for a,b in cross}
for tick in range(2,1441):
    update(tick);f=tick//2;kind="half" if tick%2 else "integer"
    old=base[tick]
    g,cs,oc,protected,ex=sample(rigid)
    assert s.camera.name==old["camera"] and cs==old["contacts"]
    assert protected==old["protected"] and ex==old["expressions"],(tick,"protected scene drift")
    row={"frame":tick/2,"camera":s.camera.name,"contacts":cs,"oral_before":old["oral"],"oral_after":oc,"edge_relative_error":{}}
    for k in cross_total:cross_total[k]+=cs[k]
    for r in roles:
        assert g[r][3]==topology[r]
        metric=report["roles"][r]
        edge=edge_error(r,g[r][0]);row["edge_relative_error"][r]=edge
        metric["rigid_edge_error"][kind]=max(metric["rigid_edge_error"][kind],edge)
        if tick%2==0:
            error=float(np.linalg.norm(g[r][0]-integer[r][f],axis=1).max())
            metric["max_integer_reconstruction_error"]=max(metric["max_integer_reconstruction_error"],error)
        for label,counts in (("before",old["oral"][r]),("after",oc[r])):
            peaks[r][label]=np.maximum(peaks[r][label],counts)
            totals[r][label]+=counts
            violations[r][label]+=int(np.any(np.array(counts)>limits[r]))
        assert oc[r][2]==old["oral"][r][2],(tick,r,"body-tongue count changed")
    report["samples"].append(row)
    if tick%120==0:save();print("STORY_RIGID_CHECK",tick/2,flush=True)
assert len(report["samples"])==1439
report["oral_peaks"]={r:{k:v.tolist() for k,v in x.items()} for r,x in peaks.items()}
report["oral_totals"]={r:{k:v.tolist() for k,v in x.items()} for r,x in totals.items()}
report["oral_violating_samples"]=violations
report["historical_oral_peak_limits"]=limits
report["cross_contact_totals"]=cross_total
report["oral_gate_pass"]=all(violations[r]["after"]==0 for r in roles)
report["cross_gate_pass"]=not any(cross_total.values())
report["rigid_gate_pass"]=all(max(report["roles"][r]["rigid_edge_error"].values())<.005 and report["roles"][r]["max_integer_reconstruction_error"]<1e-5 for r in roles)
report["protected_scene_checks"]=1439
if chapter2:
    report["raw_oral_zero_pass"]=all(not np.any(peaks[r]["after"]) for r in roles)
    report["source_half_samples_reproduced"]=719
    report["remaining_historical_violations"]=[{"frame":x["frame"],"role":r,"counts":x["oral_after"][r]} for x in report["samples"] for r in roles if any(a>b for a,b in zip(x["oral_after"][r],limits[r]))]
report["limitations"]="Rigid tooth islands with quaternion interpolation, validated at integers/half frames. Tongue remains nearest-library shape interpolation. Original facial clipping and frozen body retained. No signed depth, continuous collision, new body gesture, or phoneme acceptance; diagnostic success alone does not authorize rendering."
save()
assert report["rigid_gate_pass"],report["roles"]
assert report["cross_gate_pass"]
update(2);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"story30-rigid-diagnostic.blend"))
# Reopen actual file and verify selected integer and half-frame reconstruction.
bpy.ops.wm.open_mainfile(filepath=str(out/"story30-rigid-diagnostic.blend"))
s=bpy.context.scene
reload_checks=[]
for tick in (range(2,1441) if chapter2 else (2,3,59,60,295,296,839,840,1439,1440)):
    update(tick)
    expected=report["samples"][tick-2]
    assert s.camera.name==expected["camera"]
    for r in roles:
        b=geometry(bpy.data.objects[r]);t=geometry(bpy.data.objects[r+".story_teeth_rigid"]);u=geometry(bpy.data.objects[r+".story_tongue"])
        c=[contacts(b,t)[0],contacts(t,u)[0],contacts(b,u)[0]]
        assert c==expected["oral_after"][r],(tick,r,c,expected["oral_after"][r])
        assert edge_error(r,t[0])<.005
    if chapter2:
        gs={n:geometry(bpy.data.objects[n]) for ns in names.values() for n in ns}
        assert {a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}==expected["contacts"]
        protected={n:signature(g) for n,g in gs.items()}
        for r in roles:
            o=bpy.data.objects[r+".story_tongue"];protected[o.name]=signature(geometry(o))
        for o in s.objects:
            if o.type=="MESH" and not o.hide_render and o.name.startswith(roles) and o.name not in protected and o.name not in {r+".story_teeth_rigid" for r in roles}:
                protected[o.name]=signature(geometry(o))
        assert protected==base[tick]["protected"]
        dg=bpy.context.evaluated_depsgraph_get()
        ex={r:{k.name:float(k.value) for k in bpy.data.objects[r].data.shape_keys.evaluated_get(dg).key_blocks if k.name.startswith("!ex-") or k.name=="Corrective_mouthClose_jaw"} for r in roles}
        assert ex==base[tick]["expressions"]
    reload_checks.append(tick/2)
    if chapter2 and tick%240==0:print("TRIO_CHAPTER2_RIGID_RELOAD",tick/2,flush=True)
report["reload_checks"]=reload_checks
if chapter2:assert len(reload_checks)==1439
if trio:
    report["candidate_blend_sha256"]=hashlib.sha256((out/"story30-rigid-diagnostic.blend").read_bytes()).hexdigest()
    report["limitations"]+=" Human-only trio diagnostic: Pip and wide shots use the original human two-shot. No inter-island tooth clearance or signed depth claim; evaluate oral violations before further integration."
report["diagnostic_pass"]=True;save()
print("STORY_RIGID_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
