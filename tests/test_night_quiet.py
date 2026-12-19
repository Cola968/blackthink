import datetime as dt, json, os, sys, tempfile, unittest, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import n6_night_quiet as nq

D = lambda s: dt.datetime.strptime(s, '%Y-%m-%d %H:%M')
CFG = dict(nq.DEFAULT_CFG)


def samp(cpu=20, util=50, temp=50, power=40, fan=20): return {'cpu': cpu, 'gpu_util': util, 'temp': temp, 'power': power, 'fan': fan}


class T(unittest.TestCase):
    def test_window(self):
        self.assertFalse(nq.profile_active(D('2026-12-19 21:59'), CFG))
        self.assertTrue(nq.profile_active(D('2026-12-19 22:00'), CFG))
        self.assertTrue(nq.profile_active(D('2026-12-20 08:59'), CFG))
        self.assertFalse(nq.profile_active(D('2026-12-20 09:00'), CFG))   # automatic return to normal mode
        self.assertFalse(nq.profile_active(D('2026-12-20 23:00'), CFG))   # approval is for tonight only
        self.assertFalse(nq.profile_active(D('2026-12-19 23:00'), dict(CFG, fallback=True)))
        self.assertTrue(nq.profile_active(D('2026-12-19 17:00'), CFG, force_until=D('2026-12-19 17:30')))
        self.assertFalse(nq.profile_active(D('2026-12-19 17:31'), CFG, force_until=D('2026-12-19 17:30')))

    def test_mask(self):
        self.assertEqual(nq.mask_of([4, 5, 6, 7, 8, 9]), 0x3F0)
        self.assertEqual(len(CFG['cpus']) / 16, 0.375)  # hard CPU cap 37.5 % <= 40 %

    def test_quiet_no_action(self):
        h = collections.deque([samp()] * 12); st = {'cpus': [4, 5, 6, 7, 8, 9], 'duty': 0.35}
        self.assertEqual(nq.decide(h, CFG, st), [])

    def test_cpu_shrinks_then_fallback(self):
        st = {'cpus': [4, 5, 6, 7, 8, 9], 'duty': 0.35}; h = collections.deque([samp(cpu=55)] * 8)
        a = nq.decide(h, CFG, st); self.assertEqual(a[0][0], 'cpu_shrink'); self.assertEqual(st['cpus'], [4, 5, 6, 7])
        h.extend([samp(cpu=55)] * 8); a = nq.decide(h, CFG, st); self.assertEqual(a[0][0], 'fallback')

    def test_gpu_duty_down_then_fallback(self):
        st = {'cpus': [4, 5, 6, 7, 8, 9], 'duty': 0.35}
        for _ in range(20):
            h = collections.deque([samp(temp=70)] * 8); a = nq.decide(h, CFG, st)
            if a and a[0][0] == 'fallback': break
        self.assertEqual(a[0][0], 'fallback'); self.assertAlmostEqual(st['duty'], nq.MIN_DUTY, places=2)

    def test_fan_rising(self):
        st = {'cpus': [4, 5, 6, 7, 8, 9], 'duty': 0.35}; h = collections.deque([samp(fan=20)] * 4 + [samp(fan=30)] * 4 + [samp(fan=40)] * 4)
        a = nq.decide(h, CFG, st); self.assertEqual(a[0][0], 'duty_down')

    def test_idle_gpu_not_flagged(self):
        st = {'cpus': [4, 5, 6, 7, 8, 9], 'duty': 0.35}; h = collections.deque([samp(util=3, temp=80, fan=80)] * 10)
        self.assertEqual(nq.decide(h, CFG, st), [])  # limits only count while the GPU works

    def test_process_tree_and_affinity(self):
        import subprocess
        p = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(20)'])
        try:
            self.assertIn(p.pid, nq.descendants(os.getpid()))
            full = nq.get_affinity(p.pid)[0]; self.assertTrue(nq.set_affinity(p.pid, 0x30)); self.assertEqual(nq.get_affinity(p.pid)[0], 0x30)
            nq.set_affinity(p.pid, full)
        finally: p.kill()


class Orch(unittest.TestCase):
    def test_night_hold(self):
        import n6_gen2_auto as g
        with tempfile.TemporaryDirectory() as d:
            A = Path(d); o = g.Auto.__new__(g.Auto); o.A = A
            self.assertIsNone(o.night_hold('sprt-stc-x', 'cpu_tc', D('2026-12-19 23:00')))   # no profile configured: nothing changes
            (A / 'night_quiet.json').write_text(json.dumps(CFG))
            self.assertIsNone(o.night_hold('sprt-stc-x', 'cpu_tc', D('2026-12-19 20:00')))
            self.assertIsNotNone(o.night_hold('sprt-stc-x', 'cpu_tc', D('2026-12-19 21:45')))  # last 20 min before 22:00
            self.assertIsNone(o.night_hold('train-x', 'gpu_train', D('2026-12-19 21:45')))
            (A / 'NIGHT_QUIET').write_text(json.dumps({'gpu_training': True}))
            self.assertIsNotNone(o.night_hold('sprt-stc-x', 'cpu_tc', D('2026-12-20 03:00')))
            self.assertIsNone(o.night_hold('train-x', 'gpu_train', D('2026-12-20 03:00')))
            self.assertIsNone(o.night_hold('sprt-fixed-x', 'cpu_fixed', D('2026-12-20 03:00')))
            self.assertIsNone(o.night_hold('selfplay-13', 'selfplay', D('2026-12-20 03:00')))
            (A / 'NIGHT_QUIET').write_text(json.dumps({'gpu_training': False}))
            self.assertIsNotNone(o.night_hold('train-x', 'gpu_train', D('2026-12-20 03:00')))
            self.assertIsNone(o.night_hold('trainpack', 'light', D('2026-12-20 03:00')))
            self.assertIsNone(o.night_hold('sprt-stc-x', 'cpu_tc', D('2026-12-20 09:01')))  # validity over


if __name__ == '__main__': unittest.main()
