import unittest,tempfile,json,subprocess,wave
from pathlib import Path
from unittest.mock import patch
from musetalk_x20_local_smoke import run
from musetalk_x2_worker import probe
class Tests(unittest.TestCase):
    def test_local(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c=p/"config.json";v=p/"video.mp4";a=p/"audio.wav";o=p/"out"
            c.write_text(json.dumps({"low_memory":True}))
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=blue:s=64x64:r=25","-t","4","-c:v","libx264",str(v)],check=True)
            with wave.open(str(a),"wb") as w:
                w.setparams((1,2,48000,0,"NONE","not compressed"));w.writeframes(bytes(48000*4*2))
            def fake(config,video,audio,stage):
                self.assertEqual(probe(video)[2:],(30,90))
                with wave.open(str(audio),"rb") as w:self.assertEqual(w.getnframes(),144000)
                stage.mkdir();(stage/"audit.json").write_text("{}")
            with patch("musetalk_x20_local_smoke.smoke",side_effect=fake):run(c,v,a,o)
            self.assertTrue((o/"audit.json").is_file())
            with patch("musetalk_x20_local_smoke.smoke",side_effect=RuntimeError("GPU failure")):
                with self.assertRaises(RuntimeError):run(c,v,a,p/"failed")
            self.assertFalse((p/"failed").exists())
if __name__=="__main__":unittest.main(verbosity=2)
