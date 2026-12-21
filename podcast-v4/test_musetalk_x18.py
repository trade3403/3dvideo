import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
from musetalk_x18_local import inspect
class Tests(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            with patch("musetalk_x18_local.command") as c:
                with self.assertRaises(ValueError):inspect(d,[])
                c.assert_not_called()
    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            b=Path(d)
            for n in ("env/bin/python","model/source/scripts/inference.py","model/source/models/weight","candidate.mp4"):
                p=b/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b"x")
            with patch("musetalk_x18_local.command",side_effect=[json.dumps({"fp16_matmul":True}),"pip test",json.dumps({"streams":[{"width":960,"height":1080,"avg_frame_rate":"30/1","nb_frames":"1800"}]})]):
                result=inspect(b,[b/"candidate.mp4"])
            self.assertTrue(result["candidates"][0]["nominal_x16_match"])
            self.assertFalse(result["inference"])
            self.assertFalse(result["hd_acceptance"])
if __name__=="__main__":unittest.main(verbosity=2)
