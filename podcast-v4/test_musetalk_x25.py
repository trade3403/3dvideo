import hashlib,json,subprocess,tempfile,unittest,wave
from pathlib import Path
from musetalk_x25_preview import preview
class Tests(unittest.TestCase):
    def test_preview(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=p/"smoke.mp4";a=p/"source.wav";o=p/"preview.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=64x64:r=30","-frames:v","90","-c:v","libx264",str(v)],check=True)
            (p/"audit.json").write_text(json.dumps(dict(width=64,height=64,frames=90,sha256=hashlib.sha256(v.read_bytes()).hexdigest())))
            with wave.open(str(a),"wb") as f:
                f.setparams((1,2,48000,0,"NONE","not compressed"));f.writeframes(b"\x00\x00"*144000)
            preview(p,a,o)
            streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(o)]))["streams"]
            self.assertEqual([s["codec_type"] for s in streams],["video","audio"])
            with self.assertRaises(ValueError):preview(p,a,o)
            v.write_bytes(b"bad")
            with self.assertRaises(ValueError):preview(p,a,p/"bad.mp4")
            self.assertFalse((p/"bad.mp4").exists())
if __name__=="__main__":unittest.main(verbosity=2)
