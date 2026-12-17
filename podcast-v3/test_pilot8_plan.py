import unittest
from pilot8_plan import *
class TestPilot(unittest.TestCase):
    def test_plan(self):
        validate_plan()
        self.assertEqual(sum(x[3] for x in SEGMENTS),200)
        self.assertEqual(sum(x[3]*(2 if x[0]=="wide" else 1) for x in SEGMENTS),225)
    def test_audio_no_truncation(self):
        raw=b"\x01\x00"*81001
        data=fixed_turn(raw)
        self.assertEqual(len(data),192000)
        self.assertEqual(data[:len(raw)],raw)
        self.assertEqual(set(data[len(raw):]),{0})
        with self.assertRaises(ValueError):fixed_turn(b"\x01\x00"*95000)
    def test_blink(self):
        self.assertEqual(blink_envelope(24,24),1.)
        self.assertEqual(blink_envelope(20,24),0.)
        self.assertAlmostEqual(blink_envelope(23,24),blink_envelope(25,24))
if __name__=="__main__":unittest.main()
