import unittest,tempfile,hashlib
from pathlib import Path
from musetalk_x21_config import build
class Tests(unittest.TestCase):
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            b=Path(d)
            for n in ("env/bin/python","model/source/scripts/inference.py","model/source/models/u","model/source/models/c","model/source/models/w/weights"):
                p=b/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b"test")
            cfg=build(b,"models/u","models/c","models/w")
            self.assertTrue(cfg["low_memory"])
            self.assertEqual(len(cfg["models"]),3)
            self.assertEqual(cfg["models"]["models/u"],hashlib.sha256(b"test").hexdigest())
            with self.assertRaises(ValueError):build(b,"../../outside","models/c","models/w")
            (b/"model/source/models/w/weights").unlink()
            with self.assertRaises(ValueError):build(b,"models/u","models/c","models/w")
if __name__=="__main__":unittest.main(verbosity=2)
