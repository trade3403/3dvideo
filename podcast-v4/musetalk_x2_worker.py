"""Isolated MuseTalk worker adapter. Worker must emit a new MP4; no shell."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path
from fractions import Fraction

def probe(path):
    result=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-count_frames","-show_entries","stream=width,height,avg_frame_rate,nb_read_frames","-of","json",str(path)],check=True,capture_output=True,text=True,timeout=60)
    stream=json.loads(result.stdout)["streams"][0]
    return (int(stream["width"]),int(stream["height"]),Fraction(stream["avg_frame_rate"]),int(stream["nb_read_frames"]))

def run_worker(command,video,audio,output,frames,timeout=600):
    video,audio,output=map(lambda p:Path(p).resolve(),(video,audio,output))
    if not video.is_file() or not audio.is_file() or output.exists():
        raise ValueError("missing input or existing output")
    if type(frames) is not int or frames<=0:raise ValueError("invalid frame count")
    width,height,fps,count=probe(video)
    if fps!=30 or count!=frames:raise ValueError("input timeline mismatch")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate=Path(tmp)/"result.mp4"
        subprocess.run([*command,"--video",str(video),"--audio",str(audio),"--output",str(candidate)],check=True,timeout=timeout)
        if not candidate.is_file() or probe(candidate)!=(width,height,fps,count):
            raise ValueError("worker output timeline mismatch")
        candidate.replace(output)
    return dict(frames=count,width=width,height=height,fps=30)

class Tests(unittest.TestCase):
    def test_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);v=p/"input.mp4";a=p/"audio.wav";o=p/"out.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=64x64:r=30","-frames:v","30","-c:v","libx264",str(v)],check=True)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","anullsrc=r=48000:cl=mono","-t","1",str(a)],check=True)
            worker=p/"worker.py"
            worker.write_text("import argparse,shutil\np=argparse.ArgumentParser()\nfor n in ('video','audio','output'):p.add_argument('--'+n)\na=p.parse_args()\nshutil.copyfile(a.video,a.output)\n")
            self.assertEqual(run_worker([sys.executable,str(worker)],v,a,o,30)["frames"],30)
            with self.assertRaises(ValueError):run_worker([sys.executable,str(worker)],v,a,o,30)
            with self.assertRaises(ValueError):run_worker([sys.executable,str(worker)],v,a,p/"bad.mp4",29)
            worker.write_text("raise SystemExit(2)\n")
            with self.assertRaises(subprocess.CalledProcessError):run_worker([sys.executable,str(worker)],v,a,p/"fail.mp4",30)
            self.assertFalse((p/"fail.mp4").exists())

if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
    out=Path("x2-output");out.mkdir(exist_ok=True)
    (out/"audit.json").write_text(json.dumps(dict(mock_worker=True,inference=False,frames=30,hd_acceptance=False),indent=2))
