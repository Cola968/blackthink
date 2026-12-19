"""Tests for tools/n6_leases.py. Temp dirs only. Run: python -m unittest tests.test_leases (or python tests/test_leases.py)."""
import os, sys, json, time, tempfile, subprocess, unittest, multiprocessing as mp
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import n6_leases as nl

CAP = 4


def _race(args):  # critical-section counter via lease: detects overlap of cpu_tc holders
    R, i = args
    l = nl.acquire(R, 'cpu_tc', cap=CAP, poll=0.02, fair_s=0, timeout=40)
    if not l: return ('timeout', i)
    f = Path(R) / 'crit.txt'
    try:
        fd = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY)  # fails if another holder is inside
    except FileExistsError:
        nl.release(R, 'cpu_tc'); return ('OVERLAP', i)
    time.sleep(0.05); os.close(fd); os.unlink(f); nl.release(R, 'cpu_tc'); return ('ok', i)


def _hold_and_die(R):  # acquire then crash without releasing
    nl.acquire(R, 'cpu_tc', cap=CAP); os._exit(0)


def _order(args):
    R, kind, i, delay = args
    time.sleep(delay); l = nl.acquire(R, kind, cap=CAP, poll=0.02, fair_s=0, timeout=30)
    t = time.time(); time.sleep(0.05); nl.release(R, kind); return (i, t)


class T(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(prefix='leases_')

    def test_race_six_processes(self):
        t0 = time.time()
        with mp.Pool(6) as p: res = p.map(_race, [(self.d, i) for i in range(6)])
        self.assertEqual([r[0] for r in res], ['ok'] * 6, res); print('race 6 procs: %.1fs' % (time.time() - t0))

    def test_no_overwrite_and_capacity(self):
        a = nl.acquire(self.d, 'cpu_tc', cap=CAP); self.assertTrue(a)
        # foreign lease file for a live pid must raise, not be overwritten
        pp = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(20)'])
        try:
            nl.release(self.d, 'cpu_tc')
            f = nl.acquire(self.d, 'cpu_tc', cap=CAP, pid=pp.pid); self.assertTrue(f)
            self.assertIsNone(nl.acquire(self.d, 'gpu_train', cap=CAP, timeout=0.3, poll=0.05))  # tc excludes gpu_train
            self.assertTrue(nl.acquire(self.d, 'light', cap=CAP))  # light never blocked
            self.assertEqual(nl.ctl_running(self.d), pp.pid)
            self.assertIsNone(nl.acquire(self.d, 'cpu_tc', cap=CAP, timeout=0.3, poll=0.05))  # second TC waits, never overwrites
            self.assertEqual(json.loads((Path(self.d) / 'leases' / f'cpu_tc.{pp.pid}.json').read_text())['pid'], pp.pid)
        finally: pp.kill(); pp.wait()

    def test_stale_reaping_and_crash_recovery(self):
        p = mp.Process(target=_hold_and_die, args=(self.d,)); p.start(); p.join()
        self.assertTrue(list((Path(self.d) / 'leases').glob('cpu_tc.*.json')))  # left behind by the crash
        self.assertIsNone(nl.ctl_running(self.d))  # dead holder is not reported
        t0 = time.time(); l = nl.acquire(self.d, 'gpu_train', cap=CAP, timeout=5, poll=0.05, fair_s=0)  # crash recovery: acquire reaps and proceeds
        self.assertTrue(l); self.assertFalse(list((Path(self.d) / 'leases').glob('cpu_tc.*.json')))
        nl.release(self.d, 'gpu_train'); print('crash recovery: %.2fs' % (time.time() - t0))

    def test_heartbeat_stale(self):
        l = nl.acquire(self.d, 'cpu_fixed', units=2, cap=CAP, hb_ttl=1)
        p = Path(self.d) / 'leases' / f'cpu_fixed.{os.getpid()}.json'; d = json.loads(p.read_text()); d['hb'] -= 5; p.write_text(json.dumps(d))
        self.assertIn(f'lease cpu_fixed.{os.getpid()}', nl.reap(self.d))

    def test_fixed_coexists_with_gpu_train(self):
        self.assertTrue(nl.acquire(self.d, 'gpu_train', cap=CAP, pid=os.getpid()))
        self.assertIsNone(nl.acquire(self.d, 'cpu_fixed', units=2, cap=CAP, timeout=0.3, poll=0.05))  # default policy: no GPU/CPU-fixed overlap until the benchmark justified it
        (Path(self.d) / 'leases' / 'policy.json').write_text(json.dumps({'gpu_with_fixed': True, 'max_cpu_units_with_gpu': 2}))
        self.assertTrue(nl.acquire(self.d, 'cpu_fixed', units=2, cap=CAP, timeout=1, poll=0.05))  # 2+2 <= 4 and allowed by policy
        self.assertIsNone(nl.acquire(self.d, 'selfplay', units=2, cap=CAP, timeout=0.3, poll=0.05))  # 6 > 4

    def test_fifo_fairness(self):  # holder blocks; waiters queue as tc(first), gpu_train, tc: grants must follow arrival order
        h = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(30)']); nl.acquire(self.d, 'cpu_tc', cap=CAP, pid=h.pid)
        try:
            with mp.Pool(3) as p:
                r = p.map_async(_order, [(self.d, 'cpu_tc', 0, 0.0), (self.d, 'gpu_train', 1, 0.3), (self.d, 'cpu_tc', 2, 0.6)])
                time.sleep(1.2); nl.release(self.d, 'cpu_tc', h.pid); res = r.get(40)
            order = [i for i, t in sorted(res, key=lambda x: x[1])]; self.assertEqual(order, [0, 1, 2])
        finally: h.kill(); h.wait()

    def test_tc_fairness_window(self):  # after a TC release, other queued work gets fair_s before the next TC
        a = nl.acquire(self.d, 'cpu_tc', cap=CAP, fair_s=3); self.assertTrue(a)
        nl.acquire(self.d, 'light', cap=CAP)  # light must not count as demand
        L = Path(self.d) / 'leases'; st = json.loads((L / 'state.json').read_text()) if (L / 'state.json').exists() else {}
        self.assertEqual(st.get('other_demand_ts', 0), 0)
        # other work registers demand (ticket queued behind TC, then granted after release)
        res = []
        import threading
        th = threading.Thread(target=lambda: res.append(nl.acquire(self.d, 'gpu_train', cap=CAP, timeout=10, poll=0.05, fair_s=3))); th.start(); time.sleep(0.3)
        nl.release(self.d, 'cpu_tc'); th.join(); self.assertTrue(res[0])
        t0 = time.time(); got = nl.acquire(self.d, 'cpu_tc', cap=CAP, timeout=0.6, poll=0.05, fair_s=3)  # gpu_train still held -> None anyway
        self.assertIsNone(got); nl.release(self.d, 'gpu_train')
        got = nl.acquire(self.d, 'cpu_tc', cap=CAP, timeout=0.5, poll=0.05, fair_s=3); self.assertIsNone(got)  # within window and demand seen -> blocked
        got = nl.acquire(self.d, 'cpu_tc', cap=CAP, timeout=6, poll=0.1, fair_s=3); self.assertTrue(got); self.assertGreaterEqual(time.time() - t0, 2.0)

    def test_cli_status_run(self):
        r = subprocess.run([sys.executable, str(Path(nl.__file__)), '--root', self.d, 'run', 'light', '--', sys.executable, '-c', 'print(1)'], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([sys.executable, str(Path(nl.__file__)), '--root', self.d, 'status'], capture_output=True, text=True, timeout=30); json.loads(r.stdout)


if __name__ == '__main__': unittest.main()


