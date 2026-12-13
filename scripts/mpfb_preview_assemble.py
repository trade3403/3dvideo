"""Validate exact shard coverage and mux original test audio without truncating frames."""
import json, pathlib, shutil, subprocess, wave, hashlib, math
p=pathlib.Path
out=p("output");out.mkdir(exist_ok=True)
frames=out/"frames";frames.mkdir(exist_ok=True)
def check_hash(path,expected):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected,path
audio=p("previous/dialogue.wav");timeline=p("previous/timeline.json")
check_hash(audio,"fbbf86f4c2c4e3809222ffa41793dda5af7117841482eed656c1dbc52e37a995")
check_hash(timeline,"33d2c21b6d1d2af16aa0d40681d77b9ff055243c4bf5a1d5f3768b3dc0593352")
data=json.loads(timeline.read_text())
assert data["fps"]==24 and data["frames"]==185
with wave.open(str(audio)) as w:
    assert w.getframerate()==24000 and w.getnframes()==185000
    audio_seconds=w.getnframes()/w.getframerate()
seen=set();timings=[];samples=[]
for i,(first,last) in enumerate(((1,47),(48,93),(94,139),(140,185))):
    root=p("inputs")/f"frames-shard{i}"
    images=sorted(root.glob("*.png"))
    expected={f"frame_{f:04d}.png" for f in range(first,last+1)}
    assert {x.name for x in images}==expected
    for x in images:
        assert x.name not in seen and x.stat().st_size>0
        assert x.read_bytes()[:8]==b"\x89PNG\r\n\x1a\n"
        seen.add(x.name);shutil.copyfile(x,frames/x.name)
    t=json.loads((root/f"timing-shard{i}.json").read_text())
    assert (t["first"],t["last"])==(first,last)
    assert [r["frame"] for r in t["frames"]]==list(range(first,last+1))
    samples.extend(t.pop("frames"));timings.append(t)
assert len(seen)==185 and [r["frame"] for r in samples]==list(range(1,186))
# Check speech animation against fixture timeline; not a phoneme or collision test.
speaker={}
for line in data["lines"]:
    role=line["mesh"];other="Emma" if role=="Alex" else "Alex"
    rows=[r for r in samples if line["start"]<=r["frame"]<=line["end"]]
    active=max(r[role]["!ex-jawOpen"] for r in rows)
    passive=max(r[other]["!ex-jawOpen"] for r in rows)
    assert active>.2 and passive<.1,(role,active,passive)
    speaker[role]={"active_jaw_peak":active,"other_jaw_peak":passive}
video=out/"dialogue.mp4"
subprocess.run(["ffmpeg","-v","error","-y","-framerate","24","-start_number","1","-i",str(frames/"frame_%04d.png"),"-i",str(audio),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",str(video)],check=True)
probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)]))
v=next(x for x in probe["streams"] if x["codec_type"]=="video")
a=next(x for x in probe["streams"] if x["codec_type"]=="audio")
assert int(v["nb_frames"])==185 and v["avg_frame_rate"]=="24/1" and (v["width"],v["height"])==(960,540)
assert abs(float(v["duration"])-audio_seconds)<.15 and abs(float(a["duration"])-audio_seconds)<.15
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
# Retain subtitles separately, using the existing test timeline; frame numbers are 1-based.
def stamp(seconds):
    m=round(seconds*1000);h,m=divmod(m,3600000);mi,m=divmod(m,60000);se,ms=divmod(m,1000)
    return f"{h:02d}:{mi:02d}:{se:02d},{ms:03d}"
(out/"dialogue.srt").write_text("\n".join(f'{i}\n{stamp((l["start"]-1)/24)} --> {stamp(l["end"]/24)}\n{l["mesh"]}: {l["text"]}\n' for i,l in enumerate(data["lines"],1)),encoding="utf-8")
report={"frames":185,"fps":24,"resolution":[960,540],"audio_seconds":audio_seconds,"video_seconds":float(v["duration"]),"audio_stream_seconds":float(a["duration"]),"decoded":True,"speaker_jaw_checks":speaker,"shard_timings":timings,"sum_render_seconds":sum(t["seconds"] for t in timings),"render_span_seconds":max(t["end"] for t in timings)-min(t["start"] for t in timings),"visual_acceptance":False,"collision_test":False,"phoneme_sync_verified":False,"note":"No measured serial control; timing is not a speedup claim."}
(out/"report.json").write_text(json.dumps(report,indent=2))
(out/"frame-expressions.json").write_text(json.dumps(samples,indent=2))
print(json.dumps(report,indent=2))
