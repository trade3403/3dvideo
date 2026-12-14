"""Join two independently validated 30-second audio/director chapters.

Reuse the exact first chapter PCM and facial curves. No resynthesis of part one,
no video repetition and no rig animation. Paths in the global timeline resolve
relative to the output directory.
"""
import hashlib,json,math,shutil,wave
from pathlib import Path
FPS=24
SR=24000
FRAMES=720
SAMPLES=720000
OUT=Path("output")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
def pcm(p,n):
    with wave.open(str(p),"rb") as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,SR,n),p
        data=w.readframes(n)
    assert len(data)==2*n
    return data
def stamp(f):
    m=round(f*1000/FPS);h,m=divmod(m,3600000);mi,m=divmod(m,60000);s,ms=divmod(m,1000)
    return f"{h:02d}:{mi:02d}:{s:02d},{ms:03d}"
assert sha(Path("first/dialogue.wav"))=="d7d3151b5f0b03b5bc114963af5b9742541abc23354843e532c34a8670f1855f"
assert sha(Path("first/timeline.json"))=="ab34b3332fca036e72e14af41b18b5a9c9b997ae6e574953b461df35889c718e"
assert sha(Path("preview/dialogue.mp4"))=="5172fd00c4cfde45b1bc8d57c03471805ef28079e580a0bbc025257285ab4f47"
preview=json.loads(Path("preview/report.json").read_text())
assert preview["diagnostic_pass"] and preview["decoded"] and preview["frames"]==FRAMES
assert preview["source_audio_sha256"]==sha(Path("first/dialogue.wav"))
assert preview["source_timeline_sha256"]==sha(Path("first/timeline.json"))
OUT.mkdir(exist_ok=True)
lines=[];shots=[];chapters=[];audio_parts=[]
for i,root in enumerate(map(Path,("first","second"))):
    chapter=f"chapter{i+1:02d}"
    dst=OUT/chapter;dst.mkdir(exist_ok=True)
    d=json.loads((root/"timeline.json").read_text())
    report=json.loads((root/"report.json").read_text())
    assert report["diagnostic_pass"] and report["frames"]==FRAMES and report["audio_samples"]==SAMPLES
    assert report["audio_sha256"]==sha(root/"dialogue.wav") and report["timeline_sha256"]==sha(root/"timeline.json")
    assert (d["frames"],d["fps"],d["sample_rate"],d["scene"])==(FRAMES,FPS,SR,"interior")
    assert d["story_id"]==("begin_again_030","begin_again_060_part2")[i]
    assert len(d["lines"])==6 and len(d["shots"])==13
    assert [x["role"] for x in d["lines"]]==["Alex","Emma"]*3
    data=pcm(root/"dialogue.wav",SAMPLES);audio_parts.append(data)
    previous=0
    for j,row in enumerate(d["lines"]):
        a,b=row["sample_start"],row["sample_end"]
        assert 0<=previous<=a<b<=SAMPLES and b-a==row["samples"]
        assert row["slot_start"]==120*j+1 and row["slot_end"]==120*(j+1)
        assert row["start"]==(a//1000)+1 and row["end"]==math.ceil(b/1000)
        assert row["slot_start"]<row["start"]<=row["end"]<row["slot_end"]
        assert not any(data[2*previous:2*a])
        for key in ("audio","face"):
            name=row[key]
            assert Path(name).name==name
            path=root/name
            assert sha(path)==row[key+"_sha256"],path
            shutil.copyfile(path,dst/name)
        assert data[2*a:2*b]==pcm(root/row["audio"],row["samples"])
        face=json.loads((root/row["face"]).read_text())
        assert face["qa"]["ok"] and face["fps"]==60 and face["frames"]==row["curve_frames"]
        assert all(len(v)==face["frames"] and all(math.isfinite(x) for x in v) for v in face["curves"].values())
        shifted=dict(row,chapter=i+1)
        for k in ("start","end","slot_start","slot_end"):shifted[k]+=i*FRAMES
        for k in ("sample_start","sample_end"):shifted[k]+=i*SAMPLES
        for k in ("audio","face"):shifted[k]=f"{chapter}/{row[k]}"
        lines.append(shifted);previous=b
    assert not any(data[2*previous:])
    assert [f for shot in d["shots"] for f in range(shot["start"],shot["end"]+1)]==list(range(1,FRAMES+1))
    for shot in d["shots"]:
        shifted=dict(shot,start=shot["start"]+i*FRAMES,end=shot["end"]+i*FRAMES)
        if shots and shots[-1]["camera"]==shifted["camera"]:
            assert shots[-1]["view"]==shifted["view"] and shots[-1]["end"]+1==shifted["start"]
            shots[-1]["end"]=shifted["end"]
        else:shots.append(shifted)
    for name in ("dialogue.wav","dialogue.srt","timeline.json","report.json","animator-LICENSE.txt","dependencies.txt"):
        shutil.copyfile(root/name,dst/name)
    chapters.append({"id":d["story_id"],"directory":chapter,"first_frame":i*FRAMES+1,"last_frame":(i+1)*FRAMES,
                     "audio_sha256":sha(root/"dialogue.wav"),"timeline_sha256":sha(root/"timeline.json"),
                     "source_report_sha256":sha(root/"report.json")})
assert len(lines)==12 and len({x["text"] for x in lines})==12
assert [x["role"] for x in lines]==["Alex","Emma"]*6
assert [f for shot in shots for f in range(shot["start"],shot["end"]+1)]==list(range(1,1441)) and len(shots)==25
assert all(a["sample_end"]<=b["sample_start"] for a,b in zip(lines,lines[1:]))
for row in lines:
    matches=[s for s in shots if s["start"]==row["start"]+6 and s["end"]==row["end"] and s["view"]==row["role"]]
    assert len(matches)==1,row
with wave.open(str(OUT/"dialogue.wav"),"wb") as w:
    w.setparams((1,2,SR,0,"NONE","not compressed"))
    w.writeframes(b"".join(audio_parts))
assert pcm(OUT/"dialogue.wav",2*SAMPLES)==b"".join(audio_parts)
timeline={"story_id":"begin_again_060","title":"One Small Step","scene":"interior","frames":1440,"fps":FPS,
          "sample_rate":SR,"chapters":chapters,"lines":lines,"shots":shots}
dump(OUT/"timeline.json",timeline)
(OUT/"dialogue.srt").write_text("\n".join(f'{i+1}\n{stamp(l["start"]-1)} --> {stamp(l["end"])}\n{l["role"]}: {l["text"]}\n' for i,l in enumerate(lines)),encoding="utf-8")
report={"diagnostic_pass":True,"frames":1440,"fps":FPS,"duration_seconds":60,"audio_samples":2*SAMPLES,
        "audio_sha256":sha(OUT/"dialogue.wav"),"timeline_sha256":sha(OUT/"timeline.json"),
        "subtitle_sha256":sha(OUT/"dialogue.srt"),"chapters":chapters,"lines":len(lines),"shots":len(shots),
        "speech_seconds":sum(x["samples"] for x in lines)/SR,"first_chapter_pcm_reused":True,
        "first_video_sha256":sha(Path("preview/dialogue.mp4")),"first_video_reusable":True,
        "new_rendered_video":False,"visual_acceptance":False,"phoneme_sync_verified":False,
        "limitations":"Sample-aligned two-chapter fixture and source curves only; no second chapter Blender retargeting, render, listening or seam visual verification. Fixed five-second turns are a development constraint."}
dump(OUT/"report.json",report)
print("STORY60_AUDIO_RESULT",json.dumps(report),flush=True)
