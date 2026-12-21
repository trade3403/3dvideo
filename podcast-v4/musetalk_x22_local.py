"""X22 local smoke orchestration; explicit model paths, isolated output."""
import argparse,json,tempfile
from pathlib import Path
from musetalk_x21_config import build
from musetalk_x20_local_smoke import run

def execute(base,unet,config,whisper,video,audio,output,seconds=3):
    output=Path(output).resolve()
    if output.exists():raise ValueError("existing output")
    cfg=build(base,unet,config,whisper)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        p=Path(tmp);c=p/"runtime.json";stage=p/"result"
        c.write_text(json.dumps(cfg,indent=2))
        run(c,video,audio,stage,seconds)
        if not (stage/"smoke.mp4").is_file() or not (stage/"audit.json").is_file():raise ValueError("missing smoke result")
        c.replace(stage/"runtime.json")
        stage.rename(output)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("base","unet","config","whisper","video","audio","output"):p.add_argument("--"+n,required=True)
    p.add_argument("--seconds",type=int,default=3)
    a=p.parse_args();execute(a.base,a.unet,a.config,a.whisper,a.video,a.audio,a.output,a.seconds)
