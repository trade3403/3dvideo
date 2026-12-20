import tempfile, unittest, sys
from pathlib import Path
from musetalk_x6_runtime import preflight

class Tests(unittest.TestCase):
    def test_missing_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with self.assertRaises(ValueError):
                preflight(dict(root=tmp,python=sys.executable,worker="missing.py",models={}))
            (p/"worker.py").write_text("pass")
            with self.assertRaises(ValueError):
                preflight(dict(root=tmp,python=sys.executable,worker="worker.py",models={}))
            (p/"model.bin").write_bytes(b"fixture")
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                preflight(dict(root=tmp,python=sys.executable,worker="worker.py",models={"model.bin":"0"*64}))

if __name__=="__main__":unittest.main(verbosity=2)
