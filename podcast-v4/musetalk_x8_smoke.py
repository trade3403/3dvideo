"""X8 explicit GPU smoke run; never marks visual acceptance."""
import argparse, hashlib, json, os, subprocess, sys, wave
from pathlib import Path
from musetalk_x2_worker import probe
from musetalk_x6_runtime import preflight
from musetalk_x1_contract import RATE,SAMPLES_PER_FRAME

def smoke(config,video,audio,output):
    config,video,audio,output=map(lambda x:Path(x).resolve(),(config,video,audio,output))
    cfg=json.loads(config.read_text())
    w,h,fps,n=probe(video)
    if fps!=30 or not 30<=n<=300:raise ValueError("smoke requires 1–10 seconds at 30fps")
    with wave.open(str(audio),"rb") as a:
        if (a.getframerate(),a.getnchannels(),a.getsampwidth(),a.getnframes())!=(RATE,1,2,n*SAMPLES_PER_FRAME):raise ValueError("audio timeline mismatch")
    command,gpu=preflight(cfg)
    adapter=Path(__file__).with_name("musetalk_x7_cli.py")
    if Path(command[1]).resolve()!=(Path(cfg["root"]).resolve()/"scripts/inference.py"):raise ValueError("X8 requires upstream inference entry point")
    env=dict(os.environ,MUSE_X7_CONFIG=str(config))
    output.mkdir(parents=True,exist_ok=False)
    result=output/"smoke.mp4"
    subprocess.run([command[0],str(adapter),"--video",str(video),"--audio",str(audio),"--output",str(result)],env=env,check=True,timeout=1900)
    if probe(result)!=(w,h,fps,n):raise ValueError("output timeline mismatch")
    with result.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    audit=dict(worker_completed=True,gpu=gpu,frames=n,width=w,height=h,fps=30,sha256=digest,hd_acceptance=False,visual_acceptance=False)
    (output/"audit.json").write_text(json.dumps(audit,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("config","video","audio","output"):p.add_argument("--"+name,required=True)
    a=p.parse_args()
    smoke(a.config,a.video,a.audio,a.output)
