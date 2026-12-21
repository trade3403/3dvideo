"""X13 short full-HD synthetic pipeline benchmark, not visual acceptance."""
import json,resource,tempfile,time,wave,shutil,subprocess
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
        p=Path(tmp);total=90;w,h=960,1080
        def video(name,color,n):
            v=p/(name+".mp4")
            ff("-f","lavfi","-i",f"color=c={color}:s={w}x{h}:r=30","-frames:v",n,"-c:v","libx264","-threads","2",v)
            return v
        videos={"Alex":video("a","red",total),"Emma":video("e","blue",total)}
        turns=[dict(speaker="Alex",start=0,end=30),dict(speaker="Emma",start=30,end=60)]
        clips=[video("a-turn","white",30),video("e-turn","white",30)]
        masks=[]
        for i in range(2):
            path=p/f"mask{i}.npy";m=np.lib.format.open_memmap(path,mode="w+",dtype=np.float32,shape=(30,h,w))
            m[:]=0;m[:,360:720,320:640]=1;del m;masks.append(path)
        audio=p/"audio.wav"
        with wave.open(str(audio),"wb") as a:
            a.setparams((1,2,RATE,0,"NONE","not compressed"));a.writeframes(b"\x00\x00"*(total*SAMPLES_PER_FRAME))
        subs=[p/"en.srt",p/"zh.srt"]
        for f,t in zip(subs,("Hello","你好")):f.write_text("1\n00:00:00,100 --> 00:00:02,900\n"+t+"\n",encoding="utf-8")
        out=output/"fixture.mp4"
        free_before=shutil.disk_usage(tmp).free
        tick=time.monotonic()
        integrate(videos,turns,clips,masks,audio,subs,total,out)
        elapsed=time.monotonic()-tick
        if probe(out)!=(1920,1080,30,total):raise ValueError("HD timeline mismatch")
        streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(out)]))["streams"]
        if [s["codec_type"] for s in streams]!=["video","audio","subtitle","subtitle"]:raise ValueError("stream mismatch")
        for frame,x,white in [(0,480,False),(15,480,True),(15,1440,False),(45,1440,True),(45,480,False),(89,1440,False)]:
            raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(out),"-vf",f"select=eq(n\\,{frame}),crop=2:2:{x}:540","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"])
            if len(raw)!=12 or (min(raw)>200)!=white:raise ValueError("pixel mismatch")
        audit=dict(width=1920,height=1080,frames=total,fps=30,seconds=3,assembly_seconds=elapsed,total_seconds=time.monotonic()-start,python_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,temp_free_before_bytes=free_before,temp_free_after_bytes=shutil.disk_usage(tmp).free,output_bytes=out.stat().st_size,synthetic=True,inference=False,hd_acceptance=False)
        (output/"audit.json").write_text(json.dumps(audit,indent=2));print(json.dumps(audit))
if __name__=="__main__":benchmark("x13-output")
