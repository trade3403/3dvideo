"""X4: bounded spatial alpha and temporal boundary blending for RGB frames."""
import json, unittest
from pathlib import Path
import numpy as np

def blend(base,generated,mask,ramp=3):
    if base.shape!=generated.shape or base.ndim!=4 or base.shape[-1]!=3 or base.dtype!=np.uint8 or generated.dtype!=np.uint8:
        raise ValueError("expected matching uint8 RGB sequences")
    n,h,w,_=base.shape
    if n<1 or type(ramp) is not int or ramp<1:raise ValueError("invalid temporal ramp")
    mask=np.asarray(mask,dtype=np.float32)
    if mask.shape!=(n,h,w) or not np.isfinite(mask).all() or np.any(mask<0) or np.any(mask>1):
        raise ValueError("invalid spatial alpha")
    t=np.arange(n)
    temporal=np.minimum(1,np.minimum(t,n-1-t)/ramp)
    alpha=mask[...,None]*temporal[:,None,None,None]
    return np.rint(base.astype(np.float32)*(1-alpha)+generated.astype(np.float32)*alpha).astype(np.uint8)

class Tests(unittest.TestCase):
    def test_blend(self):
        base=np.full((15,32,32,3),40,dtype=np.uint8)
        generated=np.full_like(base,220)
        mask=np.zeros((15,32,32),dtype=np.float32)
        mask[:,8:24,8:24]=1
        mask[:,8,8:24]=.5
        out=blend(base,generated,mask)
        self.assertTrue(np.array_equal(out[0],base[0]))
        self.assertTrue(np.array_equal(out[-1],base[-1]))
        self.assertTrue(np.array_equal(out[mask==0],base[mask==0]))
        self.assertEqual(out[7,16,16,0],220)
        self.assertEqual(out[7,8,16,0],130)
        jump=int(np.abs(np.diff(out.astype(np.int16),axis=0)).max())
        self.assertLessEqual(jump,60)
        self.assertTrue(np.array_equal(blend(base[:1],generated[:1],mask[:1]),base[:1]))
        return jump
    def test_invalid(self):
        b=np.zeros((2,4,4,3),dtype=np.uint8)
        for m in (np.ones((2,4,4))*2,np.ones((2,4,4))*np.nan,np.ones((4,4))):
            with self.assertRaises(ValueError):blend(b,b,m)
        with self.assertRaises(ValueError):blend(b,b,np.zeros((2,4,4)),0)

if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
    out=Path("x4-output");out.mkdir(exist_ok=True)
    jump=Tests().test_blend()
    (out/"audit.json").write_text(json.dumps(dict(frames=15,max_boundary_step=jump,outside_mask_unchanged=True,synthetic=True,inference=False,hd_acceptance=False),indent=2))
