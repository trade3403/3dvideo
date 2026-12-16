"""Internal motion smoke: actual LivePortrait on four candidate ROIs, no lip-sync or visual approval."""
import argparse, hashlib, json, math, os, sys, time
from pathlib import Path
import numpy as np
import torch
from PIL import Image,ImageDraw,ImageFilter
from compose import extract
from render import render_frame
from assemble import encode
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser()
    for k in ("archive","upstream","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    root=a.archive.resolve();upstream=a.upstream.resolve();out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    report=json.loads((root/"archive-report.json").read_text())
    assert report["all_geometry_ready"] and report["visual_acceptance"] is False
    manifest=json.loads((root/"native-manifest.review-required.json").read_text())
    torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
    torch.manual_seed(42)
    sys.path.insert(0,str(upstream))
    from src.config.inference_config import InferenceConfig
    from src.live_portrait_wrapper import LivePortraitWrapper
    wrapper=LivePortraitWrapper(InferenceConfig(flag_force_cpu=True,flag_use_half_precision=False,flag_do_torch_compile=False))
    n=25
    # Conservative soft mask; source-specific mask and seam review still pending.
    mask=Image.new("L",(512,512),0)
    ImageDraw.Draw(mask).ellipse((44,38,468,474),fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(10))
    ImageDraw.Draw(mask).rectangle((0,0,511,3),fill=0)
    ImageDraw.Draw(mask).rectangle((0,508,511,511),fill=0)
    ImageDraw.Draw(mask).rectangle((0,0,3,511),fill=0)
    ImageDraw.Draw(mask).rectangle((508,0,511,511),fill=0)
    mask.save(out/"research-mask.png")
    reports=[];start=time.monotonic()
    for cam in ("Alex","Emma","wide"):
        e=manifest["cameras"][cam];f=root/e["file"]
        assert sha(f)==e["sha256"]
        with Image.open(f) as im:scene=im.convert("RGB")
        faces={h:tuple(b) for h,b in e["faces"].items()}
        assert len(faces)==(2 if cam=="wide" else 1)
        prep={}
        with torch.inference_mode():
            for host,box in faces.items():
                crop=extract(scene,box)
                crop.save(out/f"{cam}-{host}-source.png")
                x=wrapper.prepare_source(np.array(crop))
                info=wrapper.get_kp_info(x)
                kp=wrapper.transform_keypoint(info)
                feat=wrapper.extract_feature_3d(x)
                prep[host]=(info,kp,feat)
            previous={};deltas={h:[] for h in faces}
            active="Emma" if cam=="Emma" else "Alex"
            def frames():
                for i in range(n):
                    patches={}
                    for host,(info,kp,feat) in prep.items():
                        phase=0 if host=="Alex" else 0.7
                        t=i/(n-1)
                        pose=dict(info)
                        pose["yaw"]=info["yaw"]+2.0*(math.sin(2*math.pi*t+phase)-math.sin(phase))
                        pose["pitch"]=info["pitch"]+1.2*math.sin(2*math.pi*t)
                        target=wrapper.stitching(kp,wrapper.transform_keypoint(pose))
                        pred=wrapper.warp_decode(feat,kp,target)["out"]
                        assert torch.isfinite(pred).all()
                        arr=wrapper.parse_output(pred)[0]
                        assert arr.shape==(512,512,3)
                        if host in previous:deltas[host].append(float(np.mean(np.abs(arr.astype(np.float32)-previous[host]))))
                        previous[host]=arr.astype(np.float32)
                        patches[host]=dict(role="speaking" if host==active else "listening",image=Image.fromarray(arr),alpha=mask)
                    # Roles are routing labels only; this smoke does not generate speech motion.
                    yield render_frame(scene,faces,patches,active)
            t0=time.monotonic()
            encode(frames(),n,scene.size,out/f"{cam}-motion-smoke.mp4")
            assert all(max(v)>0.1 for v in deltas.values())
            rec=dict(camera=cam,frames=n,faces=list(faces),source_sha256=e["sha256"],
                mean_patch_delta={h:float(np.mean(v)) for h,v in deltas.items()},
                elapsed_s=time.monotonic()-t0)
            reports.append(rec);print("V3_NATIVE_MOTION_CAMERA",json.dumps(rec),flush=True)
    r=dict(cameras=reports,real_liveportrait_cpu_inference=True,elapsed_s=time.monotonic()-start,
           frames=75,face_patch_count=100,scene_pixels_preserved_before_encoding=True,
           blink_verified=False,lipsync_verified=False,identity_review=False,visual_acceptance=False,final_video=False)
    (out/"report.json").write_text(json.dumps(r,indent=2))
    print("V3_NATIVE_MOTION_SMOKE",json.dumps(r),flush=True)
if __name__=="__main__":main()
