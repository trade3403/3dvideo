"""X11 disk-backed decode and bounded chunk encode."""
import tempfile, subprocess
from pathlib import Path
import numpy as np
from musetalk_x2_worker import probe
from musetalk_x10_chunks import chunks

def decode_disk(video,start,end,w,h,path):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-i",str(video),"-vf",f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS","-an","-pix_fmt","rgb24","-f","rawvideo",str(path)],check=True,timeout=600)
    if path.stat().st_size!=(end-start)*w*h*3:raise ValueError("decoded size mismatch")
    return np.memmap(path,mode="r",dtype=np.uint8,shape=(end-start,h,w,3))

def replace_clip(base,clip,mask,start,end,output,chunk=8):
    output=Path(output).resolve()
    if output.exists():raise ValueError("existing output")
    w,h,fps,n=probe(base)
    if fps!=30 or not 0<=start<end<=n or probe(clip)!=(w,h,30,end-start):raise ValueError("timeline mismatch")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        p=Path(tmp)
        a=decode_disk(base,start,end,w,h,p/"base.rgb")
        b=decode_disk(clip,0,end-start,w,h,p/"clip.rgb")
        m=np.load(mask,mmap_mode="r",allow_pickle=False)
        raw=p/"blend.rgb"
        with raw.open("wb") as f:
            for block in chunks(a,b,m,chunk):f.write(block.tobytes())
        candidate=p/"result.mp4"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r","30","-i",str(raw),"-c:v","libx264","-pix_fmt","yuv420p",str(candidate)],check=True,timeout=600)
        if probe(candidate)!=(w,h,30,end-start):raise ValueError("output mismatch")
        candidate.replace(output)
