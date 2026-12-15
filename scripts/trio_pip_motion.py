"""Retarget validated six-second Pip mechanics to the 30-second dialogue.
Static old human fixtures are retained; no integration with the new human rig.
"""
import bpy,json,hashlib,itertools,math,wave
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
prior=Path("robot/trio-collision-candidate.blend")
src=json.loads(Path("robot/report.json").read_text())
story=Path("story");t=json.loads((story/"timeline.json").read_text());ar=json.loads((story/"report.json").read_text())
assert sha(prior)==sha(bpy.data.filepath)==src["blend_sha256"]
assert src["diagnostic_pass"] and src["sampled_robot_nonattachment_gate_pass"] and src["sampled_cross_surface_gate_pass"]
assert src["sample_count"]==287 and src["elbow_repair"]["selected_cap_degrees"]==55
assert ar["diagnostic_pass"] and ar["exact_pcm_verified"]
assert sha(story/"timeline.json")==ar["timeline_sha256"] and sha(story/"dialogue.wav")==ar["audio_sha256"]
chapter2=t["story_id"]=="small_steps_trio_060_part2"
assert t["story_id"] in ("small_steps_trio_030","small_steps_trio_060_part2")
assert (t["frames"],t["fps"],t["sample_rate"])==(720,24,24000)
assert ar["story_id"]==t["story_id"]
if chapter2:
    assert ar["robot_open_frames"]==66 and ar["robot_wrong_speaker_open_frames"]==0
    assert [(l["start"],l["end"]) for l in t["lines"] if l["role"]=="Pip"]==[(253,305),(613,684)]
assert [l["role"] for l in t["lines"]]==["Alex","Emma","Pip"]*2 and len(t["cues"])==720
with wave.open(str(story/"dialogue.wav"),"rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,24000,720000)
    pcm=np.frombuffer(w.readframes(720000),dtype="<i2")
rms=np.sqrt(np.mean((pcm.reshape(720,1000).astype(np.float64)/32768)**2,axis=1))
for i,c in enumerate(t["cues"],1):
    idx=next((j for j,l in enumerate(t["lines"]) if l["start"]<=i<=l["end"]),None)
    role=t["lines"][idx]["role"] if idx is not None else None
    expected="open" if role=="Pip" and rms[i-1]>=t["lines"][idx]["rms_threshold"] else "neutral"
    # Match the immutable audio compiler's final silent smile window.
    if role is None and i>t["lines"][-1]["end"] and i<t["frames"]-3:
        expected="smile"
    assert c["frame"]==i and c["line"]==idx and c["speaker"]==role and c["robot_state"]==expected,(i,idx,role,expected,c)
    assert abs(c["rms"]-rms[i-1])<1e-10,(i,"PCM RMS mismatch")
state_counts={state:sum(c["robot_state"]==state for c in t["cues"]) for state in ("neutral","open","smile")}
assert state_counts==({"neutral":622,"open":66,"smile":32} if chapter2 else {"neutral":609,"open":69,"smile":42})
assert [c["frame"] for c in t["cues"] if c["robot_state"]=="smile"]==list(range(685 if chapter2 else 675,717))
assert all(c["speaker"] is None for c in t["cues"] if c["robot_state"]=="smile")
print("TRIO_PIP_AUDIO_VERIFIED",json.dumps(state_counts),flush=True)
s=bpy.context.scene
assert (s.frame_start,s.frame_end,s.render.fps,s.render.fps_base)==(1,144,24,1)
names=["Robot.HeadPivot","Robot.Shoulder.L","Robot.Shoulder.R","Robot.Elbow.L","Robot.Elbow.R"]
mouth_names=["Robot.Mouth."+x for x in ("neutral","open","smile")]
# Retain the full accepted 144-frame mechanical cycle at native speed twice,
# aligned around the two actual Pip speech intervals. Idle uses endpoint poses.
starts=(229,577); ends=tuple(x+143 for x in starts)
for start,end,line in zip(starts,ends,[l for l in t["lines"] if l["role"]=="Pip"]):
    assert start<=line["start"]<=line["end"]<=end
def mapped(tick):
    for a,b in zip(starts,ends):
        if a*2<=tick<=b*2:return tick-2*a+2
    return 2 if tick<starts[0]*2 else 288
def get():
    robot=sorted([o for o in s.objects if o.type=="MESH" and o.name.startswith("Robot.")],key=lambda x:x.name)
    fixture=sorted([o for o in s.objects if o.type=="MESH" and o.name.startswith(("Layout.Alex","Layout.Emma"))],key=lambda x:x.name)
    env=[bpy.data.objects[n] for n in ("Layout.StudioFloor","Layout.StudioBackdrop")]
    assert len(robot)==27 and len(fixture)==16
    return robot,fixture,env
robot,fixture,env=get()
pivots=[bpy.data.objects[n] for n in names]
mouths=[bpy.data.objects[n] for n in mouth_names]
elbow=bpy.data.objects["Robot.Elbow.L"]
def limit_check():
    l=bpy.data.objects["Robot.Elbow.L"].constraints["Pip.LeftElbow.SampledClearanceLimit"]
    assert l.type=="LIMIT_ROTATION" and l.owner_space=="LOCAL" and l.use_limit_y and not l.use_limit_x and not l.use_limit_z and abs(l.max_y-math.radians(55))<1e-6
limit_check()
allow={tuple(x["pair"]):x["reason"] for x in src["attachment_allowlist"]}
assert all(tuple(sorted(k))==k for k in allow)
def at(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=h*.5);bpy.context.view_layer.update()
def matrices(objects):
    dg=bpy.context.evaluated_depsgraph_get()
    return {o.name:np.array(o.evaluated_get(dg).matrix_world).tolist() for o in objects}
def signature(m):return hashlib.sha256(json.dumps(m,sort_keys=True).encode()).hexdigest()
def mesh_hash(o):
    return hashlib.sha256(repr(([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])).encode()).hexdigest()
def geo(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        tr=[tuple(x.vertices) for x in m.loop_triangles]
        assert len(p) and tr and np.isfinite(p).all()
        return p,p.min(0),p.max(0),BVHTree.FromPolygons([Vector(v) for v in p],tr,all_triangles=True,epsilon=0.)
    finally:ev.to_mesh_clear()
def hits(a,b):
    if np.any(a[2]<b[1]) or np.any(b[2]<a[1]):return 0
    return len(a[3].overlap(b[3]))
def action_signature(o):
    ad=o.animation_data;action=ad.action;slot=ad.action_slot
    curves=[fc for layer in action.layers for strip in layer.strips if strip.type=="KEYFRAME" for bag in strip.channelbags if bag.slot_handle==slot.handle for fc in bag.fcurves]
    assert len(curves)==3 and all(fc.data_path=="rotation_euler" for fc in curves)
    return signature({str(fc.array_index):[(tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),k.interpolation,k.handle_left_type,k.handle_right_type) for k in fc.keyframe_points] for fc in curves})
# Preserve original action datablocks and their complete keys/handles.
source_actions={o.name:(o.animation_data.action,o.animation_data.action_slot,action_signature(o)) for o in pivots}
assert all(o.rotation_mode=="XYZ" and not any(not tr.mute for tr in o.animation_data.nla_tracks) for o in pivots)
local={o.name:mesh_hash(o) for o in robot+fixture+env}
base={};raw={}
for tick in range(2,289):
    at(tick);m=matrices(robot)
    assert signature(m)==src["samples"][tick-2]["robot_matrix_hash"],(tick,"source matrix hash")
    base[tick]=m;raw[tick]={o.name:tuple(o.rotation_euler) for o in pivots}
assert max(abs(a-b) for n in names for a,b in zip(raw[2][n],raw[288][n]))<1e-6
at(2)
static={o.name:geo(o) for o in fixture+env}
static_hash={n:hashlib.sha256(g[0].tobytes()).hexdigest() for n,g in static.items()}
static_matrices=matrices(fixture+env)
assert all(not o.animation_data and not o.constraints and not o.modifiers and o.data.shape_keys is None for o in fixture+env)
floor_top=static["Layout.StudioFloor"][2][2]
for o in pivots:
    o.animation_data.action=None
# New action curves are sampled from the accepted native integer rotation
# values; LINEAR reproduces the old half-frame interpolation. Keep old elbow
# constraint; verify evaluated matrices at every target integer/half frame.
prefs=bpy.context.preferences.edit;old=prefs.keyframe_new_interpolation_type
s.frame_end=720
try:
    prefs.keyframe_new_interpolation_type="LINEAR"
    for f in range(1,721):
        for o in pivots:
            o.rotation_euler=raw[mapped(f*2)][o.name]
            o.keyframe_insert("rotation_euler",frame=f,group="Pip retarget")
    prefs.keyframe_new_interpolation_type="CONSTANT"
    for o in mouths:o.animation_data_clear()
    for f,c in enumerate(t["cues"],1):
        for o in mouths:
            o.hide_render=o.name!="Robot.Mouth."+c["robot_state"]
            o.keyframe_insert("hide_render",frame=f)
finally:prefs.keyframe_new_interpolation_type=old
for o in pivots:
    new_action=o.animation_data.action;new_slot=o.animation_data.action_slot
    source_action,source_slot,expected=source_actions[o.name]
    assert new_action!=source_action
    o.animation_data.action=source_action;o.animation_data.action_slot=source_slot
    assert action_signature(o)==expected
    o.animation_data.action=new_action;o.animation_data.action_slot=new_slot
# This is a fixture, not the final director timeline. Keep camera on Pip.
for marker in list(s.timeline_markers):s.timeline_markers.remove(marker)
s.camera=bpy.data.objects["Layout.PipSolo"]
report={"diagnostic_pass":False,"ready_for_render":False,"human_dialogue_integrated":False,
 "visual_acceptance":False,"phoneme_sync_verified":False,"oral_gate_waived":False,
 "story_id":t["story_id"],"source_blend_sha256":sha(prior),"timeline_sha256":ar["timeline_sha256"],
 "audio_sha256":ar["audio_sha256"],"motion_windows":[list(x) for x in zip(starts,ends)],
 "source_action_signatures":{n:v[2] for n,v in source_actions.items()},"samples":[],
 "attachment_allowlist":src["attachment_allowlist"]}
if chapter2:
    report.update({"source_audio_report_sha256":sha(story/"report.json"),"pcm_rms_verified":True,"original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"new_asset_accepted":False,"motion_naturalness_approved":False,"continuous_collision_verified":False,"pip_speech_intervals":[[l["start"],l["end"]] for l in t["lines"] if l["role"]=="Pip"]})
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
cache={}
def verify(tick,robot,fixture,env):
    at(tick);m=matrices(robot);target=base[mapped(tick)]
    drift=max(float(np.abs(np.array(m[n])-np.array(target[n])).max()) for n in m)
    assert drift<1e-6,(tick,"mechanical drift",drift)
    actual=[o for o in robot if not o.hide_render];state=t["cues"][tick//2-1]["robot_state"]
    assert len(actual)==25 and [o.name for o in actual if o.name in mouth_names]==["Robot.Mouth."+state]
    assert {o.name for o in s.objects if o.type=="MESH" and not o.hide_render}=={o.name for o in actual+fixture+env}
    assert s.camera.name=="Layout.PipSolo"
    assert matrices(fixture+env)==static_matrices
    key=(signature(m),state)
    if key not in cache:
        rg={o.name:geo(o) for o in actual}
        unexpected=[];attached=0;nonattached=0
        for a,b in itertools.combinations(sorted(rg),2):
            n=hits(rg[a],rg[b])
            if (a,b) in allow:attached+=1
            else:
                nonattached+=1
                if n:unexpected.append([a,b,n])
        cross=sum(hits(g,static[o.name]) for g in rg.values() for o in fixture+env)
        floor_gap=min(float(g[1][2])-floor_top for g in rg.values())
        cam=s.camera;assert cam.data.type=="ORTHO"
        B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        w=float(cam.data.ortho_scale);margin=1.
        for g in rg.values():
            p=g[0];q=(p-np.array(cam.matrix_world.translation))@B.T
            xy=np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16)))
            ref=world_to_camera_view(s,cam,Vector(p[0]))
            assert abs(ref.x-xy[0,0])<1e-5 and abs(ref.y-xy[0,1])<1e-5
            assert (-q[:,2]>cam.data.clip_start).all() and (-q[:,2]<cam.data.clip_end).all()
            margin=min(margin,float(xy.min()),float(1-xy.max()))
        cache[key]={"unexpected":unexpected,"fixture_environment_overlaps":cross,
            "nonattachment_pairs":nonattached,"attachment_pairs":attached,
            "floor_gap":floor_gap,"solo_margin":margin}
    data=cache[key]
    assert not data["unexpected"] and data["fixture_environment_overlaps"]==0,(tick,data)
    assert data["floor_gap"]>=-1e-6 and data["solo_margin"]>.035
    return {"frame":tick/2,"source_frame":mapped(tick)/2,"state":state,"speaker":t["cues"][tick//2-1]["speaker"],"matrix_drift":drift,**data}
for tick in range(2,1441):
    report["samples"].append(verify(tick,robot,fixture,env))
    if tick%120==0:save();print("TRIO_PIP_MOTION_PROGRESS",tick/2,flush=True)
assert all(mesh_hash(o)==local[o.name] for o in robot+fixture+env)
assert len(report["samples"])==1439
assert all(x["state"]!="open" or x["speaker"]=="Pip" for x in report["samples"])
limit_check()
at(2);blend=out/"trio-pip-motion-fixture.blend";bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
robot,fixture,env=get();limit_check()
assert all(mesh_hash(o)==local[o.name] for o in robot+fixture+env)
assert matrices(fixture+env)==static_matrices
assert all(hashlib.sha256(geo(o)[0].tobytes()).hexdigest()==static_hash[o.name] for o in fixture+env)
cache.clear()
for tick in range(2,1441):
    actual=verify(tick,robot,fixture,env)
    assert actual==report["samples"][tick-2],(tick,"reload mismatch")
report.update({"diagnostic_pass":True,"sample_count":1439,"reload_checks":1439,"open_frames":state_counts["open"],
 "wrong_speaker_open_frames":0,"state_counts":state_counts,"max_matrix_drift":max(x["matrix_drift"] for x in report["samples"]),
 "nonattachment_gate_pass":True,"static_fixture_gate_pass":True,"blend_sha256":sha(blend),
 "limitations":"Two native-speed 144-frame motion cycles aligned around Pip turns; repeated motion, energy-only mouth states, old static human fixture, fixed Pip camera. Not integrated with moving humans, no final trio cameras, no continuous collision or listening/visual/phoneme acceptance. Human tooth clearance remains unresolved; no render permission."})
if chapter2:
    assert sha(story/"report.json")==report["source_audio_report_sha256"]
    report["limitations"]+=" Chapter two mouth states recomputed from its own verified PCM; source mechanical windows reused at native speed, not claimed as new choreography. Old human fixture only; no claim that the chapter-two clearance candidate is integrated."
assert sha(prior)==report["source_blend_sha256"] and sha(story/"timeline.json")==report["timeline_sha256"] and sha(story/"dialogue.wav")==report["audio_sha256"]
save()
print("TRIO_PIP_MOTION_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
