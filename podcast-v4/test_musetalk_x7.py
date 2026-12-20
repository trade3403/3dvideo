import tempfile, unittest, subprocess
from pathlib import Path
from musetalk_x7_cli import infer
from musetalk_x2_worker import probe

class Tests(unittest.TestCase):
    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/"scripts").mkdir();(p/"whisper").mkdir()
            for n in ("unet","config","audio.wav"):(p/n).write_bytes(b"fixture")
            v=p/"input.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=64x64:r=30","-frames:v","30","-c:v","libx264",str(v)],check=True)
            worker=p/"scripts/inference.py"
            worker.write_text("import argparse,json,shutil,pathlib\np=argparse.ArgumentParser()\nfor n in ('inference_config','result_dir','unet_model_path','unet_config','whisper_dir','version','fps'):p.add_argument('--'+n,required=True)\na=p.parse_args()\nassert a.version=='v15' and a.fps=='30'\nj=json.loads(pathlib.Path(a.inference_config).read_text())\nshutil.copyfile(j['task_0']['video_path'],pathlib.Path(a.result_dir)/'result.mp4')\n")
            args=(p,v,p/"audio.wav",p/"out.mp4",p/"unet",p/"config",p/"whisper")
            infer(*args)
            self.assertEqual(probe(p/"out.mp4"),probe(v))
            with self.assertRaises(ValueError):infer(*args)
            worker.write_text("raise SystemExit(2)")
            with self.assertRaises(subprocess.CalledProcessError):infer(p,v,p/"audio.wav",p/"failed.mp4",p/"unet",p/"config",p/"whisper")
            self.assertFalse((p/"failed.mp4").exists())

if __name__=="__main__":unittest.main(verbosity=2)
