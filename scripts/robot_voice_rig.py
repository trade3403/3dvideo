"""Retarget measured PCM display states onto accepted rigid robot without modifying its motion."""
import bpy,hashlib,json,math,wave
import numpy as np
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
prior=Path("mechanical")
speech=Path("speech")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=json.loads((prior/"report.json").read_text())
audio=json.loads((speech/"audio-report.json").read_text())
t=json.loads((speech/"timeline.json").read_text())
assert source["diagnostic_pass"] and source["sample_count"]==287
assert sha(Path(bpy.data.filepath))==source["blend_sha256"]=="7d6c98e9726b60df83d6943843713a6263bc7e55836bac95cb0d5430d2a098e9"
assert audio["diagnostic_pass"] and audio["voice"]=="am_adam"
assert sha(speech/"dialogue.wav")==audio["audio_sha256"] and sha(speech/"timeline.json")==audio["timeline_sha256"]
assert (t["story_id"],t["frames"],t["fps"],t["sample_rate"])==("robot_pip_006",144,24,24000)
assert len(t["lines"])==2 and len(t["cues"])==144
with wave.open(str(speech/"dialogue.wav"),"rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,24000,144000)
    pcm=np.frombuffer(w.readframes(144000),dtype="<i2")
rms=np.sqrt(np.mean((pcm.reshape(144,1000).astype(np.float64)/32768)**2,axis=1))
for i,x in enumerate(t["cues"]):
    f=i+1;idx=next((j for j,l in enumerate(t["lines"]) if l["start"]<=f<=l["end"]),None)
    expected="open" if idx is not None and rms[i]>=t["lines"][idx]["rms_threshold"] else "neutral"
    if f>t["lines"][-1]["end"] and f<141:expected="smile"
    assert x["frame"]==f and x["line"]==idx and x["state"]==expected
    assert abs(x["rms"]-rms[i])<1e-10
s=bpy.context.scene
assert (s.frame_start,s.frame_end,s.render.fps,s.render.fps_base)==(1,144,24,1)
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(960,540,100)
assert s.render.engine=="CYCLES" and s.cycles.device=="CPU" and s.cycles.samples==16
parts=[bpy.data.objects[n] for n in source["mesh_hashes"]]
mouths={state:bpy.data.objects["Robot.Mouth."+state] for state in ("neutral","open","smile")}
assert len(parts)==27 and all(o in parts for o in mouths.values())
def mesh_hash(ob):
    return hashlib.sha256(repr(([tuple(v.co) for v in ob.data.vertices],[tuple(p.vertices) for p in ob.data.polygons])).encode()).hexdigest()
assert all(mesh_hash(o)==source["mesh_hashes"][o.name] for o in parts)
def at(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=h*.5);bpy.context.view_layer.update()
def snapshot(tick,objects):
    at(tick);dg=bpy.context.evaluated_depsgraph_get()
    matrices={o.name:np.array(o.evaluated_get(dg).matrix_world) for o in objects}
    return matrices
baseline={}
for tick in range(2,289):
    m=snapshot(tick,parts);baseline[tick]=m
    expected=source["samples"][tick-2]
    assert expected["frame"]==tick/2
    assert max(math.dist(m[n][:3,3],p) for n,p in expected["positions"].items())<1e-6
    assert [o.name for o in mouths.values() if not o.hide_render]==[expected["expression"]]
# Only the three mouth visibility channels are replaced; all other action data remain untouched.
for o in mouths.values():
    assert o.animation_data and o.animation_data.action and not o.constraints
    o.animation_data_clear()
prefs=bpy.context.preferences.edit;old=prefs.keyframe_new_interpolation_type
try:
    prefs.keyframe_new_interpolation_type="CONSTANT"
    for f,row in enumerate(t["cues"],1):
        for state,o in mouths.items():
            o.hide_render=state!=row["state"]
            o.keyframe_insert("hide_render",frame=f)
finally:prefs.keyframe_new_interpolation_type=old
report={"diagnostic_pass":False,"visual_acceptance":False,"phoneme_sync_verified":False,
        "listening_verified":False,"human_integration_verified":False,"samples":[],"renders":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2))
save()
def validate(tick,objects):
    m=snapshot(tick,objects)
    drift=max(float(np.abs(m[n]-baseline[tick][n]).max()) for n in m)
    assert drift==0,(tick,"mechanical matrix drift",drift)
    active=[o.name for o in objects if o.name.startswith("Robot.Mouth.") and not o.hide_render]
    expected="Robot.Mouth."+t["cues"][tick//2-1]["state"]
    assert active==[expected],(tick,active,expected)
    margin=1.;z=1e9
    for o in objects:
        if o.hide_render:continue
        for v in o.bound_box:
            p=o.matrix_world@Vector(v);q=world_to_camera_view(s,s.camera,p)
            assert q.z>0
            margin=min(margin,q.x,q.y,1-q.x,1-q.y);z=min(z,p.z)
    assert margin>.035 and z>=-.0001,(tick,margin,z)
    return {"frame":tick/2,"state":expected,"matrix_drift":drift,"camera_margin":margin,"min_bbox_z":z}
for tick in range(2,289):
    report["samples"].append(validate(tick,parts))
assert all(mesh_hash(o)==source["mesh_hashes"][o.name] for o in parts)
chosen=[1]
for i in range(2):
    candidates=[x for x in t["cues"] if x["line"]==i and x["state"]=="open"]
    chosen.append(max(candidates,key=lambda x:x["rms"])["frame"])
chosen.append(next(x["frame"] for x in t["cues"] if x["state"]=="smile"))
assert len(set(chosen))==4
for f in chosen:
    at(2*f);p=out/f"robot-voice-{f:03d}.png";s.render.filepath=str(p)
    bpy.ops.render.render(write_still=True);assert p.stat().st_size>0
    report["renders"].append({"frame":f,"state":t["cues"][f-1]["state"],"file":p.name,"sha256":sha(p)})
at(2);blend=out/"robot-voice-candidate.blend";bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
parts=[bpy.data.objects[n] for n in source["mesh_hashes"]]
assert all(mesh_hash(o)==source["mesh_hashes"][o.name] for o in parts)
reload=[]
for tick in range(2,289):
    actual=validate(tick,parts)
    assert actual==report["samples"][tick-2]
    reload.append(tick/2)
report.update({"diagnostic_pass":True,"frames":144,"sample_count":287,"reload_checks":len(reload),
               "max_mechanical_matrix_drift":0.,"mesh_count":27,
               "open_frames":sum(x["state"]=="open" for x in t["cues"]),
               "silent_open_frames":sum(x["state"]=="open" and x["line"] is None for x in t["cues"]),
               "audio_sha256":audio["audio_sha256"],"timeline_sha256":audio["timeline_sha256"],
               "source_blend_sha256":source["blend_sha256"],"blend_sha256":sha(blend),
               "limitations":"Audio energy only, not phoneme alignment; four diagnostic stills, no full rendered clip, listening, self-collision or human integration."})
save()
print("ROBOT_VOICE_RIG_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
