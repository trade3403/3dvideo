import hashlib, tempfile, unittest
from pathlib import Path
from PIL import Image,ImageDraw
from intake import validate
from render import render_frame

class NativeIntake(unittest.TestCase):
    def setup(self,root):
        cams={}
        for i,(name,faces) in enumerate([("Alex",{"Alex":[500,200,1012,712]}),
            ("Emma",{"Emma":[700,200,1212,712]}),
            ("wide",{"Alex":[320,200,704,584],"Emma":[1216,200,1600,584]})]):
            p=root/f"{name}.png"
            Image.new("RGB",(1920,1080),(20+i,40,60)).save(p)
            # These are synthetic test fixtures; simulated review only tests validation logic.
            cams[name]=dict(file=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                internal_fixture=False,upscaled_v2=False,source_evidence="UNIT TEST",
                native_origin_evidence="UNIT TEST",rights_evidence="UNIT TEST",reviewer="UNIT TEST",
                review={k:True for k in ("native_origin","identity","half_body","studio_continuity","rights")},
                faces=faces)
        return dict(scene_id="studio-tech-v3",cameras=cams)
    def test_review_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=self.setup(root)
            self.assertEqual(set(validate(m,root)),{"Alex","Emma","wide"})
            m["cameras"]["Alex"]["review"]["identity"]=False
            with self.assertRaises(ValueError):validate(m,root)
            m["cameras"]["Alex"]["review"]["identity"]=True
            m["cameras"]["Alex"]["sha256"]="0"*64
            with self.assertRaises(ValueError):validate(m,root)
    def test_fixture_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=self.setup(root);m["cameras"]["wide"]["upscaled_v2"]=True
            with self.assertRaises(ValueError):validate(m,root)
    def test_wide_independent_faces(self):
        scene=Image.new("RGB",(1920,1080),(20,40,60))
        alpha=Image.new("L",(512,512),0);ImageDraw.Draw(alpha).ellipse((30,30,481,481),fill=255)
        faces={"Alex":(320,200,704,584),"Emma":(1216,200,1600,584)}
        patches={"Alex":{"image":Image.new("RGB",(512,512),(220,40,40)),"alpha":alpha,"role":"speaking"},
                 "Emma":{"image":Image.new("RGB",(512,512),(40,220,40)),"alpha":alpha,"role":"listening"}}
        out=render_frame(scene,faces,patches,"Alex")
        self.assertEqual(out.getpixel((512,392)),(220,40,40))
        self.assertEqual(out.getpixel((1408,392)),(40,220,40))
        self.assertEqual(out.getpixel((960,392)),(20,40,60))
        with self.assertRaises(ValueError):render_frame(scene,faces,patches,"Emma")
        with self.assertRaises(ValueError):render_frame(scene,faces,{"Alex":patches["Alex"]},"Alex")
if __name__=="__main__":unittest.main()
