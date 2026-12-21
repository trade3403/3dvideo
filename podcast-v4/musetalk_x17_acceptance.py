"""X17 gated real-source pipeline and technical acceptance; human review remains required."""
import argparse,json,tempfile,subprocess,hashlib
from pathlib import Path
from musetalk_x16_intake import audit
from musetalk_x15_pipeline import pipeline
from musetalk_x2_worker import probe

def verify(video):
    if probe(video)!=(1920,1080,30,1800):raise ValueError("final video timeline mismatch")
    streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(video)],timeout=120))["streams"]
    if [s["codec_type"] for s in streams]!=["video","audio","subtitle","subtitle"]:raise ValueError("stream mismatch")
    if [s.get("tags",{}).get("language") for s in streams[2:]]!=["eng","zho"]:raise ValueError("subtitle language mismatch")
    if abs(float(streams[1]["duration"])-60)>0.05:raise ValueError("audio duration mismatch")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True,timeout=600)
    with Path(video).open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    return dict(technical_pass=True,frames=1800,width=1920,height=1080,fps=30,sha256=digest,visual_acceptance=False,hd_acceptance=False,review_required=["lip_sync","motion","blinking","expression","lighting","subtitle_accuracy","audio_quality","source_rights"])

def run(config,manifest,output):
    output=Path(output).resolve()
    if output.exists():raise ValueError("existing output")
    intake=audit(manifest)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage=Path(tmp)/"result"
        pipeline(config,manifest,stage)
        result=verify(stage/"video.mp4")
        (stage/"acceptance.json").write_text(json.dumps(dict(intake=intake,technical=result),indent=2))
        stage.rename(output)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("config","manifest","output"):p.add_argument("--"+n,required=True)
    a=p.parse_args();run(a.config,a.manifest,a.output)
