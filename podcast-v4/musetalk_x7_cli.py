"""X7 adapter for external MuseTalk v1.5 scripts.inference CLI."""
import argparse, json, os, subprocess, sys, tempfile, re
from pathlib import Path
from musetalk_x2_worker import probe

def low_memory_flags(helptext):
    for flag in ("--batch_size","--use_float16"):
        if not re.search(r"(?<![\w-])"+re.escape(flag)+r"(?![\w-])",helptext):
            raise ValueError("upstream missing low-memory option: "+flag)
    return ["--batch_size","1","--use_float16"]

def infer(root,video,audio,output,unet,config,whisper,low_memory=False):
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
        if low_memory:
            helptext=subprocess.check_output([sys.executable,"-m","scripts.inference","--help"],cwd=root,text=True,stderr=subprocess.STDOUT,timeout=120)
            cmd.extend(low_memory_flags(helptext))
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
    infer(cfg["root"],a.video,a.audio,a.output,cfg["unet"],cfg["config"],cfg["whisper"],low_memory=cfg.get("low_memory") is True)

if __name__=="__main__":main()
