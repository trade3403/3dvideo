import unittest,tempfile,json
from pathlib import Path
from musetalk_x16_intake import audit
class Tests(unittest.TestCase):
    def test_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"manifest.json"
            for m in ({},{"synthetic":True},{"synthetic":False,"total_frames":90,"videos":{}},{"synthetic":False,"total_frames":1800,"videos":{"Alex":"missing.mp4","Emma":"missing2.mp4"}}):
                p.write_text(json.dumps(m))
                with self.assertRaises(ValueError):audit(p)
if __name__=="__main__":unittest.main(verbosity=2)
