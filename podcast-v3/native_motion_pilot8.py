"""V3 8-second candidate: freshly infer every native-scene face patch.
Eye motion is commanded and independently measured, not human-verified naturalness.
"""
import argparse,hashlib,json,math,os,sys,time
from pathlib import Path
import cv2
import mediapipe as mp
import numpy as np
import torch
from PIL import Image,ImageDraw,ImageFilter
from compose import extract,restore
from render import render_frame
from assemble import encode,probe
from pilot8_plan import SEGMENTS,blink_envelope

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def eye_ratios(mesh,im):
    result=mesh.process(np.asarray(im.convert("RGB")).copy())
    if not result.multi_face_landmarks or len(result.multi_face_landmarks)!=1:
        raise ValueError("Independent FaceMesh could not locate one face")
    pts=np.array([(p.x*im.width,p.y*im.height) for p in result.multi_face_landmarks[0].landmark])
    out=[]
    for indices in ((33,160,158,133,153,144),(362,385,387,263,373,380)):
        q=pts[list(indices)]
        out.append(float((np.linalg.norm(q[1]-q[5])+np.linalg.norm(q[2]-q[4]))/(2*max(np.linalg.norm(q[0]-q[3]),1e-6))))
    if not all(math.isfinite(r) and 0<=r<.8 for r in out):raise ValueError("Invalid eye landmarks")
    return out
def main():
    p=argparse.ArgumentParser()
    for k in ("archive","upstream","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--camera",choices=["wide","Alex","Emma"],required=True)
    a=p.parse_args();root=a.archive.resolve();upstream=a.upstream.resolve();out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    cam,active,offset,n=next(s for s in SEGMENTS if s[0]==a.camera)
    archive_report=json.loads((root/"archive-report.json").read_text())
    assert archive_report["all_geometry_ready"] and not archive_report["visual_acceptance"]
    e=json.loads((root/"native-manifest.review-required.json").read_text())["cameras"][cam]
    assert sha(root/e["file"])==e["sha256"]
    with Image.open(root/e["file"]) as im:scene=im.convert("RGB")
    faces={h:tuple(b) for h,b in e["faces"].items()}
    assert set(faces)==({"Alex","Emma"} if cam=="wide" else {cam})
    torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1);torch.manual_seed(42)
    sys.path.insert(0,str(upstream))
    from src.config.inference_config import InferenceConfig
    from src.live_portrait_wrapper import LivePortraitWrapper
    wrapper=LivePortraitWrapper(InferenceConfig(flag_force_cpu=True,flag_use_half_precision=False,flag_do_torch_compile=False))
    mask=Image.new("L",(512,512),0)
    ImageDraw.Draw(mask).ellipse((44,38,468,474),fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(10))
    d=ImageDraw.Draw(mask)
    for b in ((0,0,511,3),(0,508,511,511),(0,0,3,511),(508,0,511,511)):d.rectangle(b,fill=0)
    mask.save(out/"research-mask.png")
    peaks={"wide":(),"Alex":(24,58),"Emma":(28,73)}[cam]
    mesh=mp.solutions.face_mesh.FaceMesh(static_image_mode=True,max_num_faces=1,refine_landmarks=True,min_detection_confidence=.5)
    prepared={};calibrated={};observations={};frame_hashes=set();patch_hashes={h:set() for h in faces};started=time.monotonic()
    with torch.inference_mode():
        for host,box in faces.items():
            crop=extract(scene,box)
            crop.save(out/f"{host}-source.png")
            ratios=eye_ratios(mesh,crop) if peaks else None
            if ratios is not None:assert all(.05<r<.65 for r in ratios),(host,ratios)
            x=wrapper.prepare_source(np.array(crop))
            info=wrapper.get_kp_info(x);kp=wrapper.transform_keypoint(info);feat=wrapper.extract_feature_3d(x)
            prepared[host]=(info,kp,feat,ratios)
        def patch(host,i,blink=0.,gain=1.):
            info,kp,feat,ratios=prepared[host]
            phase=0. if host=="Alex" else .8
            t=(offset+i)/25
            p=dict(info)
            p["yaw"]=info["yaw"]+2.0*math.sin(2*math.pi*t/3.6+phase)+.35*math.sin(2*math.pi*t/1.7)
            p["pitch"]=info["pitch"]+1.25*math.sin(2*math.pi*t/2.9+phase)
            p["roll"]=info["roll"]+.45*math.sin(2*math.pi*t/4.7)
            target=wrapper.transform_keypoint(p)
            if blink:
                eye=torch.tensor([[ratios[0],ratios[1],sum(ratios)/2*(1-.95*blink)]],dtype=torch.float32)
                target=target+gain*wrapper.retarget_eye(kp,eye)
            target=wrapper.stitching(kp,target)
            pred=wrapper.warp_decode(feat,kp,target)["out"]
            assert torch.isfinite(pred).all()
            arr=wrapper.parse_output(pred)[0];assert arr.shape==(512,512,3)
            return Image.fromarray(arr)
        def measured(host,img):
            return float(np.mean(eye_ratios(mesh,extract(restore(scene,faces[host],img,mask),faces[host]))))
        for peak in peaks:
            before=measured(active,patch(active,peak))
            trials=[];selected=None
            for gain in (1.,1.35,1.7,2.0):
                try:
                    ratio=measured(active,patch(active,peak,1.,gain))
                    trials.append(dict(gain=gain,ratio=ratio))
                    if ratio<.75*before:selected=gain;break
                except ValueError as err:trials.append(dict(gain=gain,error=str(err)))
            rec=dict(frame=peak,neutral_ratio=before,trials=trials,selected_gain=selected)
            print("V3_BLINK_CALIBRATION",cam,json.dumps(rec),flush=True)
            if selected is None:
                (out/"blink-calibration-failed.json").write_text(json.dumps(rec,indent=2))
                raise ValueError("No measured blink closure in bounded calibration")
            calibrated[peak]=selected
        def frames():
            for i in range(n):
                patches={}
                for host in faces:
                    amp=0.;gain=1.
                    for peak in peaks:
                        v=blink_envelope(i,peak)
                        if v>amp:amp=v;gain=calibrated[peak]
                    img=patch(host,i,amp,gain)
                    digest=hashlib.sha256(img.tobytes()).hexdigest()
                    assert digest not in patch_hashes[host],(cam,host,i,"duplicate neural patch")
                    patch_hashes[host].add(digest)
                    patches[host]=dict(role="speaking" if host==active else "listening",image=img,alpha=mask)
                frame=render_frame(scene,faces,patches,active)
                digest=hashlib.sha256(frame.tobytes()).hexdigest()
                assert digest not in frame_hashes,(cam,i,"duplicate native frame")
                frame_hashes.add(digest)
                if any(i in (peak-6,peak,peak+6) for peak in peaks):
                    roi=extract(frame,faces[active])
                    observations[i]=float(np.mean(eye_ratios(mesh,roi)))
                    roi.save(out/f"eye-{i:03d}.png")
                if i in (0,n//2,n-1):frame.save(out/f"frame-{i:03d}.png")
                print("V3_PILOT8_MOTION_FRAME",cam,i+1,n,flush=True)
                yield frame
        clip=out/"motion.mp4"
        encode(frames(),n,scene.size,clip)
    mesh.close()
    checks=[]
    for peak in peaks:
        pre,closed,post=(observations[i] for i in (peak-6,peak,peak+6))
        checks.append(dict(frame=peak,global_frame=offset+peak,open_before=pre,closed=closed,open_after=post,
            gain=calibrated[peak],passed=closed<.8*min(pre,post)))
    report=dict(camera=cam,active_speaker=active,offset=offset,frames=n,face_patch_count=n*len(faces),
        source_sha256=e["sha256"],clip_sha256=sha(clip),real_liveportrait_cpu_inference=True,
        unique_neural_patches={h:len(v) for h,v in patch_hashes.items()},unique_native_frames=len(frame_hashes),
        source_motion_retimed=False,scene_pixels_preserved_before_encoding=True,blink_checks=checks,
        visual_acceptance=False,identity_review=False,natural_motion_review=False,final_video=False,elapsed_s=time.monotonic()-started)
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print("V3_PILOT8_MOTION_REPORT",json.dumps(report),flush=True)
    assert all(x["passed"] for x in checks)
if __name__=="__main__":main()
