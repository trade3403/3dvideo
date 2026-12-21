"""X18 read-only local deployment audit; never installs or changes runtime."""
import argparse,json,subprocess,sys
from pathlib import Path

def command(args,timeout=120):
    p=subprocess.run([str(x) for x in args],capture_output=True,text=True,timeout=timeout,check=True)
    return p.stdout

def inspect(base,media):
    base=Path(base).resolve()
    py=base/"env/bin/python";root=base/"model/source"
    if not py.is_file() or not (root/"scripts/inference.py").is_file():raise ValueError("existing runtime incomplete")
    gpu=json.loads(command([py,"-c",'''import torch,json
assert torch.cuda.is_available()
x=torch.ones((256,256),device="cuda",dtype=torch.float16)
y=x@x
torch.cuda.synchronize()
assert float(y[0,0])==256
print(json.dumps(dict(torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(0),total_bytes=torch.cuda.get_device_properties(0).total_memory,fp16_matmul=True)))''']))
    helptext=command([py,"-m","pip","--version"])
    models=[dict(path=str(p.relative_to(root)),bytes=p.stat().st_size) for p in sorted((root/"models").rglob("*")) if p.is_file()]
    if not models:raise ValueError("no model files")
    candidates=[]
    for name in media:
        p=Path(name).resolve()
        if not p.is_file():raise ValueError("missing candidate")
        data=json.loads(command(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,avg_frame_rate,nb_frames,duration","-of","json",p]))
        stream=data["streams"][0]
        candidates.append(dict(path=str(p),stream=stream,nominal_x16_match=stream.get("width")==960 and stream.get("height")==1080 and stream.get("avg_frame_rate")=="30/1" and stream.get("nb_frames")=="1800"))
    return dict(gpu=gpu,models=models,candidates=candidates,pip=helptext.strip(),inference=False,visual_acceptance=False,hd_acceptance=False)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",required=True);p.add_argument("--media",nargs="+",required=True)
    a=p.parse_args();print(json.dumps(inspect(a.base,a.media),indent=2))
