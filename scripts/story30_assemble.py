"""Assemble the original 30-second story, checking every rendered frame and audio track."""
import json,pathlib,shutil,subprocess,wave,hashlib,math,struct
P=pathlib.Path
out=P("output");out.mkdir(exist_ok=True)
frames=P("assembled-frames");frames.mkdir(exist_ok=True)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
audio=P("story/dialogue.wav");timeline=P("story/timeline.json")
data=json.loads(timeline.read_text());pre=json.loads(P("gate/report.json").read_text())
story_id=data["story_id"]
expected_audio,expected_timeline,expected_close={
    "begin_again_030":("d7d3151b5f0b03b5bc114963af5b9742541abc23354843e532c34a8670f1855f","ab34b3332fca036e72e14af41b18b5a9c9b997ae6e574953b461df35889c718e",424),
    "begin_again_060_part2":("9bf3e137acff046284eddd2e6f62259d7dc558a3327ac05a9ee61bf8a74d3978","e0d6702cf55ea78077f29d1a36a4d34c010161915fd6e13d95b0408068fef9ff",372)
}[story_id]
assert sha(audio)==expected_audio and sha(timeline)==expected_timeline
assert expected_close==sum(x["end"]-x["start"]+1 for x in data["shots"] if x["view"]!="dual")
assert pre["diagnostic_pass"] and pre["ready_for_preview_render"] and len(pre["samples"])==1439
assert pre["digit_checks"]==5756 and pre["camera_checks"]==pre["wall_checks"]==720 and pre["closeup_checks"]==expected_close
if story_id=="begin_again_060_part2":
    seam=json.loads(P("gate/chapter-seam-report.json").read_text())
    assert seam["diagnostic_pass"] and (seam["first_global_frame"],seam["second_global_frame"])==(720,721)
    assert seam["first_blend_sha256"]=="449eafa22aecac12378e6a006e413ff9e1f66e1a45fd51d93255a03c4aaaf333"
    assert seam["second_blend_sha256"]=="addd6388fe0df60a40d2b9d46931f6a120eae22308460a8b2c6de134a0de73b1"
    shutil.copyfile("gate/chapter-seam-report.json",out/"chapter-seam-report.json")
assert data["fps"]==24 and data["frames"]==720 and len(data["shots"])==13 and len(data["lines"])==6
with wave.open(str(audio)) as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,24000,720000)
shots={}
for shot in data["shots"]:
    for f in range(shot["start"],shot["end"]+1):
        assert f not in shots
        shots[f]=shot
assert sorted(shots)==list(range(1,721))
assert {p.name for p in P("inputs").iterdir()}=={f"frames-shard{i}" for i in range(8)}
seen=set();timings=[];samples=[]
for i in range(8):
    first,last=90*i+1,90*(i+1)
    root=P("inputs")/f"frames-shard{i}"
    expected={f"frame_{f:04d}.png" for f in range(first,last+1)}
    assert {x.name for x in root.glob("*.png")}==expected
    t=json.loads((root/f"timing-shard{i}.json").read_text())
    assert (t["first"],t["last"])==(first,last)
    rows=t.pop("frames")
    assert [row["frame"] for row in rows]==list(range(first,last+1))
    assert t["seconds"]>0 and t["end"]>=t["start"]
    for row in rows:
        f=row["frame"];name=f"frame_{f:04d}.png";path=root/name
        raw=path.read_bytes()
        assert name not in seen and raw[:8]==b"\x89PNG\r\n\x1a\n" and raw[12:16]==b"IHDR"
        assert struct.unpack(">II",raw[16:24])==(960,540)
        assert hashlib.sha256(raw).hexdigest()==row["sha256"]
        assert row["camera"]==shots[f]["camera"]==pre["samples"][2*(f-1)]["camera"]
        assert row["view"]==shots[f]["view"] and row["render_pre_checks"]>=1
        assert math.isfinite(row["render_seconds"]) and row["render_seconds"]>0
        for role in ("Alex","Emma"):
            assert all(math.isfinite(v) for v in row[role].values())
        shutil.copyfile(path,frames/name);seen.add(name)
    samples.extend(rows);timings.append(t)
assert len(seen)==720 and [r["frame"] for r in samples]==list(range(1,721))
cuts=[{"start":r["frame"],"camera":r["camera"],"view":r["view"]} for i,r in enumerate(samples) if i==0 or r["camera"]!=samples[i-1]["camera"]]
assert cuts==[{k:x[k] for k in ("start","camera","view")} for x in data["shots"]]
speaker=[]
for line in data["lines"]:
    role=line["role"];other="Emma" if role=="Alex" else "Alex"
    rows=samples[line["start"]-1:line["end"]]
    assert rows and rows[0]["frame"]==line["start"] and rows[-1]["frame"]==line["end"]
    active=max(r[role]["!ex-jawOpen"] for r in rows);passive=max(r[other]["!ex-jawOpen"] for r in rows)
    assert active>.2 and passive<.1,(role,active,passive)
    speaker.append({"role":role,"start":line["start"],"end":line["end"],"active_jaw_peak":active,"other_jaw_peak":passive})
video=out/"dialogue.mp4"
subprocess.run(["ffmpeg","-v","error","-xerror","-y","-framerate","24","-start_number","1","-i",str(frames/"frame_%04d.png"),"-i",str(audio),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",str(video)],check=True)
probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(video)]))
assert len(probe["streams"])==2
v=next(x for x in probe["streams"] if x["codec_type"]=="video");a=next(x for x in probe["streams"] if x["codec_type"]=="audio")
assert v["codec_name"]=="h264" and a["codec_name"]=="aac"
assert int(v["nb_read_frames"])==int(v["nb_frames"])==720 and v["avg_frame_rate"]=="24/1" and (v["width"],v["height"])==(960,540)
assert int(a["sample_rate"])==24000 and a["channels"]==1
assert abs(float(v["duration"])-30)<.001 and abs(float(a["duration"])-30)<.05
assert abs(float(a.get("start_time",0)))<.001 and abs(float(v.get("start_time",0)))<.001
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
# Copy the original frame-aligned subtitle, not a new transcription.
srt=P("story/dialogue.srt")
def stamp(f):
    m=round(f/24*1000);h,m=divmod(m,3600000);mi,m=divmod(m,60000);se,ms=divmod(m,1000)
    return f"{h:02d}:{mi:02d}:{se:02d},{ms:03d}"
expected="\n".join(f'{i+1}\n{stamp(l["start"]-1)} --> {stamp(l["end"])}\n{l["role"]}: {l["text"]}\n' for i,l in enumerate(data["lines"]))
assert srt.read_text(encoding="utf-8")==expected
shutil.copyfile(srt,out/"dialogue.srt")
shutil.copyfile("gate/report.json",out/"preflight-report.json")
shutil.copyfile(timeline,out/"timeline.json")
(out/"frame-expressions.json").write_text(json.dumps(samples,indent=2))
report={"diagnostic_pass":True,"story_id":story_id,"frames":720,"fps":24,"resolution":[960,540],"audio_seconds":30,"video_seconds":float(v["duration"]),"audio_stream_seconds":float(a["duration"]),"decoded":True,"camera_cuts":cuts,"speaker_jaw_checks":speaker,"shard_timings":timings,"sum_shard_seconds":sum(t["seconds"] for t in timings),"sum_frame_render_seconds":sum(r["render_seconds"] for r in samples),"render_span_seconds":max(t["end"] for t in timings)-min(t["start"] for t in timings),"mp4_sha256":sha(video),"source_audio_sha256":sha(audio),"source_timeline_sha256":sha(timeline),"subtitle_sha256":sha(out/"dialogue.srt"),"visual_acceptance":False,"phoneme_sync_verified":False,"continuous_collision_verified":False,"note":"Eight bounded shards; no same-run serial control or production cost guarantee. Camera callbacks and jaw peaks are not artistic or phoneme acceptance."}
(out/"report.json").write_text(json.dumps(report,indent=2))
print("STORY30_ASSEMBLE_RESULT",json.dumps(report),flush=True)
