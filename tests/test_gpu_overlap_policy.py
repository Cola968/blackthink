"""GPU training overlap policy (leases/policy.json): default no overlap with selfplay/cpu_fixed; allowed up to max_cpu_units_with_gpu once justified."""
import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import n6_leases as nl

def mk(kind, units): return {'kind': kind, 'units': units, 'pid': 1}

class Overlap(unittest.TestCase):
    def test_default_denies(self):
        self.assertTrue(nl._conflict(mk('gpu_train', 2), mk('selfplay', 8), 16, {}))
        self.assertTrue(nl._conflict(mk('cpu_fixed', 5), mk('gpu_train', 2), 16, {}))
        self.assertFalse(nl._conflict(mk('gpu_train', 2), mk('export', 1), 16, {}))      # export unaffected
    def test_allowed_with_limit(self):
        pol = {'gpu_with_selfplay': True, 'gpu_with_fixed': False, 'max_cpu_units_with_gpu': 8}
        self.assertFalse(nl._conflict(mk('gpu_train', 2), mk('selfplay', 8), 16, pol))
        self.assertTrue(nl._conflict(mk('gpu_train', 2), mk('selfplay', 10), 16, pol))   # more units than justified
        self.assertTrue(nl._conflict(mk('gpu_train', 2), mk('cpu_fixed', 4), 16, pol))   # fixed not allowed
    def test_tc_always_exclusive(self):
        pol = {'gpu_with_selfplay': True, 'gpu_with_fixed': True, 'max_cpu_units_with_gpu': 99}
        self.assertTrue(nl._conflict(mk('gpu_train', 2), mk('cpu_tc', 16), 16, pol))
    def test_real_acquire(self):
        with tempfile.TemporaryDirectory() as d:
            a = nl.acquire(d, 'selfplay', units=8, cap=16, timeout=2, owner='t')
            self.assertTrue(a)
            self.assertIsNone(nl.acquire(d, 'gpu_train', cap=16, timeout=1, owner='t'))      # denied by default
            (Path(d) / 'leases' / 'policy.json').write_text(json.dumps({'gpu_with_selfplay': True, 'max_cpu_units_with_gpu': 8}))
            self.assertTrue(nl.acquire(d, 'gpu_train', cap=16, timeout=2, owner='t'))
            nl.release(d, 'gpu_train'); nl.release(d, 'selfplay')
if __name__ == '__main__': unittest.main()
