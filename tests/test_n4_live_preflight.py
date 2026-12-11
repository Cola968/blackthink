import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n4_live_preflight import checked_file, sha256, validate_loaded

class PreflightTests(unittest.TestCase):
    good=['info string EvalFile loaded: hidden 256','info string eval 42 (side to move, NNUE)']
    def test_nnue(self): validate_loaded(self.good,256)
    def test_missing_load(self):
        with self.assertRaises(ValueError): validate_loaded(self.good[1:],256)
    def test_fallback(self):
        with self.assertRaises(ValueError): validate_loaded([self.good[0],'info string eval 42 (side to move, classical)'],256)
    def test_hybrid_not_nnue(self):
        with self.assertRaises(ValueError): validate_loaded([self.good[0],'info string eval 42 (side to move, NNUE+classical)'],256)
    def test_wrong_width(self):
        with self.assertRaises(ValueError): validate_loaded(self.good,512)
    def test_rejection(self):
        with self.assertRaises(ValueError): validate_loaded(self.good+['info string EvalFile rejected, using classical evaluation: error'],256)
    def test_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'n.bnn'; p.write_bytes(b'a'); h=sha256(p)
            self.assertEqual(checked_file(p,h),p.resolve())
            p.write_bytes(b'b')
            with self.assertRaises(ValueError): checked_file(p,h)
            with self.assertRaises(ValueError): checked_file(p,'short')

if __name__=='__main__': unittest.main()
