"""GPU training overlap policy (leases/policy.json): default no overlap with selfplay/cpu_fixed; allowed up to max_cpu_units_with_gpu once justified."""
import json, os, sys, tempfile, unittest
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


class FairnessNoIdle(unittest.TestCase):
    def test_fairness_blocked_tc_ticket_does_not_block_others(self):
        import threading, time
        with tempfile.TemporaryDirectory() as d:
            L = Path(d) / 'leases'; (L / 'queue').mkdir(parents=True)
            now = time.time(); (L / 'state.json').write_text(json.dumps({'last_tc_release': now - 10, 'last_tc_grant': now - 100, 'other_demand_ts': now - 5}))
            res = {}
            th = threading.Thread(target=lambda: res.__setitem__('tc', nl.acquire(d, 'cpu_tc', cap=16, timeout=6, poll=0.1, owner='tc', pid=os.getpid() + 1 if False else None)))
            th.start(); time.sleep(1.0)
            t0 = time.time(); got = nl.acquire(d, 'selfplay', units=8, cap=16, timeout=4, poll=0.1, owner='sp', pid=12345 if False else None)
            self.assertTrue(got, 'selfplay must not wait behind a TC ticket that is held back by the fairness window')
            self.assertLess(time.time() - t0, 3)
            nl.release(d, 'selfplay'); th.join()
