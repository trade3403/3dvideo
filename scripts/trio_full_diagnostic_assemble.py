"""Assemble the 8 verified diagnostic shards without changing the original PCM."""
import json,hashlib,math,wave,subprocess,shutil,struct,array,sys
from pathlib import Path
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
out=Path("output");out.mkdir(exist_ok=True)
frames=Path("assembled-frames");frames.mkdir(exist_ok=True)
t=read("story/timeline.json");coordinated=read("coordinated/report.json");short=read("short-preview/report.json")
assert t["story_id"]=="small_steps_trio_030" and t["frames"]==720 and t["fps"]==24 and t["sample_rate"]==24000
assert coordinated["diagnostic_pass"] and coordinated["candidate_saved"] and coordinated["exact_reloaded_state_matches"]==1439
assert short["diagnostic_pass"] and short["frame_count"]==144 and short["prior_pcm_byte_identical"]
assert sha("story/timeline.json")==coordinated["timeline_sha256"]==short["timeline_sha256"]
assert sha("story/dialogue.wav")==coordinated["audio_sha256"]==short["audio_sha256"]
assert short["coordinated_report_sha256"]==sha("coordinated/report.json") and short["source_blend_sha256"]==coordinated["blend_sha256"]
flags=("ready_for_render","visual_acceptance","motion_naturalness_approved","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived")
assert not any(coordinated[k] for k in flags)
short_rows={x["source_frame"]:x for x in short["frames"]}
assert len(short_rows)==144
report={k:False for k in flags}
report.update(diagnostic_pass=False,candidate_saved=False,source_blend_sha256=coordinated["blend_sha256"],
 coordinated_report_sha256=sha("coordinated/report.json"),short_report_sha256=sha("short-preview/report.json"),timeline_sha256=sha("story/timeline.json"),audio_sha256=sha("story/dialogue.wav"),
 fps=24,width=640,height=360,cycles_samples=12,frames=[],shards=[])
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
for i in range(8):
    d=Path("shards")/f"trio-full-shard-{i}";r=read(d/"report.json")
    assert r["diagnostic_pass"] and not r["candidate_saved"] and not any(r[k] for k in flags)
    assert r["shard"]==i and r["start"]==1+90*i and r["end"]==90*(i+1)
    assert r["frame_count"]==r["exact_scene_state_matches"]==len(r["frames"])==90
    for k in ("source_blend_sha256","coordinated_report_sha256","short_report_sha256","timeline_sha256","audio_sha256","fps","width","height","cycles_samples"):
        assert r[k]==report[k],(i,k)
    assert sorted(x.name for x in (d/"frames").glob("*.png"))==[f"{f:04d}.png" for f in range(r["start"],r["end"]+1)]
    for row in r["frames"]:
        f=len(report["frames"])+1
        assert row["frame"]==f and row["file"]==f"{f:04d}.png"
        cue=t["cues"][f-1];expected=coordinated["samples"][2*f-2]
        assert expected["frame"]==f and expected["pass"] and row["scene_hash"]==expected["candidate_hash"]
        assert row["camera"]==row["render_camera"]==cue["camera"] and row["speaker"]==cue["speaker"] and row["robot_state"]==cue["robot_state"]
        p=d/"frames"/row["file"]
        assert p.stat().st_size==row["bytes"] and sha(p)==row["sha256"]
        with p.open("rb") as fp:header=fp.read(24)
        assert header[:8]==b"\x89PNG\r\n\x1a\n" and header[12:16]==b"IHDR" and struct.unpack(">II",header[16:24])==(640,360)
        assert row["short_overlap"]==(f in short_rows)
        if f in short_rows:
            q=short_rows[f];assert row["scene_hash"]==q["scene_hash"] and row["camera"]==q["render_camera"]
            assert row["short_png_hash_equal"]==(row["sha256"]==q["frame_sha256"])
        else:assert row["short_png_hash_equal"] is None
        shutil.copyfile(p,frames/p.name)
        report["frames"].append(row)
    report["shards"].append({"shard":i,"report_sha256":sha(d/"report.json"),"frame_count":90})
    save()
assert len(report["frames"])==len(list(frames.glob("*.png")))==720
assert sum(x["short_overlap"] for x in report["frames"])==144
report["short_png_exact_matches"]=sum(x["short_png_hash_equal"] is True for x in report["frames"])
cuts=[x["frame"] for prev,x in zip(report["frames"],report["frames"][1:]) if prev["camera"]!=x["camera"]]
assert cuts==[i+1 for i in range(1,720) if t["cues"][i-1]["camera"]!=t["cues"][i]["camera"]]
report["camera_cut_frames"]=cuts
assert [x["role"] for x in t["lines"]]==["Alex","Emma","Pip"]*2
audio=out/"dialogue-exact.wav";shutil.copyfile("story/dialogue.wav",audio)
assert sha(audio)==report["audio_sha256"]
with wave.open(str(audio),"rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,24000,720000,"NONE")
    pcm=w.readframes(720000)
assert len(pcm)==1440000
report["exact_pcm"]={"file":audio.name,"sha256":sha(audio),"sample_count":720000,"pcm_sha256":hashlib.sha256(pcm).hexdigest()}
# Preserve all six spoken lines and original silence; no montage or retiming.
video=out/"trio-full-030-diagnostic.mp4"
subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate","24","-start_number","1","-i",str(frames/"%04d.png"),"-i",str(audio),
 "-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-ar","24000","-ac","1","-movflags","+faststart",str(video)],check=True)
probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(video)]))
vs=[x for x in probe["streams"] if x["codec_type"]=="video"];au=[x for x in probe["streams"] if x["codec_type"]=="audio"]
assert len(vs)==len(au)==1 and len(probe["streams"])==2
v,a=vs[0],au[0]
assert v["codec_name"]=="h264" and (v["width"],v["height"])==(640,360) and v["avg_frame_rate"]=="24/1" and int(v["nb_read_frames"])==720
assert a["codec_name"]=="aac" and int(a["sample_rate"])==24000 and a["channels"]==1
assert abs(float(v["duration"])-30)<1e-6 and abs(float(a["duration"])-30)<.05 and abs(float(probe["format"]["duration"])-30)<.05
assert abs(float(v.get("start_time",0)))<.001 and abs(float(a.get("start_time",0)))<.001
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
decoded=subprocess.check_output(["ffmpeg","-v","error","-i",str(video),"-map","0:a:0","-f","s16le","-acodec","pcm_s16le","-"])
assert 720000<=len(decoded)//2<=721024
def samples(raw):
    a=array.array("h");a.frombytes(raw)
    if sys.byteorder!="little":a.byteswap()
    return a
x=samples(pcm);y=samples(decoded)[:len(x)];n=len(x)
sx,sy=sum(x),sum(y);xx=sum(v*v for v in x)-sx*sx/n;yy=sum(v*v for v in y)-sy*sy/n
corr=(sum(u*v for u,v in zip(x,y))-sx*sy/n)/math.sqrt(xx*yy)
assert math.isfinite(corr) and corr>.95
report.update(diagnostic_pass=True,frame_count=720,exact_scene_state_matches=720,duration_seconds=30,
 video={"file":video.name,"sha256":sha(video),"bytes":video.stat().st_size,"video_frames":720,"video_duration":float(v["duration"]),"audio_duration":float(a["duration"]),"decoded_audio_samples":len(decoded)//2,"decoded_audio_correlation":corr},
 limitations="Full chronological 30-second low-resolution diagnostic, not final production. Original PCM unchanged; AAC lossy. All integer frame hashes and prior sampled geometry inherited, no continuous collision, artistic naturalness, phoneme or listening approval. No new blend. Overlap PNG hash equality reported, not required for cross-run pixel reproducibility.")
save()
