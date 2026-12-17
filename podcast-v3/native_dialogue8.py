"""Eight-second native dialogue with fresh motion on all 200 frames."""
import argparse, hashlib, json, math, subprocess, sys, time, wave, gc, os
from pathlib import Path
import cv2
import numpy as np
import torch
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from assemble import encode,mux,probe
from pilot8_plan import SEGMENTS,TOTAL_FRAMES,TURN_FRAMES,fixed_turn
from av_quality import normalize
import shutil

def run(*args):
    subprocess.run([str(a) for a in args],check=True,stdin=subprocess.DEVNULL)
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser()
    for k in ("archive","motion","upstream","detector","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    archive,motion,upstream,detector,out=[getattr(a,k).resolve() for k in ("archive","motion","upstream","detector","out")]
    out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1);torch.manual_seed(42)
    started=time.monotonic()
    manifest=json.loads((archive/"native-manifest.review-required.json").read_text())
    motion_reports={}
    for camera,active,offset,n in SEGMENTS:
        folder=motion/camera
        rec=json.loads((folder/"report.json").read_text())
        assert rec["camera"]==camera and rec["active_speaker"]==active and rec["offset"]==offset and rec["frames"]==n
        assert rec["real_liveportrait_cpu_inference"] and not rec["source_motion_retimed"] and not rec["visual_acceptance"]
        assert rec["unique_native_frames"]==n and rec["clip_sha256"]==sha(folder/"motion.mp4")
        assert rec["source_sha256"]==manifest["cameras"][camera]["sha256"]
        assert all(v==n for v in rec["unique_neural_patches"].values())
        assert len(rec["blink_checks"])==(0 if camera=="wide" else 2)
        assert all(b["passed"] for b in rec["blink_checks"])
        motion_reports[camera]=rec
    assert sum(r["face_patch_count"] for r in motion_reports.values())==225
    assert sha(detector)=="8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"podcast"))
    from prepare import write_ass,write_wav,read_wav
    from kokoro import KPipeline
    voices={"Alex":("am_michael","AI saves time every day.","AI 每天都能节省时间。","AI"),"Emma":("af_heart","We decide how to use it.","如何使用它，由我们决定。","decide")}
    k=KPipeline(lang_code="a",repo_id="hexgrad/Kokoro-82M",device="cpu")
    pcm=[];cues=[];turn_frames={};cursor=0
    for host,(voice,en,zh,key) in voices.items():
        parts=[v.detach().cpu().numpy() if hasattr(v,"detach") else np.asarray(v) for _,_,v in k(en,voice=voice,speed=1.0)]
        x=np.concatenate(parts).reshape(-1)
        assert np.isfinite(x).all() and np.max(np.abs(x))>.01
        raw=out/f"{host}-raw.wav"
        original=(np.clip(x,-1,1)*32767).astype("<i2").tobytes()
        write_wav(raw,original)
        data=fixed_turn(original);count=TURN_FRAMES
        wav=out/f"{host}.wav"
        write_wav(wav,data)
        assert read_wav(wav)==data and data.startswith(original)
        pcm.append(data);turn_frames[host]=count
        run("ffmpeg","-nostdin","-v","error","-i",wav,"-ar","16000","-ac","1","-c:a","pcm_s16le",out/f"{host}-infer.wav")
        # One extra zero sample for the upstream floor-based Whisper frame calculation.
        infer=out/f"{host}-infer.wav"
        with wave.open(str(infer),"rb") as w:
            params=w.getparams();samples=w.readframes(w.getnframes())
        assert params.framerate==16000 and params.nchannels==1 and params.sampwidth==2 and len(samples)==count*640*2
        with wave.open(str(infer),"wb") as w:
            w.setparams(params);w.writeframes(samples+b"\0\0")
        cues.append(dict(en=en,zh=zh,highlight=key,speaker=host,start_frame=cursor,end_frame=cursor+count))
        cursor+=count
        print("V3_TURN_TIMING",json.dumps(dict(host=host,raw_samples=len(original)//2,frames=count,duration_s=count/25,tempo=1.0)),flush=True)
    total_frames=cursor
    assert total_frames==TOTAL_FRAMES
    write_wav(out/"dialogue.wav",b"".join(pcm))
    write_ass(out/"subtitles.ass",cues)
    ass=out/"subtitles.ass"
    ass.write_text(ass.read_text(encoding="utf-8").replace("Style: English,Noto Sans,43,","Style: English,Noto Sans,48,").replace("Style: Chinese,Noto Sans CJK SC,38,","Style: Chinese,Noto Sans CJK SC,46,"),encoding="utf-8")
    loudness=normalize(out/"dialogue.wav",out/"dialogue-normalized.wav")
    del k,parts,x;gc.collect()
    sys.path.insert(0,str(upstream))
    from diffusers import UNet2DConditionModel,AutoencoderKL
    from transformers import WhisperModel
    from musetalk.models.unet import PositionalEncoding
    from musetalk.utils.audio_processor import AudioProcessor
    models=upstream/"models"
    device=torch.device("cpu");dtype=torch.float32
    ap=AudioProcessor(str(models/"whisper"))
    whisper=WhisperModel.from_pretrained(str(models/"whisper"),local_files_only=True).eval()
    chunks={}
    with torch.inference_mode():
        for host in voices:
            feats,n=ap.get_audio_feature(str(out/f"{host}-infer.wav"))
            chunks[host]=ap.get_whisper_chunk(feats,device,dtype,whisper,n,fps=25)
            assert len(chunks[host])==turn_frames[host]
    del whisper,ap,feats;gc.collect()
    unet=UNet2DConditionModel(**json.loads((models/"musetalkV15/musetalk.json").read_text()))
    w=torch.load(models/"musetalkV15/unet.pth",map_location="cpu",weights_only=True)
    unet.load_state_dict(w,strict=True);del w;gc.collect()
    with torch.inference_mode():
        t=time.monotonic();x=torch.ones((1024,1024),dtype=torch.bfloat16)
        for _ in range(3):y=x@x
        assert torch.isfinite(y).all()
        elapsed=time.monotonic()-t
    del x,y
    unet_dtype=torch.bfloat16 if elapsed<=.5 else torch.float32
    print("V3_LIPSYNC_CPU_MODE",json.dumps(dict(bf16_benchmark_s=elapsed,dtype=str(unet_dtype))),flush=True)
    unet=unet.eval().to(unet_dtype)
    vae=AutoencoderKL.from_pretrained(str(models/"sd-vae"),local_files_only=True).eval()
    pe=PositionalEncoding(d_model=384).eval()
    step=torch.tensor([0])
    reports=[]
    def frames():
        with torch.inference_mode():
            seen=set()
            for camera,host,offset,count in SEGMENTS:
                e=manifest["cameras"][camera];roi=e["faces"][host]
                assert sha(archive/e["file"])==e["sha256"]
                clip=motion/camera/"motion.mp4"
                info=probe(clip);v=info["streams"][0]
                assert (v["width"],v["height"],int(v["nb_frames"]))==(1920,1080,count)
                cap=cv2.VideoCapture(str(clip));t=time.monotonic();changed=[];protected=0;listener_protected=0
                try:
                    for i in range(count):
                        ok,bgr=cap.read();assert ok
                        digest=hashlib.sha256(bgr.tobytes()).hexdigest()
                        assert digest not in seen,(camera,i,"duplicate decoded source frame")
                        seen.add(digest)
                        speech_index=offset+i-(0 if host=="Alex" else 100)
                        assert 0<=speech_index<TURN_FRAMES
                        frame=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                        x0,y0,x1,y1=roi
                        local=bgr[y0:y1,x0:x1]
                        fd=cv2.FaceDetectorYN.create(str(detector),"",(local.shape[1],local.shape[0]),score_threshold=.75,nms_threshold=.3,top_k=20)
                        _,faces=fd.detect(local)
                        assert faces is not None and len(faces)==1,(host,i)
                        x,y,bw,bh=faces[0,:4]
                        l=max(x0,int(x0+x-.07*bw));r=min(x1,int(x0+x+bw*1.07))
                        top=max(y0,int(y0+y-.07*bh));bottom=min(y1,int(y0+y+bh*1.10))
                        assert r-l>=96 and bottom-top>=96
                        crop=frame[top:bottom,l:r].copy()
                        rgb=cv2.resize(crop,(256,256),interpolation=cv2.INTER_LANCZOS4)
                        img=torch.from_numpy(rgb.copy()).permute(2,0,1)[None].float()/127.5-1
                        masked=img.clone();masked[:,:,128:,:]=-1
                        latent=torch.cat([vae.encode(masked).latent_dist.sample(),vae.encode(img).latent_dist.sample()],1)*vae.config.scaling_factor
                        cond=pe(chunks[host][speech_index:speech_index+1]).to(unet_dtype)
                        pred=unet(latent.to(unet_dtype),step,encoder_hidden_states=cond).sample.float()
                        result=vae.decode(pred/vae.config.scaling_factor).sample
                        assert torch.isfinite(result).all()
                        arr=((result[0].permute(1,2,0)/2+.5).clamp(0,1).numpy()*255).round().astype(np.uint8)
                        # Lower-face feathered blend only; protect all pixels above the eye floor.
                        patch=cv2.resize(arr,(r-l,bottom-top))
                        mask=Image.new("L",(r-l,bottom-top),0)
                        ImageDraw.Draw(mask).ellipse((4,0,r-l-5,bottom-top-4),fill=255)
                        mask=mask.filter(ImageFilter.GaussianBlur(7))
                        # YuNet eye landmarks are in crop-local coordinates.
                        eye_floor=min(bottom,max(top+int(.50*(bottom-top)),int(y0+max(faces[0,5],faces[0,7])+0.08*bh)))
                        alpha=np.asarray(mask).astype(np.float32)/255
                        alpha[:eye_floor-top,:]=0
                        alpha*=np.clip((np.arange(bottom-top)[:,None]-(eye_floor-top))/10,0,1)
                        alpha[:,-2:]=0;alpha[:,:2]=0;alpha[-2:,:]=0
                        dst=frame.copy()
                        dst[top:bottom,l:r]=np.rint(crop*(1-alpha[:,:,None])+patch*alpha[:,:,None]).astype(np.uint8)
                        assert np.array_equal(dst[:eye_floor],frame[:eye_floor]);protected+=1
                        diff=dst.astype(np.int16)-frame.astype(np.int16)
                        diff[top:bottom,l:r]=0
                        assert not np.any(diff)
                        if camera=="wide":
                            lx,ly,rx,ry=e["faces"]["Emma"]
                            assert np.array_equal(dst[ly:ry,lx:rx],frame[ly:ry,lx:rx]);listener_protected+=1
                        changed.append(float(np.mean(np.abs(dst[top:bottom,l:r].astype(np.float32)-crop.astype(np.float32)))))
                        if i in (0,count//2,count-1):Image.fromarray(dst).save(out/f"{camera}-{i:03d}.png")
                        print("V3_PILOT8_MUSETALK_FRAME",camera,host,i+1,count,flush=True)
                        yield Image.fromarray(dst)
                    assert max(changed)>.1
                    reports.append(dict(camera=camera,host=host,frames=count,source_motion_frames=count,retimed_motion=False,elapsed_s=time.monotonic()-t,eye_region_preserved=protected,listener_region_preserved=listener_protected,mean_local_delta=float(np.mean(changed))))
                finally:cap.release()
    picture=out/"picture.mp4"
    encode(frames(),total_frames,(1920,1080),picture)
    preview=out/"preview";preview.mkdir()
    final=preview/"podcast-v3-8s.mp4"
    mux(picture,out/"dialogue-normalized.wav",out/"subtitles.ass",final,total_frames)
    shutil.copyfile(Path(__file__).with_name("pilot8_preview.html"),preview/"index.html")
    report=dict(real_musetalk_v15_cpu_inference=True,real_liveportrait_input=True,frames=total_frames,duration_s=total_frames/25,hosts=reports,unet_dtype=str(unet_dtype),source_motion_retimed=False,unique_decoded_source_frames=200,neural_motion_patches=225,tts_tempo=1.0,loudness=loudness,
        elapsed_s=time.monotonic()-started,upper_eye_frames_preserved=sum(r["eye_region_preserved"] for r in reports),
        lip_sync_visual_review=False,blink_geometry_verified=True,blink_events=sum(len(r["blink_checks"]) for r in motion_reports.values()),natural_blink_review=False,identity_review=False,final_video=False,lan_deployed=False,sha256=sha(final))
    assert report["upper_eye_frames_preserved"]==200 and report["blink_events"]==4
    assert sum(r["listener_region_preserved"] for r in reports)==25
    (out/"report.json").write_text(json.dumps(report,indent=2));print("V3_PILOT8_LIPSYNC_REPORT",json.dumps(report),flush=True)
if __name__=="__main__":main()
