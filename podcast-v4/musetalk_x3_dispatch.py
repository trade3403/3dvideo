"""X3 speaker-specific turn dispatch, using X1 and X2 contracts."""
import json, subprocess, tempfile, unittest, sys, wave
from pathlib import Path
from musetalk_x1_contract import plan, extract, RATE, SAMPLES_PER_FRAME
from musetalk_x2_worker import run_worker, probe

def dispatch(turns,total_frames,videos,audio,command,output,worker_timeout=600):
    if type(worker_timeout) is not int or not 1<=worker_timeout<=3600:raise ValueError("invalid worker timeout")
    jobs=plan(turns,total_frames)
    output=Path(output).resolve()
    if output.exists():raise ValueError("output already exists")
    for speaker in ("Alex","Emma"):
        _,_,fps,count=probe(videos[speaker])
        if fps!=30 or count!=total_frames:raise ValueError("speaker timeline mismatch")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage=Path(tmp)/"results";stage.mkdir()
        for i,job in enumerate(jobs):
            start,end=job["start_frame"],job["end_frame"]
            clip=Path(tmp)/"clip.mp4";wav=Path(tmp)/"clip.wav"
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(videos[job["speaker"]]),"-vf",f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS","-an","-c:v","libx264",str(clip)],check=True,timeout=120)
            extract(audio,job,wav,total_frames)
            name=f"{i:04d}-{job['speaker']}.mp4"
            run_worker(command,clip,wav,stage/name,end-start,timeout=worker_timeout)
            job["clip"]=name
        (stage/"jobs.json").write_text(json.dumps(jobs,indent=2))
        stage.rename(output)
    return jobs

class Tests(unittest.TestCase):
    def test_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);videos={}
            for speaker,color in (("Alex","red"),("Emma","blue")):
                v=p/(speaker+".mp4");videos[speaker]=v
                subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",f"color=c={color}:s=64x64:r=30","-frames:v","60","-c:v","libx264",str(v)],check=True)
            a=p/"audio.wav"
            with wave.open(str(a),"wb") as w:
                w.setparams((1,2,RATE,0,"NONE","not compressed"))
                w.writeframes(b"\x00\x00"*(60*SAMPLES_PER_FRAME))
            worker=p/"worker.py"
            worker.write_text("import argparse,shutil\np=argparse.ArgumentParser()\nfor n in ('video','audio','output'):p.add_argument('--'+n)\na=p.parse_args()\nshutil.copyfile(a.video,a.output)\n")
            turns=[dict(speaker="Alex",start=3,end=18),dict(speaker="Emma",start=30,end=54)]
            jobs=dispatch(turns,60,videos,a,[sys.executable,str(worker)],p/"result")
            self.assertEqual([probe(p/"result"/j["clip"])[3] for j in jobs],[15,24])
            for j,channel in zip(jobs,(0,2)):
                raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(p/"result"/j["clip"]),"-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"])
                self.assertGreater(raw[channel],200)
                self.assertLess(raw[2-channel],30)
            worker.write_text("raise SystemExit(2)\n")
            with self.assertRaises(subprocess.CalledProcessError):dispatch(turns,60,videos,a,[sys.executable,str(worker)],p/"failed")
            self.assertFalse((p/"failed").exists())

if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
    out=Path("x3-output");out.mkdir(exist_ok=True)
    (out/"audit.json").write_text(json.dumps(dict(speakers=2,turn_frames=[15,24],mock_worker=True,inference=False,hd_acceptance=False),indent=2))
