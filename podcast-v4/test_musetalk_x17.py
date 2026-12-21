import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from musetalk_x17_acceptance import run,verify
class Tests(unittest.TestCase):
    def test_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"out"
            with patch("musetalk_x17_acceptance.audit",side_effect=ValueError("invalid source")),patch("musetalk_x17_acceptance.pipeline") as p:
                with self.assertRaises(ValueError):run("config","manifest",out)
                p.assert_not_called()
            self.assertFalse(out.exists())
    def test_failed_final(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"out"
            def worker(c,m,p):p.mkdir();(p/"video.mp4").touch()
            with patch("musetalk_x17_acceptance.audit",return_value={}),patch("musetalk_x17_acceptance.pipeline",side_effect=worker),patch("musetalk_x17_acceptance.verify",side_effect=ValueError("bad output")):
                with self.assertRaises(ValueError):run("config","manifest",out)
            self.assertFalse(out.exists())
    def test_wrong_resolution(self):
        with patch("musetalk_x17_acceptance.probe",return_value=(128,64,30,1800)):
            with self.assertRaises(ValueError):verify("unused")
if __name__=="__main__":unittest.main(verbosity=2)
