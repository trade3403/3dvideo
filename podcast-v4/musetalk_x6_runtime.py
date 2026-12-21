"""X6 external GPU runtime preflight and explicit worker entry point."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
from musetalk_x2_worker import run_worker

def preflight(config):
    root=Path(config["root"]).resolve()
    python=Path(config["python"]).absolute()
    worker=(root/config["worker"]).resolve()
    if not python.is_file() or not worker.is_file() or not worker.is_relative_to(root):
        raise ValueError("missing runtime or worker")
    models=config["models"]
    if not models:raise ValueError("model manifest empty")
    for name,digest in models.items():
        path=(root/name).resolve()
        if not path.is_relative_to(root) or not path.is_file():raise ValueError("missing model: "+name)
        with path.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=digest:raise ValueError("model digest mismatch: "+name)
    probe=subprocess.run([str(python),"-c","import torch,json; print(json.dumps(dict(cuda=torch.cuda.is_available(),devices=torch.cuda.device_count())))"],cwd=root,check=True,capture_output=True,text=True,timeout=60)
    gpu=json.loads(probe.stdout.strip().splitlines()[-1])
    if not gpu["cuda"] or gpu["devices"]<1:raise RuntimeError("CUDA unavailable")
    return [str(python),str(worker)],gpu

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config",type=Path,required=True)
    p.add_argument("--video",type=Path)
    p.add_argument("--audio",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--frames",type=int)
    p.add_argument("--preflight-only",action="store_true")
    a=p.parse_args()
    config=json.loads(a.config.read_text())
    command,gpu=preflight(config)
    if a.preflight_only:
        print(json.dumps(dict(gpu=gpu,inference=False,hd_acceptance=False)))
        return
    if not all((a.video,a.audio,a.output,a.frames)):p.error("video, audio, output and frames required")
    result=run_worker(command,a.video,a.audio,a.output,a.frames)
    print(json.dumps(dict(result=result,gpu=gpu,worker_executed=True,hd_acceptance=False)))

if __name__=="__main__":main()
