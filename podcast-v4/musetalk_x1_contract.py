"""X1 isolated frame-aligned audio job contract; no inference."""
import json, wave, tempfile, unittest
from pathlib import Path

FPS=30
RATE=48000
SAMPLES_PER_FRAME=RATE//FPS

def plan(turns,total_frames):
    if type(total_frames) is not int or total_frames<=0:
        raise ValueError("invalid frame count")
    jobs=[]
    end=0
    for t in turns:
        speaker=t["speaker"];start=t["start"];stop=t["end"]
        if speaker not in ("Alex","Emma") or type(start) is not int or type(stop) is not int or not end<=start<stop<=total_frames:
            raise ValueError("invalid or overlapping turn")
        jobs.append(dict(speaker=speaker,start_frame=start,end_frame=stop,start_sample=start*SAMPLES_PER_FRAME,end_sample=stop*SAMPLES_PER_FRAME))
        end=stop
    return jobs

def extract(wav,job,out,total_frames):
    with wave.open(str(wav),"rb") as src:
        if (src.getframerate(),src.getnchannels(),src.getsampwidth(),src.getnframes())!=(RATE,1,2,total_frames*SAMPLES_PER_FRAME):
            raise ValueError("expected exact 48kHz mono PCM timeline")
        src.setpos(job["start_sample"])
        count=job["end_sample"]-job["start_sample"]
        data=src.readframes(count)
        if len(data)!=count*2: raise ValueError("truncated audio")
    with wave.open(str(out),"wb") as dst:
        dst.setparams((1,2,RATE,0,"NONE","not compressed"))
        dst.writeframes(data)

class Tests(unittest.TestCase):
    def test_contract(self):
        jobs=plan([dict(speaker="Alex",start=0,end=30),dict(speaker="Emma",start=45,end=60)],1800)
        self.assertEqual(jobs[1]["start_sample"],72000)
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"source.wav";dst=Path(tmp)/"turn.wav"
            with wave.open(str(src),"wb") as w:
                w.setparams((1,2,RATE,0,"NONE","not compressed"))
                w.writeframes(b"\x00\x00"*72000+b"\x01\x00"*24000)
            extract(src,jobs[1],dst,60)
            with wave.open(str(dst),"rb") as w:
                self.assertEqual(w.getnframes(),24000)
                self.assertEqual(w.readframes(24000),b"\x01\x00"*24000)
            with self.assertRaises(ValueError):extract(src,jobs[1],dst,1800)
    def test_invalid(self):
        for turns in ([dict(speaker="Other",start=0,end=1)], [dict(speaker="Alex",start=0,end=5),dict(speaker="Emma",start=4,end=6)], [dict(speaker="Alex",start=0,end=1801)]):
            with self.assertRaises(ValueError):plan(turns,1800)

if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
    out=Path("x1-output");out.mkdir(exist_ok=True)
    (out/"audit.json").write_text(json.dumps(dict(tests=result.testsRun,fps=FPS,rate=RATE,total_frames=1800,inference=False,hd_acceptance=False),indent=2))
