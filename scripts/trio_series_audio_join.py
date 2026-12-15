"""Exact two-chapter audio/timeline assembly; no rig retarget or video claim."""
import hashlib,json,wave,shutil,math
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
def stamp(f):
    ms=round(f*1000/24);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
out=Path("output")
plan=read(Path("stories/small_steps_trio_540_plan.json"))
assert plan["target_seconds"]==540 and plan["chapter_seconds"]==30 and plan["fps"]==24 and len(plan["chapters"])==18
for i,c in enumerate(plan["chapters"]):
    assert c["number"]==i+1 and c["start_frame"]==720*i+1 and c["end_frame"]==720*(i+1) and c["topic"]
assert all(c["story_id"] is None for c in plan["chapters"][2:])
full=read(Path("full-preview/report.json"));assert full["diagnostic_pass"] and full["frame_count"]==720 and full["duration_seconds"]==30
assert sha(Path("full-preview")/full["video"]["file"])==full["video"]["sha256"]
assert sha(Path("full-preview")/full["exact_pcm"]["file"])==full["audio_sha256"]
shutil.copytree("chapter1",out/"chapter1")
roles=plan["roles"]
timeline={"story_id":"small_steps_trio_060","scene":"trio_studio","fps":24,"frames":1440,"sample_rate":24000,"roles":roles,"lines":[],"shots":[],"cues":[],"chapters":[]}
pieces=[]
for i in range(2):
    d=out/f"chapter{i+1}";t=read(d/"timeline.json");r=read(d/"report.json")
    assert r["diagnostic_pass"] and r["exact_pcm_verified"] and not r["scene_retargeted"] and not r["rendered_video"] and not r["phoneme_sync_verified"]
    assert t["story_id"]==r["story_id"]==plan["chapters"][i]["story_id"]
    assert t["frames"]==r["frames"]==720 and t["fps"]==24 and t["sample_rate"]==24000 and t["slot_frames"]==120 and t["roles"]==roles
    assert sha(d/"timeline.json")==r["timeline_sha256"] and sha(d/"dialogue.wav")==r["audio_sha256"] and sha(d/"dialogue.srt")==r["subtitle_sha256"]
    if i==0:
        assert r["audio_sha256"]==full["audio_sha256"] and r["timeline_sha256"]==full["timeline_sha256"]
        assert (d/"dialogue.wav").read_bytes()==(Path("full-preview")/full["exact_pcm"]["file"]).read_bytes()
    with wave.open(str(d/"dialogue.wav"),"rb") as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,24000,720000,"NONE")
        pcm=w.readframes(720000)
    pieces.append(pcm)
    assert [l["role"] for l in t["lines"]]==["Alex","Emma","Pip"]*2
    assert len(t["shots"])==13 and len(t["cues"])==720
    cursor=0
    for j,l in enumerate(t["lines"]):
        assert l["slot_start"]==120*j+1 and l["slot_end"]==120*(j+1)
        a,b=l["sample_start"],l["sample_end"];assert cursor<=a<b<=720000 and b-a==l["samples"]
        assert not any(pcm[2*cursor:2*a])
        p=d/l["audio"];assert sha(p)==l["audio_sha256"]
        with wave.open(str(p),"rb") as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,24000,b-a)
            assert w.readframes(b-a)==pcm[2*a:2*b]
        row=dict(l);row["chapter"]=i+1
        for k in ("slot_start","slot_end","start","end"):row[k]+=720*i
        for k in ("sample_start","sample_end"):row[k]+=720000*i
        row["audio"]=f"chapter{i+1}/"+l["audio"]
        if l["role"]!="Pip":
            assert sha(d/l["face"])==l["face_sha256"]
            face=read(d/l["face"]);assert face["qa"]["ok"] and face["fps"]==60 and face["frames"]==l["curve_frames"]
            row["face"]=f"chapter{i+1}/"+l["face"]
        timeline["lines"].append(row);cursor=b
    assert not any(pcm[2*cursor:])
    for shot in t["shots"]:
        q=dict(shot);q["start"]+=720*i;q["end"]+=720*i
        if timeline["shots"] and timeline["shots"][-1]["camera"]==q["camera"] and timeline["shots"][-1]["end"]+1==q["start"]:timeline["shots"][-1]["end"]=q["end"]
        else:timeline["shots"].append(q)
    for j,c in enumerate(t["cues"],1):
        assert c["frame"]==j and c["robot_state"]!="open" or (c["frame"]==j and c["speaker"]=="Pip")
        q=dict(c);q["frame"]+=720*i
        if q["line"] is not None:q["line"]+=6*i
        timeline["cues"].append(q)
    timeline["chapters"].append({"number":i+1,"story_id":t["story_id"],"start_frame":720*i+1,"end_frame":720*(i+1),"timeline_sha256":r["timeline_sha256"],"audio_sha256":r["audio_sha256"]})
assert len(timeline["lines"])==12 and len(timeline["shots"])==25 and len(timeline["cues"])==1440
assert [f for s in timeline["shots"] for f in range(s["start"],s["end"]+1)]==list(range(1,1441))
for f,c in enumerate(timeline["cues"],1):
    assert c["frame"]==f and c["camera"]==next(s["camera"] for s in timeline["shots"] if s["start"]<=f<=s["end"])
    if c["line"] is not None:
        l=timeline["lines"][c["line"]];assert l["role"]==c["speaker"] and l["start"]<=f<=l["end"]
    else:assert c["speaker"] is None
    assert c["robot_state"]!="open" or c["speaker"]=="Pip"
wav=out/"dialogue.wav"
with wave.open(str(wav),"wb") as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(b"".join(pieces))
with wave.open(str(wav),"rb") as w:
    assert w.getnframes()==1440000 and w.readframes(720000)==pieces[0] and w.readframes(720000)==pieces[1]
dump(out/"timeline.json",timeline)
(out/"dialogue.srt").write_text("\n".join(f'{i+1}\n{stamp(l["start"]-1)} --> {stamp(l["end"])}\n{l["role"]}: {l["text"]}\n' for i,l in enumerate(timeline["lines"])),encoding="utf-8")
shutil.copyfile("stories/small_steps_trio_540_plan.json",out/"series-plan.json")
dump(out/"report.json",{"diagnostic_pass":True,"duration_seconds":60,"frames":1440,"audio_samples":1440000,"line_count":12,"shot_count":25,"chapter_count":2,"planned_seconds":540,"planned_chapters":18,"exact_chapter_pcm_verified":True,"first_chapter_preserved":True,"audio_sha256":sha(wav),"timeline_sha256":sha(out/"timeline.json"),"subtitle_sha256":sha(out/"dialogue.srt"),"plan_sha256":sha(out/"series-plan.json"),"chapters":timeline["chapters"],"chapter2_scene_retargeted":False,"rendered_60s_video":False,"listening_verified":False,"phoneme_sync_verified":False,"ready_for_render":False,"visual_acceptance":False,"motion_naturalness_approved":False,"new_asset_accepted":False,"original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False})
