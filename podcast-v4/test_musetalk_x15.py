import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from musetalk_x15_pipeline import pipeline
class Tests(unittest.TestCase):
    def test_missing_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);c=p/"config.json";c.write_text("{}")
            m=p/"manifest.json";m.write_text(json.dumps(dict(videos={"Alex":"a.mp4","Emma":"e.mp4"},turns=[dict(speaker="Alex",start=0,end=30)],total_frames=30,masks=["mask.npy"],subtitles=["en.srt","zh.srt"],audio="audio.wav")))
            with patch("musetalk_x15_pipeline.preflight") as pre:
                with self.assertRaises(ValueError):pipeline(c,m,p/"out")
                pre.assert_not_called()
            self.assertFalse((p/"out").exists())
if __name__=="__main__":unittest.main(verbosity=2)
