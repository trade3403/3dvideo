"""X7 adapter for external MuseTalk v1.5 scripts.inference CLI."""
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path
from musetalk_x2_worker import probe

def infer(root,video,audio,output,unet,config,whisper):
    root,video,audio,output,unet,config,whisper=map(lambda x:Path(x).resolve(),(root,video,audio,output,unet,config,whisper))
    if output.exists():raise ValueError("existing output")
    for f in (root/"scripts/inference.py",video,audio,unet,config):
        if not f.is_file():raise ValueError("missing file: "+str(f))
    if not whisper.is_dir():raise ValueError("missing whisper directory")
    expected=probe(video)
    if expected[2]!=30:raise ValueError("expected 30fps")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        p=Path(tmp);job=p/"job.yaml";results=p/"results";results.mkdir()
        job.write_text(json.dumps({"task_0":{"video_path":str(video),"audio_path":str(audio)}}))
        cmd=[sys.executable,"-m","scripts.inference","--inference_config",str(job),"--result_dir",str(results),"--unet_model_path",str(unet),"--unet_config",str(config),"--whisper_dir",str(whisper),"--version","v15","--fps","30"]
        subprocess.run(cmd,cwd=root,check=True,timeout=1800)
        candidates=list(results.rglob("*.mp4"))
        if len(candidates)!=1:raise ValueError("expected exactly one result video")
        if probe(candidates[0])!=expected:raise ValueError("output timeline mismatch")
        candidates[0].replace(output)

def main():
    p=argparse.ArgumentParser()
    for n in ("video","audio","output"):p.add_argument("--"+n,required=True)
    a=p.parse_args()
    cfg=json.loads(Path(os.environ["MUSE_X7_CONFIG"]).read_text())
    infer(cfg["root"],a.video,a.audio,a.output,cfg["unet"],cfg["config"],cfg["whisper"])

if __name__=="__main__":main()
