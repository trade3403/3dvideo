"""Join two verified chapter videos without re-rendering or re-encoding video."""
import hashlib,json,subprocess,wave,shutil
from pathlib import Path
P=Path
out=P("output");out.mkdir(exist_ok=True)
work=P("join-work");work.mkdir(exist_ok=True)
roots=[P("chapter01"),P("chapter02")]
source=P("chapters/output")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def ff(*args):subprocess.run(["ffmpeg","-v","error","-xerror","-y",*map(str,args)],check=True)
def probe(p):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-of","json",str(p)]))["streams"]
def check(p,n,seconds,audio=True):
    streams=probe(p);assert len(streams)==(2 if audio else 1)
    v=next(s for s in streams if s["codec_type"]=="video")
    assert v["codec_name"]=="h264" and (v["width"],v["height"])==(960,540)
    assert v["avg_frame_rate"]=="24/1" and int(v["nb_read_frames"])==int(v["nb_frames"])==n
    assert abs(float(v["duration"])-seconds)<.001 and abs(float(v["start_time"]))<.001
    if audio:
        a=next(s for s in streams if s["codec_type"]=="audio")
        assert a["codec_name"]=="aac" and int(a["sample_rate"])==24000 and a["channels"]==1
        assert abs(float(a["duration"])-seconds)<.001 and abs(float(a["start_time"]))<.001
    ff("-i",p,"-f","null","-")
    return v
def frame_hashes(p,n):
    raw=subprocess.check_output(["ffmpeg","-v","error","-xerror","-i",str(p),"-map","0:v:0","-f","framemd5","-"],text=True)
    rows=[x.split(",") for x in raw.splitlines() if x and not x.startswith("#")]
    assert len(rows)==n
    assert [int(x[2]) for x in rows]==list(range(n)),(p,"nonconsecutive decoded timestamps")
    assert all(int(x[3])==1 for x in rows)
    return [x[-1].strip() for x in rows]
def pcm(p,n):
    with wave.open(str(p),"rb") as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,24000,n)
        x=w.readframes(n)
    assert len(x)==2*n
    return x
video_hashes=["5172fd00c4cfde45b1bc8d57c03471805ef28079e580a0bbc025257285ab4f47","43b92d5fe4e0a7912d1af7f40ae333c0f7e83a91da39991b6f2450fcdf624a34"]
audio_hash="d5b0150ae9cc6b8a913469ea71c4b97cdebee172159b8780e4765e9bc0b05b8a"
timeline_hash="86762126a7f9c9d047ed635d54e5222ca3066cdd970ec4d5c67b83031a585380"
subtitle_hash="f72bbfe76f23a32492d9374fdcbe5e6721c93df4f5f0ae5cdbf1524beba728a3"
assert sha(source/"dialogue.wav")==audio_hash and sha(source/"timeline.json")==timeline_hash and sha(source/"dialogue.srt")==subtitle_hash
t=read(source/"timeline.json");ar=read(source/"report.json")
assert ar["diagnostic_pass"] and ar["first_chapter_pcm_reused"] and ar["first_video_sha256"]==video_hashes[0]
assert (t["frames"],t["fps"],t["sample_rate"],len(t["lines"]),len(t["shots"]))==(1440,24,24000,12,25)
assert pcm(source/"dialogue.wav",1440000)==b"".join(pcm(source/f"chapter{i:02d}/dialogue.wav",720000) for i in (1,2))
frames=[];chapters=[];jaw=[];combined_lines=[]
for i,root in enumerate(roots):
    local=read(root/"timeline.json");rep=read(root/"report.json")
    chapter=t["chapters"][i];off=i*720
    assert (chapter["first_frame"],chapter["last_frame"])==(off+1,off+720)
    assert rep["diagnostic_pass"] and rep["decoded"] and rep["frames"]==720
    assert sha(root/"dialogue.mp4")==rep["mp4_sha256"]==video_hashes[i]
    assert sha(root/"timeline.json")==rep["source_timeline_sha256"]==chapter["timeline_sha256"]
    assert sha(source/chapter["directory"]/"dialogue.wav")==rep["source_audio_sha256"]==chapter["audio_sha256"]
    assert sha(root/"dialogue.srt")==rep["subtitle_sha256"]
    assert sha(root/"dialogue.srt")==sha(source/chapter["directory"]/"dialogue.srt")
    assert local["story_id"]==chapter["id"] and len(local["shots"])==13 and len(local["lines"])==6
    check(root/"dialogue.mp4",720,30)
    frames.extend(frame_hashes(root/"dialogue.mp4",720))
    rows=read(root/"frame-expressions.json")
    assert [x["frame"] for x in rows]==list(range(1,721))
    for x in rows:x["frame"]+=off
    combined_lines.extend(rows)
    for l,g,j in zip(local["lines"],t["lines"][i*6:i*6+6],rep["speaker_jaw_checks"]):
        assert g["role"]==l["role"]==j["role"] and g["text"]==l["text"]
        assert g["start"]==l["start"]+off==j["start"]+off and g["end"]==l["end"]+off==j["end"]+off
        assert j["active_jaw_peak"]>.2 and j["other_jaw_peak"]<.1
        jaw.append(dict(j,start=j["start"]+off,end=j["end"]+off))
    # Strip chapter AAC tracks BEFORE concat: their priming otherwise shifts video PTS.
    silent=work/f"video{i+1}.mp4"
    ff("-i",root/"dialogue.mp4","-map","0:v:0","-an","-c:v","copy",silent)
    check(silent,720,30,False)
    chapters.append({"story_id":local["story_id"],"mp4_sha256":video_hashes[i],"frames":720,"source_audio_sha256":chapter["audio_sha256"]})
seam=read(roots[1]/"chapter-seam-report.json")
assert seam["diagnostic_pass"] and (seam["first_global_frame"],seam["second_global_frame"])==(720,721)
assert seam["first_blend_sha256"]=="449eafa22aecac12378e6a006e413ff9e1f66e1a45fd51d93255a03c4aaaf333"
assert seam["second_blend_sha256"]=="addd6388fe0df60a40d2b9d46931f6a120eae22308460a8b2c6de134a0de73b1"
assert [x["frame"] for x in combined_lines]==list(range(1,1441))
shots={}
for s in t["shots"]:
    for f in range(s["start"],s["end"]+1):
        assert f not in shots;shots[f]=s
assert sorted(shots)==list(range(1,1441))
assert all(x["camera"]==shots[x["frame"]]["camera"] and x["view"]==shots[x["frame"]]["view"] for x in combined_lines)
cuts=[{"start":x["frame"],"camera":x["camera"],"view":x["view"]} for i,x in enumerate(combined_lines) if i==0 or x["camera"]!=combined_lines[i-1]["camera"]]
assert cuts==[{k:s[k] for k in ("start","camera","view")} for s in t["shots"]]
def stamp(f):
    m=round(f/24*1000);h,m=divmod(m,3600000);mi,m=divmod(m,60000);s,ms=divmod(m,1000)
    return f"{h:02d}:{mi:02d}:{s:02d},{ms:03d}"
expected="\n".join(f'{i+1}\n{stamp(l["start"]-1)} --> {stamp(l["end"])}\n{l["role"]}: {l["text"]}\n' for i,l in enumerate(t["lines"]))
assert (source/"dialogue.srt").read_text()==expected
(work/"concat.txt").write_text("file 'video1.mp4'\nduration 30\nfile 'video2.mp4'\nduration 30\n")
video=out/"dialogue.mp4"
ff("-f","concat","-safe","0","-i",work/"concat.txt","-i",source/"dialogue.wav","-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","128k","-movflags","+faststart",video)
check(video,1440,60)
final_hashes=frame_hashes(video,1440)
assert final_hashes==frames,"decoded video pixels changed"
for name in ("dialogue.srt","timeline.json","dialogue.wav"):shutil.copyfile(source/name,out/name)
shutil.copyfile(roots[1]/"chapter-seam-report.json",out/"chapter-seam-report.json")
(out/"frame-expressions.json").write_text(json.dumps(combined_lines,indent=2))
report={"diagnostic_pass":True,"frames":1440,"fps":24,"duration_seconds":60,"resolution":[960,540],
        "audio_samples":1440000,"chapters":chapters,"camera_cuts":cuts,"speaker_jaw_checks":jaw,
        "video_stream_copy":True,"decoded_frame_hashes_match":1440,"pcm_exact_concat":True,"decoded":True,
        "boundary_pixel_hash_equal":frames[719]==frames[720],"chapter_geometry_seam_pass":True,
        "mp4_sha256":sha(video),"source_audio_sha256":audio_hash,"source_timeline_sha256":timeline_hash,"subtitle_sha256":subtitle_hash,
        "visual_acceptance":False,"phoneme_sync_verified":False,"continuous_collision_verified":False,
        "limitations":"Verified decoded pixels match both frozen clips; independent lossy encodes need not have identical boundary pixels. Fresh AAC from exact joined source PCM. No listening, artistic or continuous collision acceptance; no new Blender renders."}
(out/"report.json").write_text(json.dumps(report,indent=2))
print("STORY60_ASSEMBLE_RESULT",json.dumps(report),flush=True)
