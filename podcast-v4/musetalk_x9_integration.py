"""X9: integrate X4 masked blending into X5 replacement clips."""
import json, subprocess, tempfile, unittest, wave
from pathlib import Path
import numpy as np
from musetalk_x1_contract import plan,RATE,SAMPLES_PER_FRAME
from musetalk_x2_worker import probe
from musetalk_x4_blend import blend
from musetalk_x5_assembly import assemble,ff

def decode(path,start,end,w,h):
    data=subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-vf",f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS","-an","-f","rawvideo","-pix_fmt","rgb24","-"],timeout=120)
    return np.frombuffer(data,dtype=np.uint8).reshape(end-start,h,w,3)

def integrate(videos,turns,clips,masks,audio,subtitles,total,output):
    jobs=plan(turns,total)
    if len(jobs)!=len(clips) or len(jobs)!=len(masks):raise ValueError("missing clip or mask")
    with tempfile.TemporaryDirectory() as tmp:
        replacements=[]
        for i,(job,clip,mask) in enumerate(zip(jobs,clips,masks)):
            start,end=job["start_frame"],job["end_frame"]
            base=videos[job["speaker"]]
            w,h,fps,n=probe(base)
            if (fps,n)!=(30,total) or probe(clip)!=(w,h,30,end-start):raise ValueError("timeline mismatch")
            # Bound memory: at most ten seconds per turn; longer turns require streaming implementation.
            if end-start>300:raise ValueError("turn exceeds blend memory limit")
            original=decode(base,start,end,w,h)
            generated=decode(clip,0,end-start,w,h)
            alpha=np.load(mask,allow_pickle=False)
            frames=blend(original,generated,alpha)
            dest=Path(tmp)/f"{i}.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r","30","-i","-","-c:v","libx264","-pix_fmt","yuv420p",str(dest)],input=frames.tobytes(),check=True,timeout=120)
            replacements.append(dest)
        assemble(videos,turns,replacements,audio,subtitles,total,output)

class Tests(unittest.TestCase):
    def test_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            def video(name,color,n):
                v=p/(name+".mp4");ff("-f","lavfi","-i",f"color=c={color}:s=64x64:r=30","-frames:v",n,"-c:v","libx264",v);return v
            videos={"Alex":video("a","red",30),"Emma":video("e","blue",30)}
            clips=[video("turn","white",15)]
            mask=np.zeros((15,64,64),dtype=np.float32);mask[:,16:48,16:48]=1
            m=p/"mask.npy";np.save(m,mask)
            a=p/"audio.wav"
            with wave.open(str(a),"wb") as f:
                f.setparams((1,2,RATE,0,"NONE","not compressed"));f.writeframes(b"\x00\x00"*(30*SAMPLES_PER_FRAME))
            subs=[p/"en.srt",p/"zh.srt"]
            for f,t in zip(subs,("Hello","你好")):f.write_text("1\n00:00:00,100 --> 00:00:00,900\n"+t+"\n",encoding="utf-8")
            turns=[dict(speaker="Alex",start=5,end=20)]
            out=p/"out.mp4";integrate(videos,turns,clips,[m],a,subs,30,out)
            self.assertEqual(probe(out),(128,64,30,30))
            frames=decode(out,0,30,128,64)
            self.assertGreater(int(frames[12,32,32].min()),200)
            self.assertLess(int(frames[12,8,8,1]),30)
            self.assertLess(int(frames[5,32,32,1]),30)
            self.assertLess(int(frames[19,32,32,1]),30)
            self.assertGreater(int(frames[12,32,96,2]),200)
            dest=Path("x9-output");dest.mkdir(exist_ok=True)
            (dest/"fixture.mp4").write_bytes(out.read_bytes())
            (dest/"audit.json").write_text(json.dumps(dict(synthetic=True,inference=False,hd_acceptance=False,frames=30,mask_integrated=True),indent=2))

if __name__=="__main__":unittest.main(verbosity=2)
