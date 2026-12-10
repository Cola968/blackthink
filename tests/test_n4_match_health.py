import json
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from n4_match_health import inspect
import sprt

def record(idx=0, penta=2, points=None, **kw):
    return {'idx': idx, 'penta': penta, 'game_points': [1, 0] if points is None else points,
            'forfeits': [], 'adjudication': 'actual-threefold-100-halfmoves-v1', 'nodes': 12000, **kw}

def raw(*recs):
    return '\n'.join(map(json.dumps, recs)).encode()

class MatchHealth(unittest.TestCase):
    def test_equal_pairs_uncertain(self):
        r = inspect(raw(*(record(i) for i in range(40))))
        self.assertEqual(r['penta'], [0,0,40,0,0])
        lo, hi = r['fixed_horizon_95pct_hoeffding_elo']
        self.assertLess(lo, -150)
        self.assertGreater(hi, 150)
        self.assertFalse(r['errors'])
        self.assertFalse(r['approx_pairs_for_80pct_power_two_sided_5pct'])

    def test_saturated(self):
        r = inspect(raw(record(0, 4, [1,1]), record(1, 4, [1,1])))
        self.assertEqual(r['elo'], '+inf')
        self.assertEqual(r['fixed_horizon_95pct_hoeffding_elo'][1], '+inf')

    def test_bad_rows(self):
        for x in (record(-1), record(True), record(penta=2.0), record(penta=1),
                  record(points=[True,0]), record(points=[1,.25]), record(forfeits=['unknown'])):
            self.assertTrue(inspect(raw(x))['errors'])
        self.assertTrue(inspect(raw(record(), record()))['errors'])
        self.assertTrue(inspect(raw(record(), record(1, nodes=100)))['errors'])
        self.assertTrue(inspect(raw(record(10)), expected_pairs=3)['errors'])
        self.assertTrue(inspect(b'{') ['errors'])

    def test_order_and_gap(self):
        self.assertEqual(inspect(raw(record(1),record(0)))['contiguous_pairs'], 2)
        r = inspect(raw(record(0),record(2)))
        self.assertEqual(r['contiguous_pairs'], 1)
        self.assertTrue(r['warnings'])

    def test_technical_forfeit_retained(self):
        r = inspect(raw(record(forfeits=['candidate'])))
        self.assertEqual(r['forfeits'], 1)
        self.assertTrue(r['warnings'])

    def test_runner_reporting_not_llr(self):
        s = sprt.Stats(0, 20, .05, .05)
        s.penta[2] = 40
        point, lo, hi = s.elo_ci()
        self.assertEqual(point, 0)
        self.assertLess(lo, -150)
        self.assertGreater(hi, 150)
        self.assertEqual(s.llr(), 0)
        self.assertIn('fixed-horizon-bound', s.line())
        s.penta = [0,0,0,0,40]
        self.assertEqual(s.elo_ci()[0], math.inf)
        self.assertEqual(s.llr(), 0)

if __name__ == '__main__':
    unittest.main()
