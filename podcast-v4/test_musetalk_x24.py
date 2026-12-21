import hashlib,sys,tempfile,unittest,venv
from pathlib import Path
from musetalk_x6_runtime import preflight
class Tests(unittest.TestCase):
    def test_virtualenv(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);env=root/"env"
            venv.EnvBuilder(with_pip=False,symlinks=True).create(env)
            python=env/"bin/python"
            self.assertTrue(python.is_symlink())
            # Fixture torch exists only in this virtualenv; no actual CUDA claim.
            site=next((env/"lib").glob("python*/site-packages"))
            (site/"torch.py").write_text("class cuda:\n    @staticmethod\n    def is_available(): return True\n    @staticmethod\n    def device_count(): return 1\n")
            worker=root/"worker.py";worker.write_text("")
            model=root/"model";model.write_bytes(b"fixture")
            cmd,gpu=preflight(dict(root=str(root),python=str(python),worker="worker.py",models={"model":hashlib.sha256(b"fixture").hexdigest()}))
            self.assertEqual(cmd[0],str(python))
            self.assertTrue(gpu["cuda"])
if __name__=="__main__":unittest.main(verbosity=2)
