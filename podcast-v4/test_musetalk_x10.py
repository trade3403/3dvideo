import unittest,tempfile,json
from pathlib import Path
import numpy as np
from musetalk_x10_chunks import chunks
from musetalk_x4_blend import blend
class Tests(unittest.TestCase):
    def test_equivalence(self):
        rng=np.random.default_rng(42)
        b=rng.integers(0,256,(601,16,16,3),dtype=np.uint8)
        g=rng.integers(0,256,b.shape,dtype=np.uint8)
        m=rng.random(b.shape[:-1],dtype=np.float32)
        expected=blend(b,g,m)
        for size in (1,8,31,300):
            blocks=list(chunks(b,g,m,size))
            self.assertLessEqual(max(map(len,blocks)),size)
            np.testing.assert_array_equal(np.concatenate(blocks),expected)
    def test_mmap(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            b=np.lib.format.open_memmap(p/"base.npy",mode="w+",dtype=np.uint8,shape=(1800,32,32,3))
            g=np.lib.format.open_memmap(p/"gen.npy",mode="w+",dtype=np.uint8,shape=b.shape)
            m=np.lib.format.open_memmap(p/"mask.npy",mode="w+",dtype=np.float32,shape=b.shape[:-1])
            b[:]=40;g[:]=220;m[:]=1
            count=0
            for block in chunks(b,g,m,8):
                self.assertLessEqual(len(block),8)
                if count==0:self.assertEqual(int(block[0,0,0,0]),40)
                count+=len(block)
            self.assertEqual(count,1800)
            self.assertEqual(int(block[-1,0,0,0]),40)
            m[-1]=np.nan
            with self.assertRaises(ValueError):
                for _ in chunks(b,g,m,8):pass
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
    p=Path("x10-output");p.mkdir(exist_ok=True)
    (p/"audit.json").write_text(json.dumps(dict(frames=1800,chunk=8,fixture_resolution=[32,32],synthetic=True,hd_acceptance=False,inference=False)))
