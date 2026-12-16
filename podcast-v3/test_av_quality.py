import importlib.util
import tempfile
import unittest
import wave
import math
import struct
from pathlib import Path
from av_quality import normalize,subtitles
spec=importlib.util.spec_from_file_location("prepare",Path(__file__).resolve().parents[1]/"podcast/prepare.py")
prepare=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)
class AV(unittest.TestCase):
    def test_subtitles(self):
        import json
        dialogue=json.loads((Path(__file__).resolve().parents[1]/"podcast/dialogue.json").read_text())
        n=[211,187,240,175,248,131,200,108]
        cur=0;cues=[]
        for i,(d,k) in enumerate(zip(dialogue,n)):
            cues.append(dict(d,index=i,start_frame=cur,end_frame=cur+k))
            cur+=k
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"s.ass"
            prepare.write_ass(p,cues)
            src=p.read_text()
            result=subtitles(dict(fps=25,frames=1500,cues=cues),src)
            self.assertIn("Style: English,Noto Sans,48,",result)
            self.assertIn("Style: Chinese,Noto Sans CJK SC,46,",result)
            self.assertEqual([s for s in src.splitlines() if s.startswith("Dialogue: ")],
                             [s for s in result.splitlines() if s.startswith("Dialogue: ")])
            with self.assertRaises(ValueError):
                subtitles(dict(fps=25,frames=1500,cues=cues),src.replace("0:00:00.00","0:00:00.04"))
    def test_loudness(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);source=p/"quiet.wav";dest=p/"normalized.wav"
            sr=24000
            with wave.open(str(source),"wb") as w:
                w.setparams((1,2,sr,0,"NONE","not compressed"))
                w.writeframes(b"".join(struct.pack("<h",int(900*math.sin(2*math.pi*440*i/sr))) for i in range(sr*5)))
            r=normalize(source,dest)
            self.assertLess(r["before"]["input_i"],-25)
            self.assertLessEqual(abs(r["after"]["input_i"]+16),1)
            with wave.open(str(dest)) as w:
                self.assertEqual(w.getframerate(),48000)
                self.assertEqual(w.getnframes(),240000)
if __name__=="__main__":unittest.main()
