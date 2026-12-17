"""Whole-frame neural body motion feasibility only; never auto-approve human realism."""
import argparse,hashlib,json,math,os,resource,shutil,subprocess,time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
MODEL="stabilityai/stable-video-diffusion-img2vid"
REV="9cf024d5bfa8f56622af86c884f26a52f6676f2e"
SIZE=(576,320)
FRAMES=14
FPS=7
EXPECTED={"Alex":"d4c4845aded6cea53e927fbc16d28ebbe0e35564113899da9233517ac34a9ba4","Emma":"9d13765cd5cd3f3d7aabb89f68b5aff5bc096107b6004531f8ff67ca45d7ca7f"}
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()
def metrics(frames):
    import mediapipe as mp
    # Background corners estimate camera drift; do not confuse global motion with limbs.
    gray=[cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2GRAY) for im in frames]
    h,w=gray[0].shape
    bg=np.zeros((h,w),np.uint8);bg[:int(h*.32),:int(w*.18)]=255;bg[:int(h*.32),int(w*.82):]=255
    ref=cv2.goodFeaturesToTrack(gray[0],maxCorners=120,qualityLevel=.01,minDistance=5,mask=bg)
    pose=mp.solutions.pose.Pose(static_image_mode=True,model_complexity=1,min_detection_confidence=.5)
    hands=mp.solutions.hands.Hands(static_image_mode=True,max_num_hands=2,min_detection_confidence=.5)
    rows=[];rel=[];arm=[];valid=0;hand_frames=0;drifts=[]
    try:
        for i,im in enumerate(frames):
            arr=np.asarray(im).copy()
            result=pose.process(arr);hand=hands.process(arr)
            n=len(hand.multi_hand_landmarks or []);hand_frames+=int(n>0)
            rec=dict(frame=i,detected_hands=n,pose_visible=False,camera_drift_px=None)
            if ref is not None and len(ref)>=5:
                moved,st,_=cv2.calcOpticalFlowPyrLK(gray[0],gray[i],ref,None)
                if moved is not None and st is not None and np.sum(st)>=5:
                    pts0=ref[st.ravel()==1].reshape(-1,2);pts1=moved[st.ravel()==1].reshape(-1,2)
                    mat,inliers=cv2.estimateAffinePartial2D(pts1,pts0,method=cv2.RANSAC,ransacReprojThreshold=2)
                    if mat is not None and int(inliers.sum())>=5:
                        rec["camera_drift_px"]=float(np.median(np.linalg.norm(pts1-pts0,axis=1)));drifts.append(rec["camera_drift_px"])
            if result.pose_landmarks:
                lm=result.pose_landmarks.landmark
                ids=(11,12,13,14,15,16)
                p=np.array([(lm[j].x*w,lm[j].y*h) for j in ids])
                vis=[float(lm[j].visibility) for j in ids]
                if min(vis[:2])>.5 and np.isfinite(p).all():
                    shoulder=np.linalg.norm(p[0]-p[1])
                    if shoulder>12:
                        valid+=1;rec["pose_visible"]=True
                        for side,sh,el,wr in ((0,0,2,4),(1,1,3,5)):
                            if min(vis[sh],vis[el],vis[wr])>.5:
                                q=(p[wr]-p[sh])/shoulder
                                rel.append((side,i,q))
                                arm.append((side,i,float(np.linalg.norm(p[wr]-p[el])/shoulder)))
                        rec["landmarks_px"]=p.round(2).tolist();rec["visibility"]=vis
            rows.append(rec)
    finally:pose.close();hands.close()
    excursions=[]
    for side in (0,1):
        a=[p for s,i,p in rel if s==side]
        if len(a)>=4:
            a=np.asarray(a);excursions.append(float(np.max(np.linalg.norm(a-a[0],axis=1))))
    foreground_deltas=[float(np.mean(np.abs(gray[i].astype(np.float32)-gray[i-1].astype(np.float32)))) for i in range(1,len(gray))]
    return dict(pose_visible_frames=valid,hand_detected_frames=hand_frames,relative_wrist_excursion_shoulder_units=max(excursions,default=0.),
        background_drift_observed_frames=len(drifts),median_background_drift_px=float(np.median(drifts)) if drifts else None,
        mean_frame_delta=float(np.mean(foreground_deltas)),observations=rows,
        # Diagnostic threshold only: this does not verify finger anatomy, sleeve deformation, or identity.
        arm_motion_candidate=bool(valid>=10 and max(excursions,default=0.)>=.035 and hand_frames>=7 and len(drifts)>=10 and np.median(drifts)<4))
def main():
    import torch
    from diffusers import StableVideoDiffusionPipeline
    from huggingface_hub import HfApi,hf_hub_download
    p=argparse.ArgumentParser()
    for k in ("archive","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--host",choices=["Alex","Emma"],required=True)
    a=p.parse_args();root=a.archive.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((root/"native-manifest.review-required.json").read_text())
    e=manifest["cameras"][a.host];source=root/e["file"]
    assert sha(source)==e["sha256"]==EXPECTED[a.host]
    assert not e["review"]["identity"] and not e["review"]["rights"]
    with Image.open(source) as im:
        assert im.size==(1920,1080)
        image=im.convert("RGB").resize(SIZE,Image.Resampling.LANCZOS)
    image.save(out/"conditioning.png")
    torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
    t=time.monotonic();x=torch.ones((1024,1024),dtype=torch.bfloat16)
    for _ in range(3):y=x@x
    bf16_s=time.monotonic()-t;del x,y
    # BF16 only on fast native CPU; FP32 is a bounded fallback. VAE kept float32.
    dtype=torch.bfloat16 if bf16_s<=.5 else torch.float32
    print("V4_BODY_CPU",json.dumps(dict(capability=torch.backends.cpu.get_cpu_capability(),bf16_s=bf16_s,dtype=str(dtype))),flush=True)
    api=HfApi();info=api.model_info(MODEL,revision=REV,files_metadata=True)
    assert info.sha==REV
    files={s.rfilename:s for s in info.siblings}
    provenance=[]
    for name in ("LICENSE.md","model_index.json","unet/config.json","unet/diffusion_pytorch_model.fp16.safetensors",
                 "vae/config.json","vae/diffusion_pytorch_model.fp16.safetensors","image_encoder/config.json","image_encoder/model.fp16.safetensors"):
        f=Path(hf_hub_download(MODEL,name,revision=REV));digest=sha(f)
        meta=files[name]
        assert f.stat().st_size==meta.size
        if meta.lfs:assert meta.lfs.sha256==digest
        provenance.append(dict(path=name,sha256=digest,bytes=meta.size,publisher_lfs_verified=bool(meta.lfs)))
        if name=="LICENSE.md":shutil.copyfile(f,out/"MODEL-LICENSE.md")
    (out/"model-provenance.json").write_text(json.dumps(dict(model=MODEL,revision=REV,files=provenance),indent=2))
    started=time.monotonic()
    pipe=StableVideoDiffusionPipeline.from_pretrained(MODEL,revision=REV,variant="fp16",torch_dtype=dtype,use_safetensors=True,low_cpu_mem_usage=True)
    pipe.vae.to(dtype=torch.float32)
    pipe.unet.enable_forward_chunking(chunk_size=1,dim=0)
    pipe.set_progress_bar_config(disable=True)
    from safetensors.torch import save_file
    with torch.inference_mode():
        tiny=torch.zeros((1,2,4,8,8),dtype=torch.float32)
        decoded=pipe.decode_latents(tiny,2,2)
        assert decoded.shape==(1,3,2,64,64) and torch.isfinite(decoded).all()
    del tiny,decoded
    print("V4_FP32_DECODE_PREFLIGHT_OK",flush=True)
    steps=12;step_times=[];t0=time.monotonic()
    def callback(p,i,t,kw):
        elapsed=time.monotonic()-t0
        step_times.append(elapsed)
        print("V4_BODY_DENOISE",json.dumps(dict(host=a.host,step=i+1,steps=steps,elapsed_s=elapsed,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),flush=True)
        return kw
    with torch.inference_mode():
        latent=pipe(image,height=SIZE[1],width=SIZE[0],num_frames=FRAMES,num_inference_steps=steps,
            decode_chunk_size=2,fps=FPS,motion_bucket_id=100,noise_aug_strength=.025,
            min_guidance_scale=1.,max_guidance_scale=2.5,
            generator=torch.Generator(device="cpu").manual_seed(340401 if a.host=="Alex" else 340402),
            callback_on_step_end=callback,output_type="latent").frames
        assert latent.ndim==5 and latent.shape[:3]==(1,FRAMES,4) and torch.isfinite(latent).all()
        latent=latent.detach().cpu().contiguous()
        save_file({"latents":latent},str(out/"denoised-latents.safetensors"))
        print("V4_DENOISED_LATENTS_SAVED",sha(out/"denoised-latents.safetensors"),flush=True)
        pipe.vae.to(dtype=torch.float32)
        video=pipe.decode_latents(latent.float(),FRAMES,2)
        assert torch.isfinite(video).all()
        result=pipe.video_processor.postprocess_video(video=video,output_type="pil")[0]
        del video,latent
    assert len(result)==FRAMES and all(im.size==SIZE for im in result)
    del pipe
    frames=out/"frames";frames.mkdir()
    digests=[]
    for i,im in enumerate(result):
        f=frames/f"{i:03d}.png";im.convert("RGB").save(f);digests.append(sha(f))
    assert len(set(digests))==FRAMES
    clip=out/f"{a.host}-body-motion-candidate.mp4"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-framerate",str(FPS),"-i",str(frames/"%03d.png"),"-an","-c:v","libx264","-crf","18","-pix_fmt","yuv420p","-movflags","+faststart",str(clip)],check=True)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(clip),"-f","null","-"],check=True)
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(clip)]))["streams"][0]
    assert (info["width"],info["height"],int(info["nb_frames"]),info["avg_frame_rate"])==(*SIZE,FRAMES,f"{FPS}/1")
    qa=metrics(result)
    report=dict(host=a.host,source_sha256=e["sha256"],model=MODEL,revision=REV,real_whole_frame_neural_inference=True,
        generated_frames=FRAMES,generated_size=list(SIZE),fps=FPS,duration_s=FRAMES/FPS,steps=steps,step_times_s=step_times,
        dtype=str(dtype),elapsed_s=time.monotonic()-started,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        clip_sha256=sha(clip),frame_sha256=digests,diagnostics=qa,source_native_hd=True,output_native_hd=False,
        finger_anatomy_review=False,sleeve_motion_review=False,identity_review=False,studio_continuity_review=False,
        rights_review=False,asset_approved=False,visual_acceptance=False,final_video=False,lan_deployed=False)
    (out/"report.json").write_text(json.dumps(report,indent=2));print("V4_BODY_MOTION_REPORT",json.dumps(report),flush=True)
    # Store valid/rejected candidates separately in the report. No automated approval.
if __name__=="__main__":main()
