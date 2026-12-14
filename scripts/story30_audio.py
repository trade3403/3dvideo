"""Compile an original six-turn dialogue into an exact 30-second audio/shot fixture.

Produces source curves and an integer-frame director timeline; does not animate
the saved Blender scene or claim phoneme alignment / final visual acceptance.
"""
import argparse, hashlib, json, math, subprocess, wave
from pathlib import Path

FPS=24
SR=24000
SAMPLES_PER_FRAME=SR//FPS
SLOT=120
LEAD=12
MIN_TAIL=8
TOTAL=720

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def dump(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

def stamp(frame):
    ms=round(frame*1000/FPS)
    h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def plan_line(index,n):
    assert 0<=index<6 and isinstance(n,int) and n>0
    span=math.ceil(n/SAMPLES_PER_FRAME)
    assert span<=SLOT-LEAD-MIN_TAIL,(index,n,span)
    base=index*SLOT
    return {"slot_start":base+1,"slot_end":base+SLOT,
            "start":base+LEAD+1,"end":base+LEAD+span,
            "sample_start":(base+LEAD)*SAMPLES_PER_FRAME,
            "sample_end":(base+LEAD)*SAMPLES_PER_FRAME+n}

def shots_for(lines):
    shots=[]
    def add(start,end,view):
        assert end>=start
        if shots and shots[-1]["view"]==view and shots[-1]["end"]+1==start:
            shots[-1]["end"]=end
        else:shots.append({"start":start,"end":end,"view":view,
                          "camera":{"dual":"Camera.001","Alex":"Dialogue_CU_Alex","Emma":"Dialogue_CU_Emma"}[view]})
    for row in lines:
        # First six speech frames in two-shot, then speaker close-up; return
        # to two-shot at the end of speech for the listener reaction.
        add(row["slot_start"],row["start"]+5,"dual")
        add(row["start"]+6,row["end"],row["role"])
        add(row["end"]+1,row["slot_end"],"dual")
    return shots

def validate_plan(lines,shots):
    assert len(lines)==6
    assert [x["role"] for x in lines]==["Alex","Emma"]*3
    assert all(x["slot_start"]==i*SLOT+1 and x["slot_end"]==(i+1)*SLOT for i,x in enumerate(lines))
    assert all(x["slot_start"]<x["start"]<=x["end"]<x["slot_end"] for x in lines)
    assert all(a["sample_end"]<=b["sample_start"] for a,b in zip(lines,lines[1:]))
    frames=[f for shot in shots for f in range(shot["start"],shot["end"]+1)]
    assert frames==list(range(1,TOTAL+1))
    assert len(shots)==13
    for row in lines:
        matching=[s for s in shots if s["view"]==row["role"] and s["start"]==row["start"]+6]
        assert len(matching)==1 and matching[0]["end"]==row["end"]

def self_test():
    lines=[dict(plan_line(i,80001),role=("Alex","Emma")[i%2]) for i in range(6)]
    validate_plan(lines,shots_for(lines))
    assert lines[0]["start"]==13 and lines[0]["end"]==93
    assert plan_line(5,100000)["end"]==712
    try:plan_line(0,100001)
    except AssertionError:pass
    else:raise AssertionError("overlong audio accepted")
    assert stamp(720)=="00:00:30,000"
    print("STORY_PLAN_SELF_TEST_OK")

def compile_story(story_path,animator,out):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    story=json.loads(story_path.read_text(encoding="utf-8"))
    assert story["fps"]==FPS and story["duration_seconds"]==30
    assert story["language"]=="en" and story["scene"]=="interior"
    assert story["roles"]=={"Alex":"am_michael","Emma":"af_heart"}
    assert len(story["lines"])==6 and [x["role"] for x in story["lines"]]==["Alex","Emma"]*3
    assert len({x["text"] for x in story["lines"]})==6
    assert all(x["text"].strip() and x["beat"] for x in story["lines"])
    lipsync=list(animator.rglob("lipsync.py"));assert len(lipsync)==1,lipsync
    out.mkdir(parents=True,exist_ok=True)
    pipeline=KPipeline(lang_code="a",device="cpu")
    track=np.zeros(TOTAL*SAMPLES_PER_FRAME,dtype=np.float32)
    lines=[]
    for i,line in enumerate(story["lines"]):
        role=line["role"];voice=story["roles"][role]
        attempts=[];audio=None
        for speed in (1.,1.05,1.1,1.15):
            trial=np.concatenate([np.asarray(a,dtype=np.float32) for _,_,a in pipeline(line["text"],voice=voice,speed=speed)])
            assert trial.ndim==1 and len(trial)>SR and np.isfinite(trial).all()
            attempts.append({"speed":speed,"samples":len(trial)})
            if len(trial)<=(SLOT-LEAD-MIN_TAIL)*SAMPLES_PER_FRAME:
                audio=trial;break
        assert audio is not None,(i,"speech exceeds slot without truncation",attempts)
        assert .01<float(np.max(np.abs(audio)))<=1.
        timing=plan_line(i,len(audio))
        wav=out/f"line{i:02d}.wav";face=out/f"face{i:02d}.json"
        sf.write(wav,audio,SR,subtype="PCM_16")
        # Use exactly the PCM samples supplied to the facial-curve generator.
        pcm,rate=sf.read(wav,dtype="float32");assert rate==SR and len(pcm)==len(audio)
        track[timing["sample_start"]:timing["sample_end"]]=pcm
        subprocess.run(["python",str(lipsync[0]),"--audio",str(wav),"--text",line["text"],
                        "--lang","en","--g2p","espeak","--whisper","none","--out",str(face)],check=True)
        data=json.loads(face.read_text())
        assert data["qa"]["ok"] and data["fps"]==60
        assert abs(data["duration"]-len(pcm)/SR)<.05
        assert all(len(v)==data["frames"] and all(math.isfinite(x) for x in v) for v in data["curves"].values())
        for k in ("jawOpen","mouthClose","eyeBlinkLeft"):
            assert min(data["curves"][k])>=0 and max(data["curves"][k])<=1,k
        assert max(data["curves"]["jawOpen"])-min(data["curves"]["jawOpen"])>.05
        lines.append({**line,**timing,"mesh":role,"voice":voice,"speed":speed,
                      "attempts":attempts,"samples":len(pcm),"audio":wav.name,"face":face.name,
                      "audio_sha256":digest(wav),"face_sha256":digest(face),"curve_frames":data["frames"]})
    shots=shots_for(lines);validate_plan(lines,shots)
    wav=out/"dialogue.wav";sf.write(wav,track,SR,subtype="PCM_16")
    with wave.open(str(wav),"rb") as f:
        assert (f.getframerate(),f.getnchannels(),f.getsampwidth(),f.getnframes())==(SR,1,2,720000)
    combined,rate=sf.read(wav,dtype="float32")
    # Verify actual combined PCM segments and all planned silence gaps.
    mask=np.zeros(len(combined),dtype=bool)
    for row in lines:
        segment=slice(row["sample_start"],row["sample_end"])
        ref,_=sf.read(out/row["audio"],dtype="float32")
        assert np.array_equal(combined[segment],ref)
        mask[segment]=True
    assert not np.any(combined[~mask])
    dump(out/"timeline.json",{"story_id":story["id"],"scene":story["scene"],"frames":TOTAL,"fps":FPS,
                              "sample_rate":SR,"lines":lines,"shots":shots})
    (out/"dialogue.srt").write_text("\n".join(f'{i+1}\n{stamp(row["start"]-1)} --> {stamp(row["end"])}\n{row["role"]}: {row["text"]}\n' for i,row in enumerate(lines)),encoding="utf-8")
    report={"diagnostic_pass":True,"frames":TOTAL,"fps":FPS,"duration_seconds":30,
            "audio_samples":len(combined),"audio_sha256":digest(wav),
            "timeline_sha256":digest(out/"timeline.json"),"lines":len(lines),"shots":len(shots),
            "speech_seconds":sum(x["samples"] for x in lines)/SR,
            "rendered_video":False,"phoneme_sync_verified":False,"visual_acceptance":False,
            "limitations":"Exact sample/frame planning and upstream 60fps source curves only; no rig retargeting, rendered animation, listening or final phoneme verification."}
    dump(out/"report.json",report);print("STORY_AUDIO_RESULT",json.dumps(report),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--self-test",action="store_true")
    ap.add_argument("--story",type=Path)
    ap.add_argument("--animator",type=Path)
    ap.add_argument("--out",type=Path,default=Path("output"))
    args=ap.parse_args()
    self_test()
    if not args.self_test:
        assert args.story and args.animator
        compile_story(args.story,args.animator,args.out)
