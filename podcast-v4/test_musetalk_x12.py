import tempfile,unittest,json,wave,subprocess
from pathlib import Path
import numpy as np
from musetalk_x12_timeline import integrate
from musetalk_x5_assembly import ff
from musetalk_x2_worker import probe
from musetalk_x1_contract import RATE,SAMPLES_PER_FRAME
from musetalk_x9_integration import decode
class Tests(unittest.TestCase):
    def test_full_timeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            def video(name,color,n):
                v=p/(name+".mp4");ff("-f","lavfi","-i",f"color=c={color}:s=64x64:r=30","-frames:v",n,"-c:v","libx264",v);return v
            videos={"Alex":video("a","red",1800),"Emma":video("e","blue",1800)}
            turns=[dict(speaker="Alex",start=30,end=630),dict(speaker="Emma",start=660,end=1260),dict(speaker="Alex",start=1290,end=1770)]
            clips=[];masks=[]
            for i,j in enumerate(turns):
                n=j["end"]-j["start"];clips.append(video("clip"+str(i),"white",n))
                m=p/f"mask{i}.npy";a=np.lib.format.open_memmap(m,mode="w+",dtype=np.float32,shape=(n,64,64));a[:]=0;a[:,16:48,16:48]=1;del a;masks.append(m)
            audio=p/"audio.wav"
            with wave.open(str(audio),"wb") as a:
                a.setparams((1,2,RATE,0,"NONE","not compressed"));a.writeframes(b"\x00\x00"*(1800*SAMPLES_PER_FRAME))
            subs=[p/"en.srt",p/"zh.srt"]
            for f,t in zip(subs,("Hello","你好")):f.write_text("1\n00:00:01,000 --> 00:00:59,000\n"+t+"\n",encoding="utf-8")
            out=p/"out.mp4";integrate(videos,turns,clips,masks,audio,subs,1800,out)
            self.assertEqual(probe(out),(128,64,30,1800))
            frames=decode(out,0,1800,128,64)
            for i,x in ((300,32),(900,96),(1500,32)):self.assertGreater(int(frames[i,32,x].min()),200)
            for i,x in ((30,32),(629,32),(660,96),(1259,96),(1290,32),(1769,32),(300,96),(900,32)):self.assertLess(int(frames[i,32,x,1]),30)
            streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(out)]))["streams"]
            self.assertEqual([s["codec_type"] for s in streams],["video","audio","subtitle","subtitle"])
            dest=Path("x12-output");dest.mkdir(exist_ok=True)
            (dest/"fixture.mp4").write_bytes(out.read_bytes())
            (dest/"audit.json").write_text(json.dumps(dict(frames=1800,fps=30,seconds=60,width=128,height=64,turns=3,synthetic=True,inference=False,hd_acceptance=False)))
if __name__=="__main__":unittest.main(verbosity=2)
