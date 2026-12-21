"""X14 full 60-second HD synthetic stress test."""
import json,resource,tempfile,time,wave,shutil,subprocess,threading
from pathlib import Path
import numpy as np
from musetalk_x12_timeline import integrate
from musetalk_x5_assembly import ff
from musetalk_x2_worker import probe
from musetalk_x1_contract import RATE,SAMPLES_PER_FRAME

def benchmark(output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);total=1800;w,h=960,1080
        if shutil.disk_usage(tmp).free<24*1024**3:raise RuntimeError("insufficient scratch space")
        def video(name,color,n):
            v=p/(name+".mp4")
            ff("-f","lavfi","-i",f"color=c={color}:s={w}x{h}:r=30","-frames:v",n,"-c:v","libx264","-threads","2",v)
            return v
        videos={"Alex":video("a","red",total),"Emma":video("e","blue",total)}
        turns=[dict(speaker="Alex",start=30,end=630),dict(speaker="Emma",start=660,end=1260),dict(speaker="Alex",start=1290,end=1770)]
        clips=[];masks=[]
        for i,j in enumerate(turns):
            n=j["end"]-j["start"];clips.append(video(f"clip{i}","white",n))
            path=p/f"mask{i}.npy";m=np.lib.format.open_memmap(path,mode="w+",dtype=np.float32,shape=(n,h,w))
            for k in range(0,n,8):
                m[k:k+8]=0;m[k:k+8,360:720,320:640]=1
            del m;masks.append(path)
        audio=p/"audio.wav"
        with wave.open(str(audio),"wb") as a:
            a.setparams((1,2,RATE,0,"NONE","not compressed"));a.writeframes(b"\x00\x00"*(total*SAMPLES_PER_FRAME))
        subs=[p/"en.srt",p/"zh.srt"]
        for f,t in zip(subs,("Hello","你好")):f.write_text("1\n00:00:01,000 --> 00:00:59,000\n"+t+"\n",encoding="utf-8")
        out=output/"fixture.mp4"
        free=shutil.disk_usage(tmp).free;minimum=[free];stop=threading.Event()
        def sample():
            while not stop.wait(.25):minimum[0]=min(minimum[0],shutil.disk_usage(tmp).free)
        thread=threading.Thread(target=sample);thread.start();tick=time.monotonic()
        try:integrate(videos,turns,clips,masks,audio,subs,total,out)
        finally:stop.set();thread.join()
        elapsed=time.monotonic()-tick
        if probe(out)!=(1920,1080,30,total):raise ValueError("HD timeline mismatch")
        streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(out)]))["streams"]
        if [s["codec_type"] for s in streams]!=["video","audio","subtitle","subtitle"]:raise ValueError("stream mismatch")
        for frame,x,white in [(30,480,False),(300,480,True),(300,1440,False),(629,480,False),(900,1440,True),(900,480,False),(1500,480,True),(1769,480,False)]:
            raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(out),"-vf",f"select=eq(n\\,{frame}),crop=2:2:{x}:540","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"],timeout=180)
            if len(raw)!=12 or (min(raw)>200)!=white:raise ValueError("pixel mismatch")
        audit=dict(width=1920,height=1080,frames=total,fps=30,seconds=60,assembly_seconds=elapsed,total_seconds=time.monotonic()-start,python_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,assembly_sampled_disk_delta_bytes=free-minimum[0],output_bytes=out.stat().st_size,synthetic=True,inference=False,hd_acceptance=False)
        (output/"audit.json").write_text(json.dumps(audit,indent=2));print(json.dumps(audit))
if __name__=="__main__":benchmark("x14-output")
