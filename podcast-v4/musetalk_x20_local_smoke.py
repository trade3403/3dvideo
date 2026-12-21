"""X20 local real GPU smoke: trim existing media, run X8, publish atomically."""
import argparse,json,tempfile,subprocess
from pathlib import Path
from musetalk_x2_worker import probe
from musetalk_x8_smoke import smoke

def run(config,video,audio,output,seconds=3):
    config,video,audio,output=map(lambda x:Path(x).resolve(),(config,video,audio,output))
    if type(seconds) is not int or not 1<=seconds<=10:raise ValueError("seconds must be 1–10")
    if output.exists() or not all(p.is_file() for p in (config,video,audio)):raise ValueError("existing output or missing input")
    cfg=json.loads(config.read_text())
    if cfg.get("low_memory") is not True:raise ValueError("explicit low_memory=true required")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        p=Path(tmp);v=p/"clip.mp4";a=p/"clip.wav";stage=p/"result"
        subprocess.run(["ffmpeg","-v","error","-i",str(video),"-vf","fps=30","-frames:v",str(seconds*30),"-an","-c:v","libx264","-pix_fmt","yuv420p",str(v)],check=True,timeout=120)
        if probe(v)[2:]!=(30,seconds*30):raise ValueError("short source video")
        subprocess.run(["ffmpeg","-v","error","-i",str(audio),"-t",str(seconds),"-vn","-ac","1","-ar","48000","-c:a","pcm_s16le",str(a)],check=True,timeout=120)
        smoke(config,v,a,stage)
        stage.rename(output)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("config","video","audio","output"):p.add_argument("--"+n,required=True)
    p.add_argument("--seconds",type=int,default=3)
    a=p.parse_args();run(a.config,a.video,a.audio,a.output,a.seconds)
