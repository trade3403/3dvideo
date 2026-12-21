"""X25 audible review preview from an X22 smoke result and its original audio."""
import argparse,hashlib,json,subprocess,tempfile,wave
from pathlib import Path
from musetalk_x2_worker import probe

def preview(smoke_dir,audio,output):
    root=Path(smoke_dir).resolve();output=Path(output).resolve()
    if output.exists():raise ValueError("existing output")
    video=root/"smoke.mp4";audit=json.loads((root/"audit.json").read_text())
    with video.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=audit["sha256"]:raise ValueError("smoke digest mismatch")
    w,h,fps,n=probe(video)
    if fps!=30 or not 30<=n<=300 or (w,h,n)!=(audit["width"],audit["height"],audit["frames"]):raise ValueError("smoke timeline mismatch")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        p=Path(tmp);wav=p/"audio.wav";result=p/"preview.mp4"
        subprocess.run(["ffmpeg","-v","error","-i",str(Path(audio).resolve()),"-t",str(n/30),"-vn","-ac","1","-ar","48000","-c:a","pcm_s16le",str(wav)],check=True,timeout=120)
        with wave.open(str(wav),"rb") as a:
            if a.getnframes()!=n*1600:raise ValueError("short audio")
        subprocess.run(["ffmpeg","-v","error","-i",str(video),"-i",str(wav),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-movflags","+faststart",str(result)],check=True,timeout=120)
        if probe(result)!=(w,h,fps,n):raise ValueError("preview timeline mismatch")
        result.rename(output)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("smoke-dir","audio","output"):p.add_argument("--"+n,required=True)
    a=p.parse_args();preview(a.smoke_dir,a.audio,a.output)
