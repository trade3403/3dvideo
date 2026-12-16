"""Validate and normalize authorized moving host footage before MuseTalk rendering.

Mechanical motion measures reject frozen images, not prove natural expressions.
Human review and explicit rights evidence are still required.
"""
import argparse, hashlib, json, subprocess, math
from pathlib import Path

HOSTS=("Alex","Emma")

def run(*args):
    subprocess.run([str(x) for x in args],check=True,stdin=subprocess.DEVNULL)

def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_streams","-show_format","-of","json",str(path)]))

def validate_entry(entry,root,studio_id):
    required=("file","sha256","rights_evidence","identity_reference_sha256","studio_id","rights_approved","motion_review_approved","identity_review_approved")
    if any(k not in entry for k in required):
        raise ValueError("Incomplete source provenance or review")
    if not all(entry[k] is True for k in ("rights_approved","motion_review_approved","identity_review_approved")):
        raise ValueError("Source rights, identity and natural-motion review must be explicitly approved")
    if entry["studio_id"]!=studio_id or not str(entry["rights_evidence"]).strip():
        raise ValueError("Studio or rights evidence mismatch")
    for k in ("sha256","identity_reference_sha256"):
        if len(entry[k])!=64 or any(ch not in "0123456789abcdef" for ch in entry[k]):
            raise ValueError("Invalid SHA256")
    raw=Path(entry["file"])
    if raw.is_absolute() or ".." in raw.parts:
        raise ValueError("Source path must be relative")
    file=(root/raw).resolve()
    if not file.is_relative_to(root.resolve()) or not file.is_file():
        raise ValueError("Invalid source file")
    h=hashlib.sha256()
    with file.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    if h.hexdigest()!=entry["sha256"]:raise ValueError("Source checksum mismatch")
    return file

def normalize(src,dst,min_seconds):
    v=probe(src)["streams"][0]
    w,h=v["width"],v["height"]
    duration=float(probe(src)["format"]["duration"])
    if w<1280 or h<720 or abs(w/h-16/9)>0.02 or duration<min_seconds:
        raise ValueError("Need native 16:9 footage >=1280x720 and minimum duration")
    run("ffmpeg","-nostdin","-v","error","-y","-i",src,"-map","0:v:0","-an","-vf","fps=25,scale=1920:1080:flags=lanczos,setsar=1","-c:v","libx264","-preset","fast","-crf","18","-pix_fmt","yuv420p","-movflags","+faststart",dst)
    info=probe(dst)["streams"][0]
    if (info["width"],info["height"],info["avg_frame_rate"],info["codec_name"])!=(1920,1080,"25/1","h264"):
        raise ValueError("Normalized format mismatch")
    # Downsample in space and time, measuring actual frame changes without retaining full video in RAM.
    raw=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",str(dst),"-t",str(min_seconds),"-vf","fps=5,scale=96:54,format=gray","-f","rawvideo","pipe:1"])
    n=96*54
    frames=[raw[i:i+n] for i in range(0,len(raw),n)]
    if len(frames)<min_seconds*5-1 or len(frames[-1])!=n:raise ValueError("Incomplete motion sample")
    deltas=[sum(abs(x-y) for x,y in zip(a,b))/n for a,b in zip(frames,frames[1:])]
    ratio=sum(d>0.1 for d in deltas)/len(deltas)
    if ratio<0.6 or max(deltas)<0.2:raise ValueError("Frozen/static source rejected")
    return dict(frames=int(info["nb_frames"]),duration_s=float(info["duration"]),motion_sample_fraction=ratio,mean_motion_delta=sum(deltas)/len(deltas),natural_motion_automatically_verified=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    manifest=json.loads(a.manifest.read_text())
    if manifest.get("studio_id")!="studio-tech-v2" or set(manifest.get("hosts",{}))!=set(HOSTS):
        raise ValueError("Two fixed hosts and unified studio required")
    if manifest.get("internal_fixture") is not False:raise ValueError("Test fixtures are not approved source footage")
    root=a.manifest.resolve().parent
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    reports={}
    for host in HOSTS:
        entry=manifest["hosts"][host]
        src=validate_entry(entry,root,manifest["studio_id"])
        reports[host]=normalize(src,out/(host+".mp4"),12)
    (out/"report.json").write_text(json.dumps(dict(hosts=reports,studio_id=manifest["studio_id"],input_gate_passed=True,visual_acceptance=False,final_video=False),indent=2))
    print("PODCAST_DYNAMIC_INPUT_GATE_PASSED",json.dumps(reports))

if __name__=="__main__":main()
