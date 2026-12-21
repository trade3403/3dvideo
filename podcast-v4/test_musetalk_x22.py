import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from musetalk_x22_local import execute
class Tests(unittest.TestCase):
    def test_publish(self):
        with tempfile.TemporaryDirectory() as d:
            o=Path(d)/"out"
            def fake(c,v,a,stage,seconds):
                stage.mkdir()
                for n in ("smoke.mp4","audit.json"):(stage/n).write_text("fixture")
            with patch("musetalk_x22_local.build",return_value={"low_memory":True}),patch("musetalk_x22_local.run",side_effect=fake):
                execute("b","u","c","w","v","a",o)
                self.assertTrue((o/"runtime.json").is_file())
                with self.assertRaises(ValueError):execute("b","u","c","w","v","a",o)
            with patch("musetalk_x22_local.build",return_value={}),patch("musetalk_x22_local.run",side_effect=RuntimeError):
                with self.assertRaises(RuntimeError):execute("b","u","c","w","v","a",Path(d)/"failed")
            self.assertFalse((Path(d)/"failed").exists())
if __name__=="__main__":unittest.main(verbosity=2)
