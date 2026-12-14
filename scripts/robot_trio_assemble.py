"""Assemble and verify the six-second trio preview from immutable inputs."""
import hashlib,json,math,shutil,struct,subprocess,wave
from pathlib import Path
import numpy as np
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
gate=read("collision/report.json");t=read("voice/output/timeline.json")
assert gate["diagnostic_pass"] and gate["sampled_cross_surface_gate_pass"] and gate["sampled_robot_nonattachment_gate_pass"]
assert gate["sample_count"]==287 and gate["nonattachment_failure_samples"]==0
assert gate["blend_sha256"]=="1ef1b55ad8b6295910702304acabfa9118783a6211a5dbb6ea3c26ee75e4d4a1"
assert (t["frames"],t["fps"],t["sample_rate"])==(144,24,24000)
voice=Path("voice/output");audio=voice/"dialogue.wav"
assert sha(audio)=="d896fd3307d38d868dbba5f812d559221084f1c27ea58f4362bb92cb05478f2d"
assert sha(voice/"timeline.json")=="5f6c1f7d5bdb25eb62bca90d85cdf3c2f6473fa986832bbb9e5b0311a1d332c5"
with wave.open(str(audio),"rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,24000,144000)
    pcm=np.frombuffer(w.readframes(144000),dtype="<i2")
rms=np.sqrt(np.mean((pcm.reshape(144,1000).astype(np.float64)/32768)**2,axis=1))
assert len(t["lines"])==2 and len(t["cues"])==144
assert all(abs(x["rms"]-rms[i])<1e-10 for i,x in enumerate(t["cues"]))
assert all(x["line"] is not None for x in t["cues"] if x["state"]=="open")
out=Path("output");out.mkdir(exist_ok=True)
frames=Path("assembled-frames");frames.mkdir(exist_ok=True)
rows=[];timings=[]
assert {p.name for p in Path("inputs").iterdir()}=={f"trio-frames-{i}" for i in range(4)}
for i in range(4):
    root=Path("inputs")/f"trio-frames-{i}";d=read(root/f"shard{i}.json")
    start,end=36*i+1,36*(i+1)
    assert (d["shard"],d["first"],d["last"])==(i,start,end)
    assert [x["frame"] for x in d["frames"]]==list(range(start,end+1))
    assert {p.name for p in root.glob("*.png")}=={f"frame_{f:04d}.png" for f in range(start,end+1)}
    for x in d["frames"]:
        f=x["frame"];e=gate["samples"][2*(f-1)];c=t["cues"][f-1]
        assert f==e["frame"]==c["frame"]
        assert x["camera"]==e["camera"] and x["state"]==e["state"]=="Robot.Mouth."+c["state"]
        assert x["robot_matrix_hash"]==e["robot_matrix_hash"] and x["render_pre_checks"]>=1
        assert not e["unexpected"] and e["cross_hits"]==e["environment_hits"]==0
        assert math.isfinite(x["render_seconds"]) and x["render_seconds"]>0
        p=root/f"frame_{f:04d}.png";raw=p.read_bytes()
        assert raw[:8]==b"\x89PNG\r\n\x1a\n" and raw[12:16]==b"IHDR"
        assert struct.unpack(">II",raw[16:24])==(960,540) and sha(p)==x["sha256"]
        shutil.copyfile(p,frames/p.name);rows.append(x)
    timings.append({"shard":i,"seconds":d["elapsed"]})
assert [x["frame"] for x in rows]==list(range(1,145))
cuts=[{"start":x["frame"],"camera":x["camera"]} for i,x in enumerate(rows) if i==0 or rows[i-1]["camera"]!=x["camera"]]
assert cuts==[{"start":1,"camera":"Layout.TrioWide"},{"start":10,"camera":"Layout.PipSolo"},{"start":48,"camera":"Layout.TrioWide"},{"start":82,"camera":"Layout.PipSolo"},{"start":130,"camera":"Layout.TrioWide"}]
assert sum(x["state"]=="Robot.Mouth.open" for x in rows)==42
def stamp(f):
    m=round(f*1000/24);s,ms=divmod(m,1000)
    return f"00:00:{s:02d},{ms:03d}"
srt="\n".join(f'{i+1}\n{stamp(x["start"]-1)} --> {stamp(x["end"])}\nPip: {x["text"]}\n' for i,x in enumerate(t["lines"]))
assert (voice/"dialogue.srt").read_text()==srt
v=out/"trio-preview.mp4"
subprocess.run(["ffmpeg","-v","error","-xerror","-y","-framerate","24","-start_number","1","-i",str(frames/"frame_%04d.png"),"-i",str(audio),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-crf","18","-preset","medium","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",str(v)],check=True)
streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-of","json",str(v)]))["streams"]
assert len(streams)==2
vv=next(s for s in streams if s["codec_type"]=="video");aa=next(s for s in streams if s["codec_type"]=="audio")
assert vv["codec_name"]=="h264" and (vv["width"],vv["height"],vv["avg_frame_rate"])==(960,540,"24/1")
assert int(vv["nb_read_frames"])==int(vv["nb_frames"])==144
assert aa["codec_name"]=="aac" and aa["channels"]==1 and int(aa["sample_rate"])==24000
assert all(abs(float(s["duration"])-6)<.001 and abs(float(s["start_time"]))<.001 for s in streams)
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(v),"-f","null","-"],check=True)
for name in ("dialogue.wav","dialogue.srt","timeline.json"):shutil.copyfile(voice/name,out/name)
shutil.copyfile("collision/report.json",out/"collision-report.json")
(out/"frame-report.json").write_text(json.dumps(rows,indent=2))
report={"diagnostic_pass":True,"frames":144,"fps":24,"duration_seconds":6,"resolution":[960,540],
        "audio_samples":144000,"camera_cuts":cuts,"open_frames":42,"silent_open_frames":0,
        "decoded":True,"shards":timings,"video_sha256":sha(v),"audio_sha256":sha(audio),
        "source_blend_sha256":gate["blend_sha256"],"human_dialogue_verified":False,"visual_acceptance":False,
        "phoneme_sync_verified":False,"listening_verified":False,"continuous_collision_verified":False,
        "limitations":"Static Alex and Emma snapshots, only Pip moves and speaks. Six-second technical preview, no three-speaker dialogue or artistic approval."}
(out/"report.json").write_text(json.dumps(report,indent=2))
print("TRIO_PREVIEW_RESULT",json.dumps(report),flush=True)
