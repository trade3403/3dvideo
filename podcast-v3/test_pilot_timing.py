import unittest
from pilot_timing import pad_turn,source_index
class Timing(unittest.TestCase):
    def test_full_speech_preserved(self):
        raw=b"\x01\x00"*41501
        data,n=pad_turn(raw)
        self.assertEqual(n,47)
        self.assertEqual(data[:len(raw)],raw)
        self.assertEqual(len(data),n*1920)
        self.assertEqual(set(data[len(raw):]),{0})
    def test_monotonic_no_loop(self):
        for n in (1,18,25,47,100):
            x=[source_index(i,n) for i in range(n)]
            self.assertEqual(x,sorted(x))
            self.assertEqual(x[0],0)
            if n>1:self.assertEqual(x[-1],24)
    def test_bound(self):
        with self.assertRaises(ValueError):pad_turn(b"\x01\x00"*100000)
if __name__=="__main__":unittest.main()
