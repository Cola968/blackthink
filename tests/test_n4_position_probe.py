import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from n4_position_probe import known_gate

class QualityGate(unittest.TestCase):
    def setUp(self):
        self.row = {'id':'mate', 'expected':{'budget':4000000,'bestmove':'f2e1','kind':'mate','score':16}, 'probes':[]}
    def test_not_run_not_pass(self):
        self.assertEqual(known_gate(self.row)['status'],'NOT_RUN')
    def test_restricted_is_not_evidence(self):
        self.row['probes'] = [{**self.row['expected'], 'restricted':'f2e1'}]
        self.assertEqual(known_gate(self.row)['status'],'NOT_RUN')
    def test_mate_is_not_cp(self):
        self.row['probes'] = [{**self.row['expected'], 'restricted':None,'kind':'cp'}]
        self.assertEqual(known_gate(self.row)['status'],'FAIL')
    def test_correct_mate(self):
        self.row['probes'] = [{**self.row['expected'],'restricted':None}]
        self.assertEqual(known_gate(self.row)['status'],'PASS')
    def test_wrong_budget_is_not_pass(self):
        self.row['probes'] = [{**self.row['expected'],'restricted':None,'budget':1000000}]
        self.assertEqual(known_gate(self.row)['status'],'NOT_RUN')

if __name__ == '__main__': unittest.main()
