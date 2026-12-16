"""Run upstream MuseTalk V1.5 with approved sources, CUDA required, no silent CPU fallback."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

def safe(path):
    path = path.resolve()
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", str(path)):
        raise ValueError("MuseTalk upstream shell commands require shell-safe paths")
    return path

def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def main():
    import torch
    p = argparse.ArgumentParser()
    p.add_argument("--musetalk", type=Path, required=True)
    p.add_argument("--prepared", type=Path, required=True)
    p.add_argument("--assets", type=Path, required=True, help="JSON with Alex and Emma path, sha256 and rights approval")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    root, prep, out = map(safe, (a.musetalk,a.prepared,a.out))
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    if torch.cuda.mem_get_info()[0] < 4*1024**3:
        raise RuntimeError("Insufficient free GPU memory for pilot")
    if not (root/"models/musetalkV15/unet.pth").is_file():
        raise RuntimeError("Official V1.5 weights not installed")
    assets = json.loads(a.assets.read_text())
    timeline = json.loads((prep/"timeline.json").read_text())
    sources = {}
    for host in ("Alex","Emma"):
        asset = assets[host]
        source = safe(a.assets.resolve().parent/asset["path"])
        if not asset.get("rights_approved") or not asset.get("rights_evidence"):
            raise RuntimeError("No verified permission recorded for "+host)
        if source.suffix.lower() != ".mp4" or sha256_file(source) != asset["sha256"]:
            raise RuntimeError("Invalid source or hash mismatch")
        sources[host] = source
    out.mkdir(parents=True, exist_ok=False)
    configs = {}
    for e in timeline["cues"]:
        i = e["index"]
        # Normalize source videos without changing the originals.
        source = out/f"host_{e['speaker']}.mp4"
        if not source.exists():
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(sources[e["speaker"]]),"-an","-vf",
                "fps=25,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
                "-c:v","libx264","-pix_fmt","yuv420p",str(source)],check=True)
        configs[f"turn_{i:02}"] = {"video_path":str(source),"audio_path":str(safe(prep/e["inference_audio"])),"result_name":f"turn_{i:02}.mp4"}
    config = out/"inference.json"
    config.write_text(json.dumps(configs,indent=2))
    model_commit = subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    # Run official entrypoint in this isolated GPU interpreter, so torch peak counters are observable.
    os.chdir(root)
    sys.path.insert(0,str(root))
    sys.argv = ["scripts.inference","--inference_config",str(config),"--result_dir",str(out/"results"),
                "--unet_model_path","models/musetalkV15/unet.pth","--unet_config","models/musetalkV15/musetalk.json",
                "--version","v15","--batch_size","2","--use_float16","--fps","25"]
    import runpy
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    runpy.run_module("scripts.inference",run_name="__main__")
    torch.cuda.synchronize()
    for e in timeline["cues"]:
        file = out/"results/v15"/f"turn_{e['index']:02}.mp4"
        if not file.is_file() or file.stat().st_size == 0:
            raise RuntimeError("Upstream failed to produce "+str(file))
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(file),"-f","null","-"],check=True)
    report = {"gpu":torch.cuda.get_device_name(),"musetalk_commit":model_commit,"elapsed_s":time.monotonic()-start,
              "peak_torch_allocated_bytes":torch.cuda.max_memory_allocated(),"peak_torch_reserved_bytes":torch.cuda.max_memory_reserved(),
              "gpu_inference":True,"visual_acceptance":False}
    (out/"inference-report.json").write_text(json.dumps(report,indent=2))
if __name__ == "__main__":
    main()
