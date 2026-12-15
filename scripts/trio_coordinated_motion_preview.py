"""Six-second comparable motion/audio diagnostic from the frozen coordinated-arm scene.
Three exact two-second source windows; no scene changes or production approval.
"""
import bpy,json,hashlib,math,wave,subprocess
from pathlib import Path
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
frames=Path("preview-frames").resolve();frames.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("coordinated/trio-arm-coordinated-diagnostic.blend")
coordinated=read("coordinated/report.json")
ivory=read("ivory/report.json")
prior=read("prior-preview/report.json")
t=read("story/timeline.json")
assert sha(source)==sha(bpy.data.filepath)==coordinated["blend_sha256"]
assert coordinated["diagnostic_pass"] and coordinated["candidate_saved"] and coordinated["explicit_target_key_write"]
assert coordinated["sample_count"]==coordinated["exact_trial_matches"]==coordinated["exact_keyed_matches"]==coordinated["exact_reloaded_state_matches"]==len(coordinated["samples"])==1439
assert coordinated["selected_bones"]=={"Alex":"upperarm01.R","Emma":"lowerarm01.R"} and coordinated["selected_degrees"]=={"Alex":.75,"Emma":1.5}
assert all(x["pass"] and x["protected_mesh_pass"] and x["cross_pair_checks"]==464 and x["cross_triangle_pairs"]==x["environment_triangle_pairs"]==0 and all(v==[0,0,0] for v in x["raw_oral"].values()) and x["own_contact_pass"] and x["closeup_pass"] for x in coordinated["samples"])
assert not any(coordinated[k] for k in ("ready_for_render","visual_acceptance","motion_naturalness_approved","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
assert len(coordinated["images"])==4
for im in coordinated["images"]:
    p=Path("coordinated")/im["file"];assert p.stat().st_size==im["bytes"] and sha(p)==im["sha256"] and im["camera"]=="Layout.TrioWide"
assert ivory["diagnostic_pass"] and ivory["selected_material"]=="ivory" and prior["diagnostic_pass"] and prior["frame_count"]==144 and prior["duration_seconds"]==6
assert sha("ivory/report.json")==prior["ivory_report_sha256"]
assert sha("story/timeline.json")==coordinated["timeline_sha256"]==ivory["timeline_sha256"]==prior["timeline_sha256"]
assert sha("story/dialogue.wav")==coordinated["audio_sha256"]==ivory["audio_sha256"]==prior["audio_sha256"]
for row in (prior["video"],prior["exact_pcm"]):
    assert sha(Path("prior-preview")/row["file"])==row["sha256"]
assert t["story_id"]=="small_steps_trio_030" and t["fps"]==24 and t["frames"]==720 and t["sample_rate"]==24000
s=bpy.context.scene;roles=("Alex","Emma")
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[r+".independent_dental_diagnostic"] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
def geom(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        return hashlib.sha256(p.tobytes()+f.tobytes()).hexdigest()
    finally:ev.to_mesh_clear()

camera_names=("Layout.TrioWide","Layout.AlexSolo","Layout.EmmaSolo","Layout.PipSolo")
mesh_names=sorted(o.name for o in s.objects if o.type=="MESH" and (not o.hide_render or o.name.startswith("Robot.") or o in old.values()))
assert len(mesh_names)==47,(len(mesh_names),mesh_names)
light_names=sorted(o.name for o in s.objects if o.type=="LIGHT")
assert light_names
def mat_slots(o):
    return [m.name if m else None for m in o.data.materials]
def matrix(o):
    return np.array(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world).tolist()
def full_state(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
    expected=coordinated["samples"][tick-2]
    assert expected["frame"]==tick/2 and s.camera.name==t["cues"][f-1]["camera"]
    meshes={}
    for n in mesh_names:
        o=bpy.data.objects[n]
        # Source teeth are hidden backups. Their unchanged data and transform
        # are checked; render-visible geometry and all robot meshes use the
        # actual evaluated coordinates. Hidden backups remain render-hidden.
        if n in {x.name for x in old.values()}:
            assert o.hide_render
        row={"hash":geom(o),"matrix":matrix(o),"hide_render":bool(o.hide_render),"hide_view":bool(o.hide_get())}
        if n not in {x.name for x in new.values()}:
            row["materials"]=mat_slots(o)
            row["face_material_hash"]=hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest()
        meshes[n]=row
    cameras={n:{"matrix":matrix(bpy.data.objects[n]),"type":bpy.data.objects[n].data.type,
        "ortho_scale":float(bpy.data.objects[n].data.ortho_scale),"shift":[float(bpy.data.objects[n].data.shift_x),float(bpy.data.objects[n].data.shift_y)],
        "clip":[float(bpy.data.objects[n].data.clip_start),float(bpy.data.objects[n].data.clip_end)]} for n in camera_names}
    lights={n:{"matrix":matrix(bpy.data.objects[n]),"energy":float(bpy.data.objects[n].data.energy),"color":list(bpy.data.objects[n].data.color),
        "type":bpy.data.objects[n].data.type,"hide_render":bool(bpy.data.objects[n].hide_render)} for n in light_names}
    visible_names=sorted(o.name for o in s.objects if o.type=="MESH" and not o.hide_render)
    assert len(visible_names)==43 and [n for n in visible_names if n.startswith("Robot.Mouth.")]==["Robot.Mouth."+t["cues"][f-1]["robot_state"]]
    return {"meshes":meshes,"cameras":cameras,"lights":lights,"visible":visible_names,"camera":s.camera.name}
def state_hash(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def material_signature():
    result={}
    for r in roles:
        o=new[r];assert [m.name for m in o.data.materials]==["Diagnostic.ivory","Diagnostic.support"]
        row=[]
        for m,expected in zip(o.data.materials,ivory["candidate_materials"][r]["materials"]):
            n=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
            for name,ref in expected["principled"][0].items():
                v=n.inputs[name];assert v.is_linked==ref["linked"]
                assert np.allclose(np.array(v.default_value),np.array(ref["default"]),rtol=0,atol=1e-6)
            row.append(m.name)
        crown=sum(p.material_index==0 for p in o.data.polygons);support=sum(p.material_index==1 for p in o.data.polygons)
        assert crown==ivory["candidate_materials"][r]["crown_faces"]==3224 and support==ivory["candidate_materials"][r]["support_faces"]==768
        result[r]={"slots":row,"face_material_hash":hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest()}
    return result
material_before=material_signature()
windows=[("Alex",7,54),("Emma",127,174),("Pip",247,294)]
assert all(b-a+1==48 for _,a,b in windows)
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,"new_asset_accepted":False,
"original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"candidate_saved":False,
"source_blend_sha256":sha(source),"coordinated_report_sha256":sha("coordinated/report.json"),"ivory_report_sha256":sha("ivory/report.json"),"prior_preview_report_sha256":sha("prior-preview/report.json"),"prior_video_sha256":prior["video"]["sha256"],"motion_naturalness_approved":False,
"timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),"windows":[],"frames":[],
"material_signature":material_before,"fps":24,"width":640,"height":360,"cycles_samples":12,"sample_rate":24000}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
with wave.open("story/dialogue.wav","rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,24000,720000,"NONE")
    pcm=w.readframes(w.getnframes())
assert len(pcm)==1440000
pieces=[]
for role,a,b in windows:
    cs=t["cues"][a-1:b];assert len(cs)==48
    names=[c["camera"] for c in cs]
    assert names[0]=="Layout.TrioWide" and names[-1]=="Layout."+role+"Solo" and sum(x!=y for x,y in zip(names,names[1:]))==1
    assert all(c["speaker"] in (None,role) for c in cs)
    assert sum(c["speaker"]==role for c in cs)>0
    if role=="Pip":assert any(c["robot_state"]=="open" for c in cs)
    x=(a-1)*1000;y=b*1000
    piece=pcm[x*2:y*2];assert len(piece)==96000;pieces.append(piece)
    report["windows"].append({"role":role,"source_start_frame":a,"source_end_frame":b,
     "preview_start_frame":len(pieces)*48-47,"preview_end_frame":len(pieces)*48,
     "source_pcm_start":x,"source_pcm_end_exclusive":y,"pcm_sha256":hashlib.sha256(piece).hexdigest(),
     "camera_cut_source_frames":[cs[i]["frame"] for i in range(1,48) if names[i]!=names[i-1]],
     "speech_frames":sum(c["speaker"]==role for c in cs)})
audio=out/"preview-exact.wav"
joined=b"".join(pieces)
with wave.open(str(audio),"wb") as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(joined)
with wave.open(str(audio),"rb") as w:
    assert w.getnframes()==144000 and w.readframes(144000)==joined
report["exact_pcm"]={"file":audio.name,"sha256":sha(audio),"sample_count":144000,"pcm_sha256":hashlib.sha256(joined).hexdigest()}
assert report["windows"]==prior["windows"] and report["exact_pcm"]==prior["exact_pcm"]
assert audio.read_bytes()==(Path("prior-preview")/prior["exact_pcm"]["file"]).read_bytes()
report["prior_pcm_byte_identical"]=True
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=12;s.cycles.use_denoising=True
s.cycles.seed=173;s.cycles.use_animated_seed=False
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100
s.render.fps=24;s.render.fps_base=1
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.image_settings.color_depth="8"
s.render.film_transparent=False
assert not s.render.use_border
# Capture the camera at actual render entry, not just at frame_set.
render_events=[]
def render_pre(scene):
    render_events.append((scene.frame_current,scene.camera.name if scene.camera else None))
bpy.app.handlers.render_pre.append(render_pre)
for role,a,b in windows:
    for f in range(a,b+1):
        tick=2*f
        actual=state_hash(full_state(tick));expected=coordinated["samples"][tick-2]
        assert expected["frame"]==f and actual==expected["candidate_hash"],(f,"frozen geometry drift")
        assert material_signature()==material_before
        idx=len(report["frames"])+1
        path=frames/f"{idx:04d}.png";s.render.filepath=str(path)
        render_events.clear()
        bpy.ops.render.render(write_still=True)
        assert render_events==[(f,t["cues"][f-1]["camera"])],(f,render_events,"actual render camera mismatch")
        assert path.is_file() and path.stat().st_size>0
        im=bpy.data.images.load(str(path),check_existing=False)
        try:assert tuple(im.size)==(640,360)
        finally:bpy.data.images.remove(im)
        assert state_hash(full_state(tick))==actual
        cue=t["cues"][f-1]
        report["frames"].append({"preview_frame":idx,"source_frame":f,"role":role,"speaker":cue["speaker"],"camera":cue["camera"],
         "robot_state":cue["robot_state"],"render_camera":render_events[0][1],"scene_hash":actual,"frame_sha256":sha(path)})
        if idx%12==0:save();print("TRIO_MOTION_PREVIEW_PROGRESS",idx,f,flush=True)
bpy.app.handlers.render_pre.remove(render_pre)
assert len(report["frames"])==144 and len(list(frames.glob("*.png")))==144
assert all((a["source_frame"],a["camera"],a["speaker"],a["robot_state"])==(b["source_frame"],b["camera"],b["speaker"],b["robot_state"]) for a,b in zip(report["frames"],prior["frames"]))
# Separate exact WAV accompanies the AAC playback stream; never claim lossy
# encoded audio is bit-identical to PCM. No subtitles over mouth diagnostics.
video=out/"trio-coordinated-motion-diagnostic.mp4"
subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate","24","-start_number","1","-i",str(frames/"%04d.png"),
 "-i",str(audio),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
 "-c:a","aac","-b:a","128k","-ar","24000","-ac","1","-movflags","+faststart",str(video)],check=True)
probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(video)]))
vs=[x for x in probe["streams"] if x["codec_type"]=="video"];au=[x for x in probe["streams"] if x["codec_type"]=="audio"]
assert len(vs)==len(au)==1 and len(probe["streams"])==2
v,a=vs[0],au[0]
assert v["codec_name"]=="h264" and v["width"]==640 and v["height"]==360 and v["avg_frame_rate"]=="24/1" and int(v["nb_read_frames"])==144
assert a["codec_name"]=="aac" and int(a["sample_rate"])==24000 and a["channels"]==1
assert abs(float(v["duration"])-6)<1e-6 and abs(float(a["duration"])-6)<.05 and abs(float(probe["format"]["duration"])-6)<.05
assert abs(float(v.get("start_time",0)))<.001 and abs(float(a.get("start_time",0)))<.001
decoded=subprocess.check_output(["ffmpeg","-v","error","-i",str(video),"-map","0:a:0","-f","s16le","-acodec","pcm_s16le","-"])
assert 144000<=len(decoded)//2<=145024
# Quantify AAC agreement on corresponding samples; not a listening gate.
x=np.frombuffer(joined,dtype="<i2").astype(np.float64);y=np.frombuffer(decoded,dtype="<i2").astype(np.float64)[:len(x)]
corr=float(np.corrcoef(x,y)[0,1]);assert math.isfinite(corr) and corr>.95
assert sha(source)==report["source_blend_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
report.update({"diagnostic_pass":True,"frame_count":144,"duration_seconds":6.0,"exact_scene_state_matches":144,
"video":{"file":video.name,"sha256":sha(video),"bytes":video.stat().st_size,"video_frames":144,"video_duration":float(v["duration"]),
"audio_duration":float(a["duration"]),"decoded_audio_samples":len(decoded)//2,"decoded_audio_correlation":corr},
"limitations":"Three discontinuous 2-second source windows (one per speaker); six seconds total, not the full 30-second story. Original director camera transitions within each window retained. 640x360 12-sample diagnostic only; no production authorization or final visual/listening/phoneme/anatomy approval. Exact source PCM stored separately; MP4 AAC is lossy. All 144 rendered source-frame states match frozen coordinated-arm hashes and actual render-entry cameras match director cues. Exact PCM is byte-identical to the prior six-second preview, same source windows and render settings. Inherits prior sampled geometry, no new collision or continuous-collision proof. No source scene saved or modified."})
save()
print("TRIO_MOTION_PREVIEW_RESULT",json.dumps({k:v for k,v in report.items() if k!="frames"}),flush=True)
