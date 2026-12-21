"""X16 real-source intake gate; metadata is not visual or legal acceptance."""
import argparse,json,hashlib,wave
from pathlib import Path
import numpy as np
from musetalk_x1_contract import plan,RATE,SAMPLES_PER_FRAME
from musetalk_x2_worker import probe

def audit(manifest):
    manifest=Path(manifest).resolve();m=json.loads(manifest.read_text())
    if m.get("synthetic") is not False:raise ValueError("explicit real-source declaration required")
    if m["total_frames"]!=1800 or set(m["videos"])!={"Alex","Emma"}:raise ValueError("60-second dual source required")
    def path(x):
        p=(manifest.parent/x).resolve()
        if not p.is_file():raise ValueError("missing input")
        return p
    records={}
    for speaker in ("Alex","Emma"):
        p=path(m["videos"][speaker]);meta=m["provenance"][speaker]
        if not all(isinstance(meta.get(k),str) and meta[k].strip() for k in ("source","license","sha256")):raise ValueError("missing provenance")
        with p.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
        if digest!=meta["sha256"]:raise ValueError("source digest mismatch")
        if probe(p)!=(960,1080,30,1800):raise ValueError("source timeline mismatch")
        records[speaker]=dict(sha256=digest,source=meta["source"],license=meta["license"])
    if records["Alex"]["sha256"]==records["Emma"]["sha256"]:raise ValueError("duplicate source")
    jobs=plan(m["turns"],1800)
    if {j["speaker"] for j in jobs}!={"Alex","Emma"} or len(m["masks"])!=len(jobs) or len(m["subtitles"])!=2:raise ValueError("incomplete inputs")
    with wave.open(str(path(m["audio"])),"rb") as a:
        if (a.getframerate(),a.getnchannels(),a.getsampwidth(),a.getnframes())!=(RATE,1,2,1800*SAMPLES_PER_FRAME):raise ValueError("audio mismatch")
    for j,name in zip(jobs,m["masks"]):
        mask=np.load(path(name),mmap_mode="r",allow_pickle=False)
        if mask.shape!=(j["end_frame"]-j["start_frame"],1080,960):raise ValueError("mask shape mismatch")
        for i in range(0,len(mask),8):
            a=mask[i:i+8]
            if not np.isfinite(a).all() or np.any(a<0) or np.any(a>1):raise ValueError("invalid mask")
    for name in m["subtitles"]:
        if not path(name).read_text(encoding="utf-8").strip():raise ValueError("empty subtitle")
    return dict(sources=records,frames=1800,turns=len(jobs),metadata_validated=True,license_verified=False,visual_acceptance=False,hd_acceptance=False,inference=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--manifest",required=True);a=p.parse_args();print(json.dumps(audit(a.manifest),indent=2))
