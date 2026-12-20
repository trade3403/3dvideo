"""X5: assemble speaker-specific replacement clips and mux audio/subtitles."""
import json, subprocess, tempfile, unittest, wave
from pathlib import Path
from musetalk_x1_contract import plan, RATE, SAMPLES_PER_FRAME
from musetalk_x2_worker import probe

def ff(*args):
    subprocess.run(["ffmpeg","-v","error","-nostdin",*map(str,args)],check=True,timeout=300)

def assemble(videos,turns,clips,audio,subtitles,total,output):
    jobs=plan(turns,total)
    output=Path(output).resolve()
    if output.exists():raise ValueError("existing output")
    specs=[probe(videos[n]) for n in ("Alex","Emma")]
    if specs[0]!=specs[1] or specs[0][2:]!=(30,total):raise ValueError("base timeline mismatch")
    w,h,_,_=specs[0]
    with wave.open(str(audio),"rb") as a:
        if (a.getframerate(),a.getnchannels(),a.getsampwidth(),a.getnframes())!=(RATE,1,2,total*SAMPLES_PER_FRAME):raise ValueError("audio mismatch")
    if len(clips)!=len(jobs):raise ValueError("clip count mismatch")
    for j,c in zip(jobs,clips):
        if probe(c)!=(w,h,30,j["end_frame"]-j["start_frame"]):raise ValueError("clip mismatch")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        p=Path(tmp)
        tracks=[]
        for speaker in ("Alex","Emma"):
            parts=[];cursor=0
            def add(src,start,end):
                if end<=start:return
                dest=p/f"{speaker}-{len(parts)}.mp4"
                ff("-i",src,"-vf",f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS","-an","-c:v","libx264","-pix_fmt","yuv420p",dest)
                parts.append(dest)
            for j,c in zip(jobs,clips):
                if j["speaker"]!=speaker:continue
                add(videos[speaker],cursor,j["start_frame"])
                add(c,0,j["end_frame"]-j["start_frame"])
                cursor=j["end_frame"]
            add(videos[speaker],cursor,total)
            listing=p/f"{speaker}.txt"
            listing.write_text("".join("file '"+x.name+"'\n" for x in parts))
            track=p/f"{speaker}.mp4"
            ff("-f","concat","-safe","1","-i",listing,"-c","copy",track)
            if probe(track)!=(w,h,30,total):raise ValueError("assembled track mismatch")
            tracks.append(track)
        result=p/"result.mp4"
        ff("-i",tracks[0],"-i",tracks[1],"-i",audio,"-i",subtitles[0],"-i",subtitles[1],"-filter_complex","[0:v][1:v]hstack=inputs=2[v]","-map","[v]","-map","2:a:0","-map","3:s:0","-map","4:s:0","-metadata:s:s:0","language=eng","-metadata:s:s:1","language=zho","-c:v","libx264","-c:a","aac","-c:s","mov_text",result)
        if probe(result)!=(w*2,h,30,total):raise ValueError("final timeline mismatch")
        result.replace(output)

class Tests(unittest.TestCase):
    def test_assembly(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            def video(name,color,frames):
                v=p/(name+".mp4")
                ff("-f","lavfi","-i",f"color=c={color}:s=64x64:r=30","-frames:v",frames,"-c:v","libx264",v)
                return v
            videos={"Alex":video("a","red",60),"Emma":video("e","blue",60)}
            clips=[video("a-turn","white",15),video("e-turn","white",24)]
            audio=p/"audio.wav"
            with wave.open(str(audio),"wb") as a:
                a.setparams((1,2,RATE,0,"NONE","not compressed"))
                a.writeframes(b"\x00\x00"*(60*SAMPLES_PER_FRAME))
            subs=[p/"en.srt",p/"zh.srt"]
            for f,t in zip(subs,("Hello","你好")):f.write_text("1\n00:00:00,100 --> 00:00:01,800\n"+t+"\n",encoding="utf-8")
            turns=[dict(speaker="Alex",start=3,end=18),dict(speaker="Emma",start=30,end=54)]
            out=p/"out.mp4"
            assemble(videos,turns,clips,audio,subs,60,out)
            self.assertEqual(probe(out),(128,64,30,60))
            streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(out)]))["streams"]
            self.assertEqual([s["codec_type"] for s in streams],["video","audio","subtitle","subtitle"])
            raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(out),"-f","rawvideo","-pix_fmt","rgb24","-"])
            def pixel(frame,x):
                i=(frame*128*64+32*128+x)*3
                return raw[i:i+3]
            for frame,x,white in [(0,32,False),(5,32,True),(5,96,False),(35,96,True),(35,32,False),(59,96,False)]:
                self.assertEqual(min(pixel(frame,x))>200,white)
            with self.assertRaises(ValueError):assemble(videos,turns,clips[::-1],audio,subs,60,p/"bad.mp4")
            self.assertFalse((p/"bad.mp4").exists())
            dest=Path("x5-output");dest.mkdir(exist_ok=True)
            (dest/"fixture.mp4").write_bytes(out.read_bytes())
            (dest/"audit.json").write_text(json.dumps(dict(frames=60,fps=30,width=128,height=64,subtitle_tracks=2,synthetic=True,inference=False,hd_acceptance=False),indent=2))

if __name__=="__main__":unittest.main(verbosity=2)
