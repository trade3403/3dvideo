"""Internal 2-host, static synthetic portrait pilot; no claim of natural motion or final acceptance."""
import argparse, gc, json, os, subprocess, sys, time, hashlib
from pathlib import Path

def run(*args):
    subprocess.run([str(x) for x in args], check=True, stdin=subprocess.DEVNULL)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--assets",type=Path,required=True)
    p.add_argument("--audio",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    source,assets,audio,out=[x.resolve() for x in (a.source,a.assets,a.audio,a.out)]
    out.mkdir(parents=True,exist_ok=False)
    os.chdir(source)
    sys.path.insert(0,str(source))
    sys.path.insert(0,str(source/"musetalk/utils"))
    import cv2, numpy as np, torch
    from diffusers import UNet2DConditionModel, AutoencoderKL
    from transformers import WhisperModel
    from musetalk.models.unet import PositionalEncoding
    from musetalk.utils.audio_processor import AudioProcessor
    assert torch.cuda.is_available()
    device=torch.device("cuda:0"); dtype=torch.float16
    torch.manual_seed(42)
    torch.cuda.reset_peak_memory_stats()
    start=time.monotonic()
    manifest=json.loads((assets/"sources.json").read_text())
    from musetalk.utils import preprocessing as pre
    prepared={}
    for i,name in enumerate(("Alex","Emma")):
        entry=manifest[name]
        image=assets/entry["file"]
        assert hashlib.sha256(image.read_bytes()).hexdigest()==entry["sha256"]
        assert entry["synthetic"] and entry["internal_test_only"]
        coords,frames=pre.get_landmark_and_bbox([str(image)],0)
        assert len(frames)==len(coords)==1 and coords[0]!=pre.coord_placeholder
        frame=frames[0]
        x1,y1,x2,y2=map(int,coords[0]); y2=min(y2+10,frame.shape[0])
        assert 0<=x1<x2<=frame.shape[1] and 0<=y1<y2<=frame.shape[0]
        crop=cv2.resize(frame[y1:y2,x1:x2],(256,256),interpolation=cv2.INTER_LANCZOS4)
        prepared[name]=(frame,crop,[x1,y1,x2,y2])
        run("ffmpeg","-nostdin","-v","error","-y","-i",audio/f"infer_{i:02}.wav","-t","2","-ar","16000","-ac","1",out/f"{name}.wav")
    del pre.model,pre.fa
    gc.collect();torch.cuda.empty_cache()
    with torch.inference_mode():
        ap=AudioProcessor("models/whisper")
        whisper=WhisperModel.from_pretrained("models/whisper",local_files_only=True).eval().to(device,dtype)
        chunks={}
        for name in prepared:
            feats,n=ap.get_audio_feature(str(out/f"{name}.wav"))
            chunks[name]=ap.get_whisper_chunk(feats,device,dtype,whisper,n,fps=25).cpu()
            assert len(chunks[name])==50
        del whisper,feats,ap
        gc.collect();torch.cuda.empty_cache()
        cfg=json.loads(Path("models/musetalkV15/musetalk.json").read_text())
        unet=UNet2DConditionModel(**cfg)
        w=torch.load("models/musetalkV15/unet.pth",map_location="cpu")
        unet.load_state_dict(w,strict=True);del w
        unet=unet.eval().half().to(device)
        pe=PositionalEncoding(d_model=384).eval().half().to(device)
        vae=AutoencoderKL.from_pretrained("models/sd-vae",local_files_only=True,torch_dtype=dtype).eval().to(device)
        # Official face parser and blending, with the same verified local checkpoints.
        from musetalk.utils.face_parsing import FaceParsing
        from musetalk.utils.blending import get_image
        fp=FaceParsing(left_cheek_width=90,right_cheek_width=90)
        step=torch.tensor([0],device=device)
        clips=[]
        for name,(frame,crop,bbox) in prepared.items():
            t=time.monotonic()
            rgb=cv2.cvtColor(crop,cv2.COLOR_BGR2RGB)
            img=torch.from_numpy(rgb.copy()).permute(2,0,1)[None].to(device,dtype)/127.5-1
            masked=img.clone();masked[:,:,128:,:]=-1
            latent=torch.cat([vae.encode(masked).latent_dist.sample(),vae.encode(img).latent_dist.sample()],1)*vae.config.scaling_factor
            d=out/name;d.mkdir()
            last=None;delta=[]
            for i in range(50):
                pred=unet(latent,step,encoder_hidden_states=pe(chunks[name][i:i+1].to(device,dtype))).sample
                rec=vae.decode(pred/vae.config.scaling_factor).sample
                assert torch.isfinite(rec).all()
                arr=((rec[0].float().cpu().permute(1,2,0)/2+0.5).clamp(0,1).numpy()*255).round().astype(np.uint8)[:,:,::-1].copy()
                x1,y1,x2,y2=bbox
                arr=cv2.resize(arr,(x2-x1,y2-y1))
                combined=get_image(frame.copy(),arr,bbox,mode="jaw",fp=fp)
                assert combined.shape==frame.shape
                if last is not None:delta.append(float(np.mean(np.abs(combined.astype(np.float32)-last))))
                last=combined.astype(np.float32)
                assert cv2.imwrite(str(d/f"{i:05}.png"),combined)
            assert max(delta)>0.01
            clip=out/f"{name}.mp4"
            run("ffmpeg","-nostdin","-v","error","-y","-framerate","25","-i",d/"%05d.png","-i",out/f"{name}.wav","-vf","scale=1080:1080,pad=1920:1080:420:0:color=0x161c26","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-ac","2","-t","2",clip)
            run("ffmpeg","-nostdin","-v","error","-xerror","-i",clip,"-f","null","-")
            clips.append(dict(host=name,bbox=bbox,frames=50,elapsed_s=time.monotonic()-t,mean_frame_delta=float(np.mean(delta))))
    (out/"concat.txt").write_text("file Alex.mp4\nfile Emma.mp4\n")
    run("ffmpeg","-nostdin","-v","error","-y","-f","concat","-safe","1","-i",out/"concat.txt","-c","copy",out/"portrait-pilot.mp4")
    run("ffmpeg","-nostdin","-v","error","-xerror","-i",out/"portrait-pilot.mp4","-f","null","-")
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"portrait-pilot.mp4")]))
    v=next(s for s in info["streams"] if s["codec_type"]=="video")
    assert (v["width"],v["height"],v["codec_name"],v["avg_frame_rate"])==(1920,1080,"h264","25/1")
    assert int(v["nb_frames"])==100
    assert 3.9<=float(info["format"]["duration"])<=4.2
    report=dict(clips=clips,gpu=torch.cuda.get_device_name(),elapsed_s=time.monotonic()-start,peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),real_gpu_inference=True,static_synthetic_portraits=True,natural_motion=False,visual_acceptance=False,final_video=False)
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print("PODCAST_PORTRAIT_PILOT_VERIFIED",json.dumps(report),flush=True)
if __name__=="__main__":
    main()
