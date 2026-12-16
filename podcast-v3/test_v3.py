import unittest
from PIL import Image,ImageDraw,ImageChops
from compose import extract,restore
from shots import build
class V3(unittest.TestCase):
    def timeline(self):
        n=[211,187,240,175,248,131,200,108];cur=0;c=[]
        for i,k in enumerate(n):
            c.append(dict(index=i,speaker="Alex" if i%2==0 else "Emma",start_frame=cur,end_frame=cur+k));cur+=k
        return dict(fps=25,frames=1500,cues=c)
    def test_camera_fallback(self):
        p=build(self.timeline(),{"Alex","Emma"})
        self.assertEqual(len(p["shots"]),8)
        self.assertEqual(sum(s["end_frame"]-s["start_frame"] for s in p["shots"]),1500)
    def test_optional_shots(self):
        p=build(self.timeline(),{"Alex","Emma","wide_Alex","listen_Emma","listen_Alex"})
        s=p["shots"];self.assertGreater(len(s),8)
        self.assertEqual(s[0]["start_frame"],0);self.assertEqual(s[-1]["end_frame"],1500)
        self.assertTrue(all(a["end_frame"]==b["start_frame"] for a,b in zip(s,s[1:])))
        self.assertTrue(any(x["camera"]=="wide_Alex" for x in s))
        self.assertTrue(any(x["camera"]=="listen_Emma" for x in s))
    def test_missing_speaker(self):
        with self.assertRaises(ValueError):build(self.timeline(),{"Alex"})
    def test_roi_preservation(self):
        scene=Image.new("RGB",(1920,1080),(15,35,55));box=(640,200,1280,840)
        self.assertEqual(extract(scene,box).size,(512,512))
        mask=Image.new("L",(512,512),0);ImageDraw.Draw(mask).ellipse((30,30,481,481),fill=255)
        out=restore(scene,box,Image.new("RGB",(512,512),(200,50,20)),mask)
        d=ImageChops.difference(scene,out).getbbox()
        self.assertIsNotNone(d);self.assertTrue(box[0]<d[0]<d[2]<box[2] and box[1]<d[1]<d[3]<box[3])
        self.assertEqual(out.getpixel((960,520)),(200,50,20))
        self.assertEqual(out.getpixel((100,100)),scene.getpixel((100,100)))
    def test_bad_mask_rejected(self):
        with self.assertRaises(ValueError):restore(Image.new("RGB",(1920,1080)),(640,200,1280,840),Image.new("RGB",(512,512)),Image.new("L",(512,512),255))
if __name__=="__main__":unittest.main()
