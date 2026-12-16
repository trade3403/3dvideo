import importlib.util,json,tempfile,unittest,hashlib,subprocess
from pathlib import Path
spec=importlib.util.spec_from_file_location("dynamic",Path(__file__).with_name("dynamic_assets.py"))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class TestGate(unittest.TestCase):
    def test_missing_review_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):m.validate_entry({},Path(d),"studio-tech-v2")
    def test_provenance_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);f=p/"clip.mp4";f.write_bytes(b"fixture")
            e=dict(file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),identity_reference_sha256="a"*64,rights_evidence="unit-test-only",studio_id="studio-tech-v2",rights_approved=True,motion_review_approved=True,identity_review_approved=True)
            self.assertEqual(m.validate_entry(e,p,"studio-tech-v2"),f)
            e["sha256"]="0"*64
            with self.assertRaises(ValueError):m.validate_entry(e,p,"studio-tech-v2")
    def test_frozen_video_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/"frozen.mp4"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-f","lavfi","-i","color=blue:s=1280x720:r=25:d=12","-c:v","libx264","-preset","ultrafast","-pix_fmt","yuv420p",str(src)],check=True)
            with self.assertRaisesRegex(ValueError,"Frozen/static"):m.normalize(src,p/"out.mp4",12)
if __name__=="__main__":unittest.main()
