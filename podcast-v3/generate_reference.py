"""Isolated SDXL reference generation experiment, not an approved V3 asset.
Use the existing synthetic face references; no InsightFace/FaceID model.
"""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--refs",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--camera",choices=["Alex","Emma","wide"],required=True)
    p.add_argument("--seed",type=int,default=None)
    p.add_argument("--single-face",action="store_true")
    a=p.parse_args()
    import torch
    from PIL import Image,ImageDraw
    from diffusers import StableDiffusionXLPipeline,DPMSolverMultistepScheduler
    from diffusers.image_processor import IPAdapterMaskProcessor
    from transformers import CLIPVisionModelWithProjection
    from huggingface_hub import HfApi,hf_hub_download
    a.out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    base="stabilityai/stable-diffusion-xl-base-1.0"
    adapter="h94/IP-Adapter"
    api=HfApi()
    base_rev="462165984030d82259a11f4367a4eed129e94a7b"
    adapter_rev="018e402774aeeddd60609b4ecdb7e298259dc729"
    weight="ip-adapter-plus-face_sdxl_vit-h.safetensors"
    path="sdxl_models/"+weight
    file=Path(hf_hub_download(adapter,path,revision=adapter_rev))
    meta=api.get_paths_info(adapter,paths=[path],revision=adapter_rev)[0]
    assert meta.lfs and digest(file)==meta.lfs.sha256=="677ad8860204f7d0bfba12d29e6c31ded9beefdf3e4bbd102518357d31a292c1"
    refs={}
    crops={"Alex":(130,130,970,970),"Emma":(175,175,975,975)}
    for host,box in crops.items():
        f=a.refs/(host+".jpg")
        with Image.open(f) as im:
            assert im.size==(1024,1024) and im.format=="JPEG"
            refs[host]=im.convert("RGB").crop(box)
    source_records={host:dict(sha256=digest(a.refs/(host+".jpg")),source=page) for host,page in [
        ("Alex","https://commons.wikimedia.org/wiki/File:Man_2.jpg"),
        ("Emma","https://commons.wikimedia.org/wiki/File:Woman_1.jpg")]}
    assert source_records["Alex"]["sha256"]=="b5903dc2cac8fc75b03894f3f4ace66037b2d146eaa7e6b3ea0b263aef153301"
    assert source_records["Emma"]["sha256"]=="5da95df121c02cddb92bbe4b34bd7a0328915e83596f56e49bd8a7e759e21647"
    dtype=torch.float16 if torch.cuda.is_available() else torch.bfloat16
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    torch.set_num_interop_threads(1)
    if not torch.cuda.is_available():
        # Diagnostic only: do not infer hardware support from model loading.
        t=time.monotonic()
        with torch.inference_mode():
            x=torch.ones((1024,1024),dtype=dtype)
            for _ in range(3):
                y=x@x
            assert torch.isfinite(y).all()
        print("V3_CPU_BF16_DIAGNOSTIC",json.dumps(dict(
            capability=torch.backends.cpu.get_cpu_capability(),
            threads=torch.get_num_threads(),matmul3_elapsed_s=time.monotonic()-t)),flush=True)
        del x,y
    print("V3_CANDIDATE_START",json.dumps(dict(camera=a.camera,base_revision=base_rev,
        adapter_revision=adapter_rev,device="cuda" if torch.cuda.is_available() else "cpu",dtype=str(dtype))),flush=True)
    enc=CLIPVisionModelWithProjection.from_pretrained(adapter,subfolder="models/image_encoder",
        revision=adapter_rev,torch_dtype=dtype,use_safetensors=True,low_cpu_mem_usage=True)
    pipe=StableDiffusionXLPipeline.from_pretrained(base,revision=base_rev,variant="fp16",
        torch_dtype=dtype,image_encoder=enc,use_safetensors=True,low_cpu_mem_usage=True)
    pipe.scheduler=DPMSolverMultistepScheduler.from_config(pipe.scheduler.config)
    pipe.load_ip_adapter(adapter,subfolder="sdxl_models",weight_name=weight,revision=adapter_rev)
    pipe.enable_vae_tiling()
    if torch.cuda.is_available():
        pipe.enable_sequential_cpu_offload()
    else:
        pipe.to("cpu")
    studio="Photorealistic podcast studio, eye-level, navy acoustic panels, amber lamps, walnut desk, black boom microphones, headroom, natural skin."
    prompts={
        "Alex":"Single male host, waist-up, charcoal sweater, looking right, hands visible, closed mouth. "+studio,
        "Emma":"Single female host, waist-up, cream sweater, looking left, hands visible, closed mouth. "+studio,
        "wide":"Two hosts waist-up, man left charcoal sweater, woman right cream sweater, facing each other, two microphones. "+studio}
    negative="cartoon, waxy skin, duplicated faces, malformed hands, cropped head, watermark, text, blur"
    if a.single_face:
        if a.camera=="wide":raise ValueError("Single-face mode requires a single camera")
        subject="woman in cream sweater" if a.camera=="Emma" else "man in charcoal sweater"
        direction="left" if a.camera=="Emma" else "right"
        prompts[a.camera]=f"Solo portrait, exactly one adult {subject}, seated waist-up, centered, looking {direction}, closed mouth. "+studio
        negative+=", second person, crowd, extra head, twin, mirror, reflection, portrait on wall"
    token_counts={}
    for name,tok in (("clip",pipe.tokenizer),("clip2",pipe.tokenizer_2)):
        counts={k:len(tok(v,truncation=False,verbose=False).input_ids) for k,v in {"positive":prompts[a.camera],"negative":negative}.items()}
        assert max(counts.values())<=tok.model_max_length,(name,counts,tok.model_max_length)
        token_counts[name]=counts
    print("V3_PROMPT_TOKEN_COUNTS",json.dumps(token_counts),flush=True)
    width,height=1920,1088
    options={}
    if a.camera=="wide":
        masks=[]
        for x0,x1 in [(0,width//2),(width//2,width)]:
            mask=Image.new("L",(width,height),0)
            ImageDraw.Draw(mask).rectangle((x0,0,x1-1,height-1),fill=255)
            masks.append(mask)
        m=IPAdapterMaskProcessor().preprocess(masks,height=height,width=width)
        options["cross_attention_kwargs"]={"ip_adapter_masks":[m.reshape(1,m.shape[0],m.shape[2],m.shape[3])]}
        pipe.set_ip_adapter_scale([[0.65,0.65]])
        images=[[refs["Alex"],refs["Emma"]]]
    else:
        pipe.set_ip_adapter_scale(0.7)
        images=[refs[a.camera]]
    seed=a.seed if a.seed is not None else {"Alex":340301,"Emma":340302,"wide":340303}[a.camera]
    import resource
    step_clock=time.monotonic()
    step_times=[]
    def log_step(pipeline,index,timestep,callback_kwargs):
        nonlocal step_clock
        now=time.monotonic()
        step_times.append(round(now-step_clock,3))
        step_clock=now
        print("V3_DENOISE_STEP",json.dumps(dict(camera=a.camera,step=index+1,
            elapsed_s=step_times[-1],peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),flush=True)
        return callback_kwargs
    print("V3_INFERENCE_ENTER",a.camera,flush=True)
    with torch.inference_mode():
        result=pipe(prompt=prompts[a.camera],negative_prompt=negative,
            width=width,height=height,num_inference_steps=16,guidance_scale=5.5,
            ip_adapter_image=images,generator=torch.Generator(device="cpu").manual_seed(seed),callback_on_step_end=log_step,**options).images[0]
    assert result.size==(width,height)
    raw=a.out/(a.camera+"-raw.png")
    result.save(raw)
    candidate=a.out/(a.camera+".png")
    result.crop((0,4,1920,1084)).save(candidate)
    report=dict(camera=a.camera,source_records=source_records,base=base,base_revision=base_rev,
        adapter=adapter,adapter_revision=adapter_rev,adapter_sha256=meta.lfs.sha256,
        model_license_notice="SDXL Open RAIL++-M; IP-Adapter Apache-2.0; review source and output rights before use",
        seed=seed,prompt=prompts[a.camera],prompt_token_counts=token_counts,steps=16,step_elapsed_s=step_times,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,generated_size=[width,height],
        candidate_size=[1920,1080],cropped_only=True,upscaled_v2=False,
        candidate_sha256=digest(candidate),raw_sha256=digest(raw),elapsed_s=time.monotonic()-started,
        identity_review=False,studio_continuity_review=False,rights_review=False,
        neural_motion_verified=False,visual_acceptance=False,final_video=False)
    (a.out/"report.json").write_text(json.dumps(report,indent=2))
    print("V3_NATIVE_REFERENCE_CANDIDATE",json.dumps(report),flush=True)
if __name__=="__main__":main()
