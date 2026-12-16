"""Strict candidate intake: dimensions and hashes are mechanical; origin and rights require review."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image
from compose import check, extract

REQUIRED = {"Alex": {"Alex"}, "Emma": {"Emma"}, "wide": {"Alex", "Emma"}}
REVIEW = ("native_origin", "identity", "half_body", "studio_continuity", "rights")
def file_in(root, rel):
    p = (root / rel).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file():
        raise ValueError("Missing or unsafe asset path")
    return p
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def overlap(a,b):
    return max(a[0],b[0]) < min(a[2],b[2]) and max(a[1],b[1]) < min(a[3],b[3])
def validate(manifest, root):
    if manifest.get("scene_id") != "studio-tech-v3":
        raise ValueError("Mismatched studio")
    cameras = manifest["cameras"]
    if set(cameras) != set(REQUIRED):
        raise ValueError("Require Alex, Emma and shared wide reference")
    verified = {}
    used = set()
    for camera, hosts in REQUIRED.items():
        e = cameras[camera]
        p = file_in(root, e["file"])
        digest = sha(p)
        if digest != e["sha256"] or digest in used:
            raise ValueError("Hash mismatch or duplicate shot")
        used.add(digest)
        if e.get("internal_fixture") is not False or e.get("upscaled_v2") is not False:
            raise ValueError("Fixture or upscaled V2 is not a native V3 candidate")
        for key in ("source_evidence", "rights_evidence", "native_origin_evidence"):
            if not isinstance(e.get(key), str) or not e[key].strip():
                raise ValueError("Missing evidence: "+key)
        review = e.get("review", {})
        if any(review.get(key) is not True for key in REVIEW):
            raise ValueError("Human review still pending")
        if not str(e.get("reviewer","")).strip():
            raise ValueError("Missing review record")
        if set(e["faces"]) != hosts:
            raise ValueError("Unexpected host layout")
        with Image.open(p) as im:
            scene = im.convert("RGB")
        boxes = {host:tuple(box) for host,box in e["faces"].items()}
        for box in boxes.values():
            if len(box)!=4 or any(type(x) is not int for x in box):
                raise ValueError("Face ROI must use integer coordinates")
            check(scene,box)
        if camera=="wide" and overlap(*boxes.values()):
            raise ValueError("Wide face ROIs overlap")
        if camera=="wide" and boxes["Alex"][0]>=boxes["Emma"][0]:
            raise ValueError("Wide layout violates established camera axis")
        verified[camera] = dict(file=str(p),sha256=digest,size=list(scene.size),
                                faces={h:list(b) for h,b in boxes.items()})
    return verified

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    root=a.manifest.resolve().parent
    verified=validate(json.loads(a.manifest.read_text()),root)
    a.out.mkdir(parents=True,exist_ok=False)
    for cam,e in verified.items():
        with Image.open(e["file"]) as im:
            scene=im.convert("RGB")
        for host,box in e["faces"].items():
            extract(scene,box).save(a.out/f"{cam}-{host}.png")
    (a.out/"verified.json").write_text(json.dumps(dict(cameras=verified,
        evidence_attested=True, neural_motion_verified=False, final_video=False),indent=2))
if __name__=="__main__":main()
