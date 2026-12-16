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
    base_rev=api.model_info(base).sha
    adapter_rev=api.model_info(adapter).sha
    weight="ip-adapter-plus-face_sdxl_vit-h.safetensors"
    path="sdxl_models/"+weight
    file=Path(hf_hub_download(adapter,path,revision=adapter_rev))
    meta=api.get_paths_info(adapter,paths=[path],revision=adapter_rev)[0]
    assert meta.lfs and digest(file)==meta.lfs.sha256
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
    dtype=torch.float16 if torch.cuda.is_available() else torch.bfloat16
    torch.set_num_threads(min(4,os.cpu_count() or 1))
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
    studio=("photorealistic professional podcast recording studio, dark blue gray vertical acoustic panels, "
        "warm amber practical lights at the sides, subtle cool fill light, realistic walnut desk, "
        "black professional broadcast dynamic microphones with articulated metal boom arms, natural skin texture, "
        "professional eye-level camera, believable room depth, generous headroom, no text, no logos")
    prompts={
        "Alex":"A single adult male podcast host Alex, seated waist-up, charcoal gray crew-neck sweater, shoulders and hands visible, looking slightly to camera right toward his cohost, neutral relaxed closed mouth, medium shot, "+studio,
        "Emma":"A single adult female podcast host Emma, seated waist-up, muted cream knit sweater, shoulders and hands visible, looking slightly to camera left toward her cohost, neutral relaxed closed mouth, medium shot, "+studio,
        "wide":"Wide two-shot of two adult podcast hosts seated across the same desk, male Alex on left in charcoal gray crew-neck sweater, female Emma on right in muted cream knit sweater, both waist-up, subtly looking toward each other, two distinct realistic microphones, "+studio}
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
    seed={"Alex":340301,"Emma":340302,"wide":340303}[a.camera]
    with torch.inference_mode():
        result=pipe(prompt=prompts[a.camera],negative_prompt="illustration, cartoon, waxy skin, plastic face, duplicate face, malformed hands, distorted microphone, cropped head, text, watermark, blurry, low detail",
            width=width,height=height,num_inference_steps=16,guidance_scale=5.5,
            ip_adapter_image=images,generator=torch.Generator(device="cpu").manual_seed(seed),**options).images[0]
    assert result.size==(width,height)
    raw=a.out/(a.camera+"-raw.png")
    result.save(raw)
    candidate=a.out/(a.camera+".png")
    result.crop((0,4,1920,1084)).save(candidate)
    report=dict(camera=a.camera,source_records=source_records,base=base,base_revision=base_rev,
        adapter=adapter,adapter_revision=adapter_rev,adapter_sha256=meta.lfs.sha256,
        model_license_notice="SDXL Open RAIL++-M; IP-Adapter Apache-2.0; review source and output rights before use",
        seed=seed,prompt=prompts[a.camera],steps=16,generated_size=[width,height],
        candidate_size=[1920,1080],cropped_only=True,upscaled_v2=False,
        candidate_sha256=digest(candidate),raw_sha256=digest(raw),elapsed_s=time.monotonic()-started,
        identity_review=False,studio_continuity_review=False,rights_review=False,
        neural_motion_verified=False,visual_acceptance=False,final_video=False)
    (a.out/"report.json").write_text(json.dumps(report,indent=2))
    print("V3_NATIVE_REFERENCE_CANDIDATE",json.dumps(report),flush=True)
if __name__=="__main__":main()
