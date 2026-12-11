import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import n4_opening_probe as p

class Probe(unittest.TestCase):
    def test_complete_prefixes(self):
        c=p.cases(); self.assertEqual(len(c),14)
        for i,k in enumerate(c):
            self.assertEqual(k['history'],p.HYPER[:2*i+1]); self.assertEqual(k['played'],p.HYPER[2*i+1])
    def test_gap_and_independent_search_calls(self):
        e=Mock(); e.search.side_effect=[{'fen':'same','bestmove':'e7e5','score_type':'cp','score':32},{'fen':'same','bestmove':'c7c5','score_type':'cp','score':-5}]
        c=p.cases()[0]; r=p.compare(e,c,1000); self.assertEqual(r['screening_gap_cp'],37)
        self.assertEqual(e.search.call_args_list[0].args, (c['history'],1000)); self.assertEqual(e.search.call_args_list[1].args,(c['history'],1000,'c7c5'))
    def test_same_move_not_gap(self):
        e=Mock(); e.search.side_effect=[{'fen':'same','bestmove':'c7c5','score_type':'cp','score':32},{'fen':'same','bestmove':'c7c5','score_type':'cp','score':-5}]
        self.assertIsNone(p.compare(e,p.cases()[0],1000)['screening_gap_cp'])
    def test_mate_not_cp(self):
        e=Mock(); e.search.side_effect=[{'fen':'same','bestmove':'e7e5','score_type':'mate','score':3},{'fen':'same','bestmove':'c7c5','score_type':'cp','score':-5}]
        self.assertIsNone(p.compare(e,p.cases()[0],1000)['screening_gap_cp'])
    def test_mismatch_refused(self):
        e=Mock(); e.search.side_effect=[{'fen':'one'},{'fen':'two'}]
        with self.assertRaises(ValueError): p.compare(e,p.cases()[0],1000)

if __name__=='__main__': unittest.main()
