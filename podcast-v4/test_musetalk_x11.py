import tempfile,unittest,json
from pathlib import Path
import numpy as np
from musetalk_x11_video import replace_clip
from musetalk_x5_assembly import ff
from musetalk_x2_worker import probe
from musetalk_x9_integration import decode
class Tests(unittest.TestCase):
    def test_long_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name,color,n in (("base","red",360),("clip","white",330)):
                ff("-f","lavfi","-i",f"color=c={color}:s=64x64:r=30","-frames:v",n,"-c:v","libx264",p/(name+".mp4"))
            m=np.zeros((330,64,64),dtype=np.float32);m[:,16:48,16:48]=1
            np.save(p/"mask.npy",m)
            args=(p/"base.mp4",p/"clip.mp4",p/"mask.npy",10,340)
            out=p/"out.mp4";replace_clip(*args,out)
            self.assertEqual(probe(out),(64,64,30,330))
            frames=decode(out,0,330,64,64)
            for i in (0,329):self.assertLess(int(frames[i,32,32,1]),30)
            for i in (7,8,9,160,320):self.assertGreater(int(frames[i,32,32].min()),200)
            self.assertLess(int(frames[160,8,8,1]),30)
            m[-1]=np.nan;np.save(p/"mask.npy",m)
            with self.assertRaises(ValueError):replace_clip(*args,p/"bad.mp4")
            self.assertFalse((p/"bad.mp4").exists())
            dest=Path("x11-output");dest.mkdir(exist_ok=True)
            (dest/"fixture.mp4").write_bytes(out.read_bytes())
            (dest/"audit.json").write_text(json.dumps(dict(frames=330,chunk=8,synthetic=True,hd_acceptance=False,inference=False)))
if __name__=="__main__":unittest.main(verbosity=2)
