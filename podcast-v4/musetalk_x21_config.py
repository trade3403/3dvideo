"""X21 explicit local config inventory, no model download or installation."""
import argparse,hashlib,json
from pathlib import Path

def build(base,unet,config,whisper):
    base=Path(base).resolve();root=(base/"model/source").resolve()
    python=base/"env/bin/python"
    if not python.is_file() or not (root/"scripts/inference.py").is_file():raise ValueError("missing runtime")
    def inside(name):
        p=(root/name).resolve()
        if not p.is_relative_to(root):raise ValueError("path outside model root")
        return p
    u,c,w=map(inside,(unet,config,whisper))
    if not u.is_file() or not c.is_file() or not w.is_dir():raise ValueError("missing explicit model paths")
    files={u,c}
    for p in (root/"models").rglob("*"):
        if p.is_file():files.add(inside(p))
    whisper_files={inside(p) for p in w.rglob("*") if p.is_file()}
    if not whisper_files:raise ValueError("empty whisper directory")
    files.update(whisper_files)
    models={}
    for p in sorted(files):
        if p.stat().st_size==0:raise ValueError("empty model file: "+str(p))
        with p.open("rb") as f:models[str(p.relative_to(root))]=hashlib.file_digest(f,"sha256").hexdigest()
    return dict(root=str(root),python=str(python),worker="scripts/inference.py",unet=str(u),config=str(c),whisper=str(w),models=models,low_memory=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("base","unet","config","whisper","output"):p.add_argument("--"+n,required=True)
    a=p.parse_args();out=Path(a.output)
    if out.exists():raise ValueError("existing output")
    cfg=build(a.base,a.unet,a.config,a.whisper)
    with out.open("x") as f:json.dump(cfg,f,indent=2)
