import hashlib
import tempfile
import unittest
from pathlib import Path
from PIL import Image,ImageDraw
from assemble import frame_plan,iter_frames,encode,probe
from intake import sha

class Assembly(unittest.TestCase):
    def test_timeline_validation(self):
        plan=dict(fps=25,frames=3,shots=[
            dict(start_frame=0,end_frame=2,camera="wide_Alex",active_speaker="Alex"),
            dict(start_frame=2,end_frame=3,camera="listen_Alex",active_speaker="Emma")])
        self.assertEqual([n for n,_ in frame_plan(plan)],[0,1,2])
        plan["shots"][1]["start_frame"]=1
        with self.assertRaises(ValueError):list(frame_plan(plan))
    def test_frame_patches_and_encode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"wide.png";Image.new("RGB",(1920,1080),(30,40,50)).save(src)
            verified={"wide":dict(file=str(src),sha256=sha(src),size=[1920,1080],
                faces={"Alex":[320,200,704,584],"Emma":[1216,200,1600,584]})}
            mask=Image.new("L",(512,512),0)
            ImageDraw.Draw(mask).ellipse((30,30,481,481),fill=255)
            mask.save(root/"alpha.png")
            streams={}
            for host,role,color in (("Alex","speaking",(200,50,30)),("Emma","listening",(30,200,50))):
                d=root/host;d.mkdir();hashes={}
                for i in range(2):
                    p=d/f"{i:06d}.png";Image.new("RGB",(512,512),color).save(p);hashes[str(i)]=sha(p)
                streams[f"wide_Alex/{host}/{role}"]=dict(directory=host,alpha="alpha.png",
                    alpha_sha256=sha(root/"alpha.png"),source_sha256=sha(src),role=role,frame_hashes=hashes)
            # Synthetic fixtures exercise the path; no real asset approval is inferred.
            motion=dict(fps=25,frames=2,internal_fixture=False,scene_hashes={"wide":sha(src)},streams=streams)
            plan=dict(fps=25,frames=2,shots=[dict(start_frame=0,end_frame=2,camera="wide_Alex",active_speaker="Alex")])
            frames=list(iter_frames(plan,verified,motion,root))
            self.assertEqual(frames[0].getpixel((512,392)),(200,50,30))
            self.assertEqual(frames[0].getpixel((1408,392)),(30,200,50))
            self.assertEqual(frames[0].getpixel((960,392)),(30,40,50))
            out=root/"sample.mp4";encode(iter(frames),2,(1920,1080),out)
            self.assertEqual(int(probe(out)["streams"][0]["nb_frames"]),2)
            (root/"Emma/000001.png").unlink()
            with self.assertRaises(ValueError):encode(iter_frames(plan,verified,motion,root),2,(1920,1080),root/"bad.mp4")
            self.assertFalse((root/"bad.mp4").exists())
            self.assertFalse((root/"bad.partial.mp4").exists())
    def test_fixture_rejected(self):
        with self.assertRaises(ValueError):
            list(iter_frames(dict(fps=25,frames=2),{},dict(fps=25,frames=2,internal_fixture=True),Path(".")))
if __name__=="__main__":unittest.main()
