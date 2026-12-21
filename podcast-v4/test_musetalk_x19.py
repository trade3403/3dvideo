import unittest
from musetalk_x7_cli import low_memory_flags
class Tests(unittest.TestCase):
    def test_flags(self):
        self.assertEqual(low_memory_flags("--batch_size BATCH_SIZE --use_float16"),["--batch_size","1","--use_float16"])
    def test_unsupported(self):
        for helptext in ("","--batch_size BATCH_SIZE","--batch_size_extra --use_float16"):
            with self.assertRaises(ValueError):low_memory_flags(helptext)
if __name__=="__main__":unittest.main(verbosity=2)
