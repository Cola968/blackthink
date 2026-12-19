"""Pilot overlap policy (owner order 2026-12-19): validity, day window, <=8 units, no three-way combination, TC exclusive, automatic revert."""
import datetime as dt, json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import n6_leases as nl

POL = {'gpu_with_selfplay': True, 'gpu_with_fixed': True, 'max_cpu_units_with_gpu': 8, 'pilot': {'valid_until': '2026-12-20 18:30', 'day_start': '09:00', 'day_end': '21:40', 'no_three_way': True}}


class FakeDT(dt.datetime):
    _now = None
    @classmethod
    def now(cls, tz=None): return cls._now


def at(s, f):
    FakeDT._now = dt.datetime.strptime(s, '%Y-%m-%d %H:%M')
    with mock.patch('datetime.datetime', FakeDT): return f()


class T(unittest.TestCase):
    def pol(self, when):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'leases').mkdir(); (Path(d) / 'leases' / 'policy.json').write_text(json.dumps(POL)); return at(when, lambda: nl._policy(Path(d) / 'leases'))
    def test_day_active(self):
        p = self.pol('2026-12-19 19:00'); self.assertTrue(p['gpu_with_selfplay'] and p['gpu_with_fixed'] and p['max_cpu_units_with_gpu'] == 8)
    def test_night_not_inherited(self):
        for t in ('2026-12-19 22:30', '2026-12-20 03:00', '2026-12-20 08:59'): self.assertFalse(self.pol(t)['gpu_with_selfplay'], t)
    def test_expiry_24h(self):
        self.assertFalse(self.pol('2026-12-20 18:31')['gpu_with_fixed'])
    def test_units_and_tc(self):
        mk = lambda k, u: {'kind': k, 'units': u, 'pid': 1}
        self.assertFalse(nl._conflict(mk('gpu_train', 2), mk('selfplay', 8), 16, POL)); self.assertTrue(nl._conflict(mk('gpu_train', 2), mk('selfplay', 12), 16, POL))
        self.assertFalse(nl._conflict(mk('gpu_train', 2), mk('cpu_fixed', 8), 16, POL)); self.assertTrue(nl._conflict(mk('gpu_train', 2), mk('cpu_fixed', 9), 16, POL))
        self.assertTrue(nl._conflict(mk('gpu_train', 2), mk('cpu_tc', 16), 16, POL))
    def test_three_way_blocked_and_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            L = Path(d) / 'leases'; L.mkdir(); (L / 'policy.json').write_text(json.dumps(POL))
            def f():
                self.assertTrue(nl.acquire(d, 'gpu_train', cap=16, timeout=2, owner='km'))
                self.assertTrue(nl.acquire(d, 'selfplay', units=8, cap=16, timeout=2, owner='orch'))
                self.assertIsNone(nl.acquire(d, 'cpu_fixed', units=4, cap=16, timeout=1, owner='codex'))     # third member refused
                nl.release(d, 'selfplay'); self.assertTrue(nl.acquire(d, 'cpu_fixed', units=4, cap=16, timeout=2, owner='codex'))  # pair is fine
                nl.release(d, 'cpu_fixed'); nl.release(d, 'gpu_train')
            at('2026-12-19 19:00', f)
    def test_revert_file_restores_deny(self):
        with tempfile.TemporaryDirectory() as d:
            L = Path(d) / 'leases'; L.mkdir(); (L / 'policy.json').write_text(json.dumps({'gpu_with_selfplay': False, 'gpu_with_fixed': False, 'max_cpu_units_with_gpu': 0}))
            self.assertFalse(at('2026-12-19 19:00', lambda: nl._policy(L))['gpu_with_selfplay'])
if __name__ == '__main__': unittest.main()
