"""Reusable bounded three-role dialogue compiler, no scene edits or render.
Exact PCM/sample/frame schedule, human source facial curves and robot RMS cues.
"""
import argparse,hashlib,json,math,subprocess,wave
from pathlib import Path
FPS=24;SR=24000;SPF=1000;LEAD=12;TAIL=8
VOICES={"Alex":"am_michael","Emma":"af_heart","Pip":"am_adam"}
CAMERAS={"wide":"Layout.TrioWide","Alex":"Layout.AlexSolo","Emma":"Layout.EmmaSolo","Pip":"Layout.PipSolo"}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,data):p.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
def stamp(f):
    m=round(f*1000/FPS);h,m=divmod(m,3600000);mi,m=divmod(m,60000);s,ms=divmod(m,1000)
    return f"{h:02d}:{mi:02d}:{s:02d},{ms:03d}"
def plan(index,samples,slot):
    assert isinstance(samples,int) and samples>0 and index>=0
    span=math.ceil(samples/SPF)
    assert span<=slot-LEAD-TAIL,(index,samples,"slot overflow")
    offset=index*slot
    return {"slot_start":offset+1,"slot_end":offset+slot,"start":offset+LEAD+1,
            "end":offset+LEAD+span,"sample_start":(offset+LEAD)*SPF,
            "sample_end":(offset+LEAD)*SPF+samples}
def shots_for(lines):
    shots=[]
    def add(a,b,view):
        assert a<=b
        if shots and shots[-1]["view"]==view and shots[-1]["end"]+1==a:shots[-1]["end"]=b
        else:shots.append({"start":a,"end":b,"view":view,"camera":CAMERAS[view]})
    for l in lines:
        assert l["end"]>=l["start"]+6
        add(l["slot_start"],l["start"]+5,"wide")
        add(l["start"]+6,l["end"],l["role"])
        add(l["end"]+1,l["slot_end"],"wide")
    return shots
def validate(lines,shots,total,slot):
    assert total==slot*len(lines)
    assert set(x["role"] for x in lines)==set(VOICES)
    assert all(x["slot_start"]==i*slot+1 and x["slot_end"]==(i+1)*slot for i,x in enumerate(lines))
    assert all(x["slot_start"]<x["start"]<=x["end"]<x["slot_end"] for x in lines)
    assert all(a["sample_end"]<=b["sample_start"] for a,b in zip(lines,lines[1:]))
    assert [f for x in shots for f in range(x["start"],x["end"]+1)]==list(range(1,total+1))
    assert len(shots)==2*len(lines)+1
    for l in lines:
        matches=[s for s in shots if s["start"]==l["start"]+6]
        assert len(matches)==1 and matches[0]["view"]==l["role"] and matches[0]["end"]==l["end"]
def self_test():
    for slot in (96,120,144):
        lines=[dict(plan(i,70001,slot),role=r) for i,r in enumerate(["Alex","Emma","Pip"]*2)]
        validate(lines,shots_for(lines),6*slot,slot)
        assert lines[0]["start"]==13 and lines[0]["end"]==83
        assert plan(0,(slot-LEAD-TAIL)*SPF,slot)["end"]==slot-TAIL
        try:plan(0,(slot-LEAD-TAIL)*SPF+1,slot)
        except AssertionError:pass
        else:raise AssertionError("overflow accepted")
    assert stamp(720)=="00:00:30,000"
    assert stamp(14400)=="00:10:00,000"
    print("TRIO_PLAN_SELF_TEST_OK",flush=True)
def compile_story(path,animator,out):
    import numpy as np
    from kokoro import KPipeline
    story=json.loads(path.read_text())
    assert story["fps"]==FPS and story["language"]=="en" and story["scene"]=="trio_studio"
    assert story["roles"]==VOICES
    assert isinstance(story["slot_seconds"],int) and 4<=story["slot_seconds"]<=6
    slot=story["slot_seconds"]*FPS
    assert 3<=len(story["lines"])<=12
    total=slot*len(story["lines"])
    assert total<=1440,"bounded one-minute chapter only"
    assert set(l["role"] for l in story["lines"])==set(VOICES)
    assert all(l["text"].strip() and l["beat"] for l in story["lines"])
    lips=list(animator.rglob("lipsync.py"));assert len(lips)==1
    out.mkdir(parents=True,exist_ok=True)
    pipe=KPipeline(lang_code="a",device="cpu")
    track=np.zeros(total*SPF,dtype=np.int16);mask=np.zeros(len(track),dtype=bool)
    def write(p,pcm):
        with wave.open(str(p),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes(pcm.astype("<i2").tobytes())
    def read(p,n):
        with wave.open(str(p),"rb") as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,SR,n)
            return np.frombuffer(w.readframes(n),dtype="<i2")
    lines=[]
    for i,l in enumerate(story["lines"]):
        role=l["role"];voice=VOICES[role];attempts=[]
        for speed in (1.,1.05,1.1,1.15):
            a=np.concatenate([np.asarray(x,dtype=np.float32) for _,_,x in pipe(l["text"],voice=voice,speed=speed)])
            assert a.ndim==1 and len(a)>SR//2 and np.isfinite(a).all()
            attempts.append({"speed":speed,"samples":len(a)})
            if len(a)<=(slot-LEAD-TAIL)*SPF:break
        assert len(a)<=(slot-LEAD-TAIL)*SPF,(i,"speech overflow, no truncation",attempts)
        assert .01<float(np.max(np.abs(a)))<=1.0001
        pcm=np.rint(np.clip(a,-1,1)*32767).astype(np.int16)
        p=out/f"line{i:02d}.wav";write(p,pcm)
        timing=plan(i,len(pcm),slot);segment=slice(timing["sample_start"],timing["sample_end"])
        assert not mask[segment].any()
        track[segment]=pcm;mask[segment]=True
        row={**l,**timing,"voice":voice,"speed":speed,"samples":len(pcm),"attempts":attempts,
             "audio":p.name,"audio_sha256":sha(p)}
        if role!="Pip":
            face=out/f"face{i:02d}.json"
            subprocess.run(["python",str(lips[0]),"--audio",str(p),"--text",l["text"],
                            "--lang","en","--g2p","espeak","--whisper","none","--out",str(face)],check=True)
            d=json.loads(face.read_text())
            assert d["qa"]["ok"] and d["fps"]==60 and abs(d["duration"]-len(pcm)/SR)<.05
            assert all(len(v)==d["frames"] and all(math.isfinite(x) for x in v) for v in d["curves"].values())
            for k in ("jawOpen","mouthClose","eyeBlinkLeft"):
                assert min(d["curves"][k])>=0 and max(d["curves"][k])<=1
            assert max(d["curves"]["jawOpen"])-min(d["curves"]["jawOpen"])>.05
            row.update({"face":face.name,"face_sha256":sha(face),"curve_frames":d["frames"],"driver":"human_source_curves"})
        else:row["driver"]="robot_pcm_rms"
        lines.append(row)
    shots=shots_for(lines);validate(lines,shots,total,slot)
    wav=out/"dialogue.wav";write(wav,track);actual=read(wav,len(track))
    assert np.array_equal(actual,track) and not actual[~mask].any()
    for l in lines:
        assert np.array_equal(read(out/l["audio"],l["samples"]),actual[l["sample_start"]:l["sample_end"]])
    rms=np.sqrt(np.mean((actual.reshape(total,SPF).astype(np.float64)/32768)**2,axis=1))
    assert np.isfinite(rms).all()
    for l in lines:
        if l["role"]=="Pip":
            l["rms_threshold"]=max(.006,.12*float(rms[l["start"]-1:l["end"]].max()))
    cues=[];speaker=[None]*total
    for i,l in enumerate(lines):
        for f in range(l["start"],l["end"]+1):
            assert speaker[f-1] is None
            speaker[f-1]=i
    for f,idx in enumerate(speaker,1):
        l=lines[idx] if idx is not None else None
        role=l["role"] if l else None
        robot_state="open" if role=="Pip" and rms[f-1]>=l["rms_threshold"] else "neutral"
        if role is None and f>lines[-1]["end"] and f<total-3:robot_state="smile"
        shot=next(x for x in shots if x["start"]<=f<=x["end"])
        cues.append({"frame":f,"line":idx,"speaker":role,"camera":shot["camera"],
                     "rms":float(rms[f-1]),"robot_state":robot_state})
    for i,l in enumerate(lines):
        if l["role"]=="Pip":
            n=sum(c["line"]==i and c["robot_state"]=="open" for c in cues)
            assert 4<=n<l["end"]-l["start"]+1
            l["open_frames"]=n
    assert not any(c["robot_state"]=="open" and c["speaker"]!="Pip" for c in cues)
    assert len(cues)==total
    timeline={"story_id":story["id"],"scene":story["scene"],"fps":FPS,"frames":total,"sample_rate":SR,
              "slot_frames":slot,"roles":VOICES,"lines":lines,"shots":shots,"cues":cues}
    dump(out/"timeline.json",timeline)
    srt="\n".join(f'{i+1}\n{stamp(l["start"]-1)} --> {stamp(l["end"])}\n{l["role"]}: {l["text"]}\n' for i,l in enumerate(lines))
    (out/"dialogue.srt").write_text(srt,encoding="utf-8")
    report={"diagnostic_pass":True,"story_id":story["id"],"frames":total,"fps":FPS,
            "duration_seconds":total/FPS,"audio_samples":len(actual),"audio_sha256":sha(wav),
            "timeline_sha256":sha(out/"timeline.json"),"subtitle_sha256":sha(out/"dialogue.srt"),
            "line_count":len(lines),"role_counts":{r:sum(l["role"]==r for l in lines) for r in VOICES},
            "shot_count":len(shots),"human_curve_files":sum("face" in l for l in lines),
            "robot_open_frames":sum(c["robot_state"]=="open" for c in cues),"robot_wrong_speaker_open_frames":0,
            "speech_seconds":sum(l["samples"] for l in lines)/SR,"exact_pcm_verified":True,
            "scene_retargeted":False,"rendered_video":False,"listening_verified":False,"phoneme_sync_verified":False,
            "limitations":"Bounded chapter dialogue source only; human 60fps source curves and robot PCM energy cues, no actual rig driving or listening/phoneme/visual acceptance."}
    dump(out/"report.json",report)
    print("TRIO_DIALOGUE_AUDIO_RESULT",json.dumps(report),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--story",type=Path)
    p.add_argument("--animator",type=Path);p.add_argument("--out",type=Path,default=Path("output"));a=p.parse_args()
    self_test()
    if not a.self_test:
        assert a.story and a.animator
        compile_story(a.story,a.animator,a.out)
