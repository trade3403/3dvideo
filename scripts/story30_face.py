"""30-second face/camera retarget diagnostic, using a measured oral pose library.

Keep the four-hand pose at the original first frame. Rebuild facial actions;
match the existing corrected oral poses by expression, not by looping speech.
This is a diagnostic candidate, not a production jaw/tongue controller.
"""
import bpy,json,hashlib,math,time
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
audio=Path("story")
timeline=json.loads((audio/"timeline.json").read_text())
ar=json.loads((audio/"report.json").read_text())
prior=json.loads(Path("previous/report.json").read_text())
assert ar["diagnostic_pass"] and timeline["frames"]==720 and timeline["fps"]==24
assert prior["diagnostic_pass"] and len(prior["depth_checks"])==369
assert hashlib.sha256((audio/"timeline.json").read_bytes()).hexdigest()==ar["timeline_sha256"]
roles=("Alex","Emma")
# Explicit new diagnostic mode; legacy two-role paths keep the original schedule.
chapter2=timeline.get("story_id")=="small_steps_trio_060_part2"
trio=timeline.get("story_id") in ("small_steps_trio_030","small_steps_trio_060_part2")
if trio:
    assert ar["story_id"]==timeline["story_id"] and ar["exact_pcm_verified"]
    assert timeline["roles"]=={"Alex":"am_michael","Emma":"af_heart","Pip":"am_adam"}
    assert [x["role"] for x in timeline["lines"]]==["Alex","Emma","Pip"]*2
    assert ar["human_curve_files"]==4 and ar["robot_wrong_speaker_open_frames"]==0
    assert len(timeline["cues"])==720 and len(timeline["shots"])==13
    assert hashlib.sha256((audio/"dialogue.wav").read_bytes()).hexdigest()==ar["audio_sha256"]
if chapter2:
    assert hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()=="28d6751280e1bd4316fb5872e5d1456bece6c8e97d7b8718109e5fca3161e5ee"
    assert timeline["slot_frames"]==120 and ar["robot_open_frames"]==66
    assert all(x["speed"]==1. for x in timeline["lines"])
human_lines=[x for x in timeline["lines"] if x["role"] in roles]
assert len(human_lines)==(4 if trio else 6)
bodies={r:bpy.data.objects[r] for r in roles}
rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
head={r:rigs[r].pose.bones["head"] for r in roles}
original={r:[bpy.data.objects[r+(".teeth_rigid" if r=="Alex" else ".teeth_contact_baked")],
             bpy.data.objects[r+".tongue_clearance_baked"]] for r in roles}
mapping=("jawOpen","mouthClose","mouthPucker","mouthFunnel","mouthSmileLeft","mouthSmileRight","eyeBlinkLeft","eyeBlinkRight")
mouth=mapping[:6]
report={"diagnostic_pass":False,"visual_acceptance":False,"phoneme_sync_verified":False,
        "ready_for_render":False,"frames":[],"renders":[],"roles":{}}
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


def anchor(r):
    return rigs[r].matrix_world@head[r].matrix
def keys(r):
    return bodies[r].data.shape_keys.key_blocks
def values(r):
    k=bodies[r].data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return np.array([float(k["!ex-"+n].value) for n in mapping])
def local(p,m):
    return np.array([tuple(m@Vector(v)) for v in p])
# Capture original corrected oral geometry in the moving head's coordinate frame.
library={r:[] for r in roles};old={r:[] for r in roles}
meshes={};topology={}
update(2)
rest_anchor={r:anchor(r).copy() for r in roles}
rest_basis={r:{b.name:b.matrix_basis.copy() for b in rigs[r].pose.bones} for r in roles}
rest_matrix={r:rigs[r].matrix_world.copy() for r in roles}
rest_points={r:geometry(bodies[r])[0] for r in roles}
for r in roles:
    for o in original[r]:
        e=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh=bpy.data.meshes.new_from_object(e,preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get())
        assert len(mesh.vertices)==len(geometry(o)[0])
        meshes[o.name]=mesh
for f in range(1,186):
    update(f*2)
    for r in roles:
        old[r].append(values(r))
        inv=anchor(r).inverted()
        poses=[]
        for o in original[r]:
            g=geometry(o)
            if f==1:topology[o.name]=g[3]
            assert topology[o.name]==g[3],o.name
            poses.append(local(g[0],inv))
        library[r].append(poses)
old={r:np.array(v) for r,v in old.items()}
# Freeze the actual accepted initial body pose for this facial-only experiment.
# The source file is immutable; no changes are made to its original actions.
update(2)
for r,rig in rigs.items():
    ad=rig.animation_data
    assert ad and not any(not t.mute for t in ad.nla_tracks)
    ad.action=None
    rig.matrix_world=rest_matrix[r]
    for name,m in rest_basis[r].items():rig.pose.bones[name].matrix_basis=m
bpy.context.view_layer.update()
for r in roles:
    assert np.max(np.linalg.norm(geometry(bodies[r])[0]-rest_points[r],axis=1))<1e-5
    assert np.max(np.abs(np.array(anchor(r))-np.array(rest_anchor[r])))<1e-5
# Generate bounded facial curves from six new independent upstream source files.
# Use the original shape keys and preserve their existing corrective and accessory drivers.
plan={r:np.tile(old[r][0],(720,1)) for r in roles}
for r in roles:
    plan[r][:,0]=.03
    for j in range(1,4):plan[r][:,j]=old[r][0,j]
speech=[None]*720
for line in timeline["lines"]:
    r=line["role"]
    if trio and r=="Pip":
        for f in range(line["start"],line["end"]+1):
            assert speech[f-1] is None;speech[f-1]=r
        continue
    assert r in roles
    face=audio/line["face"]
    assert hashlib.sha256(face.read_bytes()).hexdigest()==line["face_sha256"]
    data=json.loads(face.read_text());assert data["fps"]==60 and data["qa"]["ok"]
    for f in range(line["start"],line["end"]+1):
        assert speech[f-1] is None;speech[f-1]=r
        at=(f-line["start"])*60/24
        for j,n in enumerate(mapping):
            v=np.array(data["curves"][n],dtype=np.float64)
            assert len(v)==data["frames"] and np.isfinite(v).all()
            plan[r][f-1,j]=np.interp(at,np.arange(len(v)),v)
if trio:
    assert speech==[x["speaker"] for x in timeline["cues"]]
# Restrict to the previously sampled expression range for this first candidate.
# Count all clipped frames/values so this is not confused with exact source reproduction.
chosen={};targets={}
weight=np.array([4.,1.,1.,1.,.5,.5])
for r in roles:
    lo,hi=old[r].min(0),old[r].max(0)
    target=np.clip(plan[r],lo,hi)
    change=np.abs(target-plan[r])
    report["roles"][r]={"source_ranges":{n:[float(lo[j]),float(hi[j])] for j,n in enumerate(mapping)},
                         "clipped_values":int(np.count_nonzero(change>1e-6)),
                         "max_clip":float(change.max())}
    # Match the mouth configuration; do not use old dialogue time or eye motion.
    distance=np.linalg.norm((target[:,None,:6]-old[r][None,:,:6])*weight[None,None,:],axis=2)
    indices=np.argmin(distance,axis=1)
    chosen[r]=indices;targets[r]=target
    report["roles"][r]["mouth_pose_match_max_weighted_error"]=float(distance.min(1).max())
    report["roles"][r]["mouth_pose_match_mean_weighted_error"]=float(distance.min(1).mean())
    report["roles"][r]["unique_library_poses"]=int(len(set(indices)))
save()
s.frame_start=1;s.frame_end=720;s.render.fps=24;s.render.fps_base=1
for marker in list(s.timeline_markers):s.timeline_markers.remove(marker)
expected_cameras={}
for shot in timeline["shots"]:
    view=shot["view"]
    camera_name=shot["camera"]
    if trio:
        assert view in ("wide","Alex","Emma","Pip")
        assert camera_name=={"wide":"Layout.TrioWide","Alex":"Layout.AlexSolo","Emma":"Layout.EmmaSolo","Pip":"Layout.PipSolo"}[view]
        # Human-only diagnostic: Pip and wide shots use the existing human two-shot.
        # The original trio director timeline is never rewritten.
        view="dual" if view in ("wide","Pip") else view
        camera_name={"dual":"Camera.001","Alex":"Dialogue_CU_Alex","Emma":"Dialogue_CU_Emma"}[view]
    cam=bpy.data.objects[camera_name]
    m=s.timeline_markers.new("Story_"+str(shot["start"]),frame=shot["start"]);m.camera=cam
    for f in range(shot["start"],shot["end"]+1):
        assert f not in expected_cameras;expected_cameras[f]=(camera_name,view)
assert sorted(expected_cameras)==list(range(1,721))
prefs=bpy.context.preferences.edit
old_interp=prefs.keyframe_new_interpolation_type
prefs.keyframe_new_interpolation_type="LINEAR"
oral={}
try:
    for r in roles:
        k=bodies[r].data.shape_keys
        ad=k.animation_data
        assert ad and not any(not t.mute for t in ad.nla_tracks)
        before_drivers=[(x.data_path,x.driver.expression) for x in ad.drivers]
        all_rest={v.name:float(v.value) for v in k.key_blocks if v.name.startswith("!ex-")}
        ad.action=None
        for n,v in all_rest.items():k.key_blocks[n].value=v
        for f,row in enumerate(targets[r],1):
            for n,v in zip(mapping,row):
                b=k.key_blocks["!ex-"+n];b.value=float(v)
                b.keyframe_insert("value",frame=f,group="Story dialogue")
        assert [(x.data_path,x.driver.expression) for x in ad.drivers]==before_drivers
        # Rebuild oral meshes from the evaluated topology/materials of the accepted
        # candidates. The pose library is transformed into the frozen head anchor.
        oral[r]=[]
        ids=sorted(set(int(i) for i in chosen[r]))
        for j,source in enumerate(original[r]):
            mesh=meshes[source.name]
            name=r+(".story_teeth" if j==0 else ".story_tongue")
            ob=bpy.data.objects.new(name,mesh);s.collection.objects.link(ob)
            assert mesh.shape_keys is None
            def world_pose(i):return local(library[r][i][j],rest_anchor[r])
            base_id=ids[0]
            base=world_pose(base_id)
            mesh.vertices.foreach_set("co",base.ravel())
            mesh.update()
            ob.shape_key_add(name="Basis")
            ks={}
            for i in ids[1:]:
                b=ob.shape_key_add(name=f"Library_{i+1:03d}",from_mix=False)
                b.data.foreach_set("co",world_pose(i).ravel())
                b.value=0;b.keyframe_insert("value",frame=1)
                ks[i]=b
            # Sparse one-hot changes with a linear transition between integers.
            prev=None
            for f,i in enumerate(chosen[r],1):
                i=int(i)
                if i==prev:continue
                if prev in ks:
                    b=ks[prev];b.value=1;b.keyframe_insert("value",frame=f-1)
                    b.value=0;b.keyframe_insert("value",frame=f)
                if i in ks:
                    b=ks[i]
                    if f>1:b.value=0;b.keyframe_insert("value",frame=f-1)
                    b.value=1;b.keyframe_insert("value",frame=f)
                prev=i
            source.hide_render=True;source.hide_viewport=True
            oral[r].append(ob)
finally:prefs.keyframe_new_interpolation_type=old_interp
# Blender 5 keyframe_insert may ignore the preferences interpolation setting.
# Only new chapter-two shape-key actions are explicitly linearized.
if chapter2:
    curve_rows=[]
    for r in roles:
        for label,k in [(r,bodies[r].data.shape_keys)]+[(o.name,o.data.shape_keys) for o in oral[r]]:
            ad=k.animation_data
            assert ad and ad.action and ad.action_slot
            curves=[]
            for layer in ad.action.layers:
                for strip in layer.strips:
                    if strip.type=="KEYFRAME":
                        bag=strip.channelbag(ad.action_slot)
                        if bag:curves.extend(bag.fcurves)
            assert curves
            count=0;nonlinear=0
            for fc in curves:
                assert fc.data_path.startswith('key_blocks["') and fc.data_path.endswith('"].value')
                for key in fc.keyframe_points:
                    count+=1;nonlinear+=int(key.interpolation!="LINEAR")
                    key.interpolation="LINEAR"
                fc.update()
                assert all(key.interpolation=="LINEAR" for key in fc.keyframe_points)
            curve_rows.append({"object":label,"curves":len(curves),"keys":count,"original_non_linear_keys":nonlinear})
    report["explicit_linear_shape_key_actions"]=curve_rows
    report["source_pose_blend_sha256"]=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()
    report["motion_naturalness_approved"]=False
    report["new_asset_accepted"]=False
    report["original_rigidity_gate_pass"]=False
    report["original_zero_overlap_gate_waived"]=False
    save()
# Validate candidate at all 720 integer frames. Contacts are not signed depths.
# Historical oral thresholds are retained as a separate acceptance gate.
roles_mesh={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
            "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
cross=[(a,b) for a in roles_mesh["Alex"] for b in roles_mesh["Emma"]]
own=[(ns[i],ns[0]) for ns in roles_mesh.values() for i in (1,2)]
peaks={r:np.zeros(3,dtype=int) for r in roles}
totals={r:np.zeros(3,dtype=int) for r in roles}
contact_totals={a+" vs "+b:0 for a,b in cross+own}
max_curve_error=0.;max_oral_error=0.;max_head_error=0.
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
visible={r:[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(r)] for r in roles}
assert sum(map(len,visible.values()))==16
close_count=0;intrusions=0;head_failures=0
for f in range(1,721):
    update(f*2);cam=s.camera;camera_name,view=expected_cameras[f]
    assert cam.name==camera_name,(f,cam.name,camera_name)
    gs={n:geometry(bpy.data.objects[n]) for ns in roles_mesh.values() for n in ns}
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in cross+own}
    for k,v in cs.items():contact_totals[k]+=v
    row={"frame":f,"camera":cam.name,"view":view,"speaker":speech[f-1],"contacts":cs,"roles":{}}
    for r in roles:
        value=values(r)
        max_curve_error=max(max_curve_error,float(np.abs(value-targets[r][f-1]).max()))
        max_head_error=max(max_head_error,float(np.abs(np.array(anchor(r))-np.array(rest_anchor[r])).max()))
        g=[geometry(o) for o in oral[r]]
        idx=int(chosen[r][f-1])
        for j,q in enumerate(g):
            expected=local(library[r][idx][j],rest_anchor[r])
            assert q[0].shape==expected.shape
            max_oral_error=max(max_oral_error,float(np.linalg.norm(q[0]-expected,axis=1).max()))
        c=[contacts(gs[r],g[0])[0],contacts(g[0],g[1])[0],contacts(gs[r],g[1])[0]]
        peaks[r]=np.maximum(peaks[r],c);totals[r]+=c
        row["roles"][r]={"jaw":float(value[0]),"library_frame":idx+1,"oral":c}
        if view in ("dual",r):
            body=gs[r][0];top=body[:,2].max();h=top-body[:,2].min()
            hair=gs[roles_mesh[r][1]][0]
            p=np.concatenate([body[body[:,2]>=top-.16*h],hair[hair[:,2]>=top-.16*h]])
            ndc=np.array([tuple(world_to_camera_view(s,cam,Vector(tuple(v)))) for v in p])
            lo,hi=ndc.min(0),ndc.max(0)
            if lo[0]<=.015 or lo[1]<=.015 or hi[0]>=.985 or hi[1]>=.985 or lo[2]<=0:head_failures+=1
    if view!="dual":
        close_count+=1
        other=next(r for r in roles if r!=view)
        # Conservative projected AABB test of the other actor's visible triangles.
        B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        cx,cy,_=B@np.array(cam.matrix_world.translation);w=float(cam.data.ortho_scale);hh=w*9/16/2
        for o in visible[other]:
            ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
            try:
                m.calc_loop_triangles()
                p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices])@B.T
                t=np.array([tuple(t.vertices) for t in m.loop_triangles])
                lo=p[t].min(1);hi=p[t].max(1)
                intrusions+=int(np.count_nonzero((lo[:,0]<=cx+w/2)&(hi[:,0]>=cx-w/2)&(lo[:,1]<=cy+hh)&(hi[:,1]>=cy-hh)))
            finally:ev.to_mesh_clear()
    report["frames"].append(row)
    if f%120==0:
        save();print("STORY_FACE_PROGRESS",f,flush=True)
assert len(report["frames"])==720
assert max_curve_error<1e-5 and max_oral_error<1e-5 and max_head_error<1e-5,(max_curve_error,max_oral_error,max_head_error)
speech_checks=[]
for line in human_lines:
    r=line["role"];other=next(x for x in roles if x!=r)
    rows=report["frames"][line["start"]-1:line["end"]]
    active=max(x["roles"][r]["jaw"] for x in rows)
    passive=max(x["roles"][other]["jaw"] for x in rows)
    assert active>.2 and passive<.1,(r,line["start"],active,passive)
    speech_checks.append({"role":r,"start":line["start"],"active_peak":active,"passive_peak":passive})
if trio:
    robot_speech_checks=[]
    for line in timeline["lines"]:
        if line["role"]!="Pip":continue
        rows=report["frames"][line["start"]-1:line["end"]]
        passive={r:max(x["roles"][r]["jaw"] for x in rows) for r in roles}
        assert all(v<.1 for v in passive.values()),(line["start"],passive)
        robot_speech_checks.append({"role":"Pip","start":line["start"],"end":line["end"],"human_jaw_peaks":passive})
    assert len(robot_speech_checks)==2
    silent_rows=[x for x in report["frames"] if x["speaker"] is None]
    silent_peaks={r:max(x["roles"][r]["jaw"] for x in silent_rows) for r in roles}
    assert all(v<.1 for v in silent_peaks.values())
    report.update({"story_id":timeline["story_id"],"source_timeline_sha256":ar["timeline_sha256"],
                   "source_audio_sha256":ar["audio_sha256"],"robot_speech_checks":robot_speech_checks,
                   "silent_human_jaw_peaks":silent_peaks,"human_only_diagnostic":True,
                   "robot_integrated":False,"director_timeline_rewritten":False})
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
report.update({"curve_error":max_curve_error,"oral_geometry_error":max_oral_error,"head_pose_error":max_head_error,
               "oral_totals":{r:totals[r].tolist() for r in roles},"oral_peaks":{r:peaks[r].tolist() for r in roles},
               "historical_oral_peak_limits":limits,"contact_totals":contact_totals,"head_framing_failures":head_failures,
               "closeup_checks":close_count,"possible_other_triangles":intrusions,"speech_checks":speech_checks})
report["oral_gate_pass"]=all(np.all(peaks[r]<=limits[r]) for r in roles)
report["cross_gate_pass"]=all(contact_totals[a+" vs "+b]==0 for a,b in cross)
report["framing_gate_pass"]=head_failures==0 and intrusions==0
if chapter2:
    report["half_frames"]=[]
    half_peaks={r:np.zeros(3,dtype=int) for r in roles}
    half_totals={r:np.zeros(3,dtype=int) for r in roles}
    half_cross=0;half_head=0.
    for tick in range(3,1440,2):
        update(tick);f=tick//2
        assert s.camera.name==expected_cameras[f][0]
        gs={n:geometry(bpy.data.objects[n]) for ns in roles_mesh.values() for n in ns}
        cx=sum(contacts(gs[a],gs[b])[0] for a,b in cross);half_cross+=cx
        row={"frame":tick/2,"camera":s.camera.name,"cross_triangle_pairs":cx,"roles":{}}
        for r in roles:
            g=[geometry(o) for o in oral[r]]
            c=[contacts(gs[r],g[0])[0],contacts(g[0],g[1])[0],contacts(gs[r],g[1])[0]]
            half_peaks[r]=np.maximum(half_peaks[r],c);half_totals[r]+=c
            error=float(np.abs(np.array(anchor(r))-np.array(rest_anchor[r])).max());half_head=max(half_head,error)
            row["roles"][r]={"oral":c,"jaw":float(values(r)[0]),"head_error":error}
        report["half_frames"].append(row)
        if f%120==0:save();print("TRIO_CHAPTER2_HALF",tick/2,flush=True)
    assert len(report["half_frames"])==719 and half_head<1e-5
    report.update({"half_sample_count":719,"half_cross_triangle_pairs":half_cross,"half_cross_gate_pass":half_cross==0,
        "half_head_error":half_head,"half_oral_peaks":{r:half_peaks[r].tolist() for r in roles},
        "half_oral_totals":{r:half_totals[r].tolist() for r in roles},
        "half_historical_oral_gate_pass":all(np.all(half_peaks[r]<=limits[r]) for r in roles),
        "raw_oral_zero_pass":all(not np.any(peaks[r]) and not np.any(half_peaks[r]) for r in roles)})
    save()
# Even if diagnostic measurements pass, a new moving jaw/tongue and subframe
# validation are still required. Never label this a render-ready scene.
report["limitations"]="Frozen original first-frame body pose; bounded source facial curves and nearest old corrected oral pose, linear shape interpolation between samples, not a reusable jaw rig. Historical oral peak gates reported separately; no half-frame, tooth rigidity at subframes, hand motion, full animation or phoneme acceptance."
if trio:
    report["limitations"]+=" Human-only trio dialogue source diagnostic; four human turns, both humans passive during two Pip turns. Pip mesh, final trio cameras, oral half-frame/rigidity gates, gestures and render-ready integration not yet implemented."
if chapter2:
    report["limitations"]="Second chapter human-only retarget from the immutable original pose library. Explicit linear new shape-key actions; all 720 integer and 719 half-frame raw oral samples and body/hair/clothing cross-person proxy checked. Historical peak limits are reported, not proof of zero oral contacts, signed clearance, full self-collision, rigidity, continuous collision, phoneme synchronization or artistic approval. Pip not integrated, original trio timeline unchanged. No production approval."
save()
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=True;s.cycles.seed=19
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.use_file_extension=True
for line in timeline["lines"]:
    r=line["role"]
    start=line["start"]+6;end=line["end"]
    f=(start+end)//2 if trio and r=="Pip" else max(range(start,end+1),key=lambda i:report["frames"][i-1]["roles"][r]["jaw"])
    update(f*2);assert s.camera.name==expected_cameras[f][0]
    path=out/f"speech-{f:03d}-{r}.png";s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True);assert path.stat().st_size>0
    report["renders"].append({"frame":f,"role":r,"camera":s.camera.name})
update(2);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"story30-face-diagnostic.blend"))
if trio:
    report["candidate_blend_sha256"]=hashlib.sha256((out/"story30-face-diagnostic.blend").read_bytes()).hexdigest()
    for row in report["renders"]:
        path=out/f'speech-{row["frame"]:03d}-{row["role"]}.png'
        row["file"]=path.name;row["sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
report["diagnostic_pass"]=True;save()
print("STORY_FACE_RESULT",json.dumps({k:v for k,v in report.items() if k!="frames"}),flush=True)
