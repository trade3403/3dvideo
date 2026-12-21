"""X15 explicit GPU dispatch-to-assembly entry point."""
import argparse,json,os,tempfile,sys,hashlib
from pathlib import Path
from unittest.mock import patch
from musetalk_x6_runtime import preflight
from musetalk_x3_dispatch import dispatch
from musetalk_x12_timeline import integrate
from musetalk_x1_contract import plan
from musetalk_x2_worker import probe

def pipeline(config,manifest,output):
    config=Path(config).resolve();manifest=Path(manifest).resolve();output=Path(output).resolve()
    cfg=json.loads(config.read_text());m=json.loads(manifest.read_text())
    worker_timeout=cfg.get("worker_timeout",2100)
    if type(worker_timeout) is not int or not 1<=worker_timeout<=3600:raise ValueError("invalid worker timeout")
    if output.exists():raise ValueError("existing output")
    def path(x):return (manifest.parent/x).resolve()
    videos={k:path(v) for k,v in m["videos"].items()}
    turns=m["turns"];total=m["total_frames"];jobs=plan(turns,total)
    masks=list(map(path,m["masks"]));subs=list(map(path,m["subtitles"]));audio=path(m["audio"])
    if not jobs or len(masks)!=len(jobs) or len(subs)!=2:raise ValueError("invalid manifest")
    if not all(p.is_file() for p in [*videos.values(),*masks,*subs,audio]):raise ValueError("missing input")
    command,gpu=preflight(cfg)
    if Path(command[1]).resolve()!=Path(cfg["root"]).resolve()/"scripts/inference.py":raise ValueError("upstream worker required")
    adapter=Path(__file__).with_name("musetalk_x7_cli.py")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage=Path(tmp)/"result";stage.mkdir()
        generated=Path(tmp)/"generated"
        with patch.dict(os.environ,{"MUSE_X7_CONFIG":str(config)}):
            records=dispatch(turns,total,videos,audio,[command[0],str(adapter)],generated,worker_timeout=worker_timeout)
        result=stage/"video.mp4"
        integrate(videos,turns,[generated/j["clip"] for j in records],masks,audio,subs,total,result)
        w,h,fps,n=probe(result)
        with result.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
        (stage/"audit.json").write_text(json.dumps(dict(worker_completed=True,gpu=gpu,turns=len(records),width=w,height=h,fps=str(fps),frames=n,sha256=digest,hd_acceptance=False,visual_acceptance=False),indent=2))
        stage.rename(output)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("config","manifest","output"):p.add_argument("--"+n,required=True)
    a=p.parse_args();pipeline(a.config,a.manifest,a.output)
