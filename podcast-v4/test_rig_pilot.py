import unittest
import numpy as np
from rig_pilot import drive
class RigTests(unittest.TestCase):
    def test_rest_and_bone_length(self):
        elbow=np.array([10.,50.]);wrist=np.array([100.,60.])
        hand=np.array([[100.+i*3,60.+(i%4)*7] for i in range(21)],dtype=float)
        for t in (0.,1.):
            w,h,c=drive(elbow,wrist,hand,t)
            np.testing.assert_allclose(w,wrist,atol=1e-8)
            np.testing.assert_allclose(h,hand,atol=1e-8)
        w,h,c=drive(elbow,wrist,hand,.5)
        self.assertAlmostEqual(np.linalg.norm(w-elbow),np.linalg.norm(wrist-elbow))
        self.assertGreater(np.linalg.norm(w-wrist),1)
        self.assertGreater(c["finger_envelope"],.9)
        self.assertFalse(np.allclose(h,hand))
if __name__=="__main__":unittest.main()
