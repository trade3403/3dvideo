import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from musetalk_x3_dispatch import dispatch
class Tests(unittest.TestCase):
    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with patch("musetalk_x3_dispatch.plan",return_value=[dict(speaker="Alex",start_frame=0,end_frame=30)]),patch("musetalk_x3_dispatch.probe",return_value=(64,64,30,30)),patch("musetalk_x3_dispatch.subprocess.run"),patch("musetalk_x3_dispatch.extract"),patch("musetalk_x3_dispatch.run_worker") as worker:
                dispatch([],30,{"Alex":p/"a","Emma":p/"b"},p/"audio",["worker"],p/"out",worker_timeout=2100)
                self.assertEqual(worker.call_args.kwargs["timeout"],2100)
            for value in (0,3601,True,"2100"):
                with self.assertRaises(ValueError):dispatch([],30,{},None,[],p/"bad",worker_timeout=value)
if __name__=="__main__":unittest.main(verbosity=2)
