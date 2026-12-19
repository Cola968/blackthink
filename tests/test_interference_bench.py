"""Tests for tools/n6_interference_bench.py: statistics on SYNTHETIC numbers, UCI driver against a fake engine, refusal logic. No real engine, no training, no GPU.
Run: python tests/test_interference_bench.py"""
import json, os, random, subprocess, sys, tempfile, unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
os.environ['N6_LEASE_CAP'] = '4'
import n6_interference_bench as ib
import n6_leases as nl

FAKE = r'''
import sys
for ln in sys.stdin:
    c = ln.strip()
    if c == 'uci': print('id name fake'); print('uciok')
    elif c == 'isready': print('readyok')
    elif c.startswith('go'):
        print('info depth 3 nodes 1000 nps 900000 time 1'); print('info depth 9 nodes 3000 nps 1000000 time 3'); print('bestmove e2e4')
    elif c == 'quit': break
    sys.stdout.flush()
'''


def blocks(rng, mu_idle, mu_gpu, sd, n_pairs=4, n=24, valid=True):
    out = []
    for i in range(2 * n_pairs + 1):
        cond = 'idle' if i % 2 == 0 else 'gpu'; mu = mu_idle if cond == 'idle' else mu_gpu
        out.append({'cond': cond, 'valid': valid, 'nps': [rng.gauss(mu, sd) for _ in range(n)], 'nodes_per_s': [rng.gauss(mu / 2, sd / 2) for _ in range(n)]})
    return out


class Stats(unittest.TestCase):
    def test_describe(self):
        d = ib.describe([1, 2, 3, 4]); self.assertEqual((d['n'], d['mean'], d['median']), (4, 2.5, 2.5)); self.assertAlmostEqual(d['sd'], 1.2909944, 5)
        self.assertEqual(ib.describe([])['n'], 0); self.assertEqual(ib.describe([5])['sd'], 0.0)

    def test_rel_loss_exact(self):
        r = ib.rel_loss([[1000.0] * 10] * 3, [[985.0] * 10] * 3, 'median', 500); self.assertAlmostEqual(r['loss_pct'], 1.5); self.assertAlmostEqual(r['lo_pct'], 1.5); self.assertAlmostEqual(r['hi_pct'], 1.5)
        r = ib.rel_loss([[1000.0] * 10] * 3, [[1010.0] * 10] * 3); self.assertAlmostEqual(r['loss_pct'], -1.0)  # speed-up = negative loss
        self.assertIsNone(ib.rel_loss([], [[1.0]])['loss_pct'])

    def test_verdict_boundaries(self):
        mk = lambda m: ib.rel_loss([[1000.0] * 10] * 3, [[1000.0 - 10 * m] * 10] * 3, 'median', 200)
        self.assertTrue(ib.verdict(mk(1.99), 2, 4, 'TC')['overlap_allowed']); self.assertFalse(ib.verdict(mk(2.0), 2, 4, 'TC')['overlap_allowed'])
        self.assertTrue(ib.verdict(mk(4.9), 5, 5, 'fixed')['overlap_allowed']); self.assertFalse(ib.verdict(mk(5.0), 5, 5, 'fixed')['overlap_allowed'])
        self.assertIsNone(ib.verdict({'loss_pct': None}, 2, 4, 'TC')['overlap_allowed'])

    def test_ci_upper_bound_decides_even_when_median_is_fine(self):
        base = [[1000.0] * 20 for _ in range(3)]; test = [[1000.0] * 20, [1000.0] * 20, [900.0] * 20]  # one slow block of three: median loss 0, but the interval is wide
        r = ib.rel_loss(base, test, 'median', 4000); self.assertEqual(r['loss_pct'], 0.0); self.assertGreater(r['hi_pct'], 4.0)
        self.assertFalse(ib.verdict(r, 2, 4, 'TC')['overlap_allowed'])

    def test_synthetic_no_loss_small_loss_big_loss(self):
        rng = random.Random(7)
        a0 = ib.analyse(blocks(rng, 1e6, 1e6, 1.5e4), 1500); self.assertTrue(a0['verdict']['tc']['overlap_allowed']); self.assertTrue(a0['verdict']['fixed']['overlap_allowed'])
        self.assertLess(abs(a0['loss']['tc_median']['loss_pct']), 1.0); self.assertLess(a0['loss']['tc_median']['lo_pct'], a0['loss']['tc_median']['hi_pct'])
        a1 = ib.analyse(blocks(rng, 1e6, 0.99e6, 1.5e4), 1500); self.assertTrue(a1['verdict']['tc']['overlap_allowed']); self.assertAlmostEqual(a1['loss']['tc_median']['loss_pct'], 1.0, delta=0.8)
        a3 = ib.analyse(blocks(rng, 1e6, 0.97e6, 1.5e4), 1500); self.assertFalse(a3['verdict']['tc']['overlap_allowed']); self.assertTrue(a3['verdict']['fixed']['overlap_allowed'])  # 3 %: TC no, fixed yes
        a8 = ib.analyse(blocks(rng, 1e6, 0.92e6, 1.5e4), 1500); self.assertFalse(a8['verdict']['tc']['overlap_allowed']); self.assertFalse(a8['verdict']['fixed']['overlap_allowed'])

    def test_invalid_block_or_too_few_blocks_is_inconclusive(self):
        rng = random.Random(3); b = blocks(rng, 1e6, 1e6, 1e4); b[3]['valid'] = False
        r = ib.analyse(b, 300); self.assertIsNone(r['verdict']['tc']['overlap_allowed']); self.assertIn('INCONCLUSIVE', r['verdict']['tc']['text']); self.assertEqual(r['invalid_blocks'], [3])
        r = ib.analyse(blocks(rng, 1e6, 1e6, 1e4, n_pairs=1), 300); self.assertIsNone(r['verdict']['fixed']['overlap_allowed'])

    def test_markdown_renders(self):
        rng = random.Random(5); bl = blocks(rng, 1e6, 0.995e6, 1e4)
        for b in bl: b['sampler'] = {'cpu_mean': 55.0, 'gpu_mean': 70.0 if b['cond'] == 'gpu' else 1.0, 'power_mean': 120.0, 'temp_max': 61}
        res = {'started': 'x', 'args': {'engine': 'e.exe', 'net': 'n.bnn', 'movetime': 3000, 'fixed_nodes': 25000, 'fixed_reps': 3, 'pack': 'p', 'steps': 10, 'engine_priority': 'below'},
               'blocks': bl, 'analysis': ib.analyse(bl, 300), 'engine_sha256': 'ab' * 32}
        md = ib.markdown(res); self.assertIn('Verdict', md); self.assertIn('GPU training (G)', md); self.assertIn('median NPS loss < 2 %', md)
        json.dumps(res['analysis'])


class Driver(unittest.TestCase):
    def test_fens_are_well_formed(self):
        self.assertEqual(len(ib.FENS), 12)
        for f in ib.FENS:
            p = f.split(); self.assertEqual(len(p), 6, f); rows = p[0].split('/'); self.assertEqual(len(rows), 8, f)
            for r in rows: self.assertEqual(sum(int(c) if c.isdigit() else 1 for c in r), 8, f)
            self.assertEqual(p[0].count('K'), 1); self.assertEqual(p[0].count('k'), 1)

    def test_parse_info_uses_last_line(self):
        self.assertEqual(ib.parse_info(['info depth 1 nodes 10 nps 5 time 2', 'info depth 2 nodes 100 nps 500 time 200', 'bestmove a2a3']), {'nps': 500, 'nodes': 100, 'time_ms': 200})
        self.assertEqual(ib.parse_info(['info nodes 2000 time 4'])['nps'], 500000); self.assertIsNone(ib.parse_info(['bestmove a2a3'])['nps'])

    def test_search_phase_with_fake_engine(self):
        d = tempfile.mkdtemp(prefix='ib_'); f = Path(d) / 'fake_uci.py'; f.write_text(FAKE)
        es = [ib.Engine([sys.executable, str(f)], None, 16, 'normal') for _ in range(4)]
        try:
            tr = ib.search_phase(es, 'go movetime 3000', 1, 20); fr = ib.search_phase(es, 'go nodes 25000', 2, 20)
        finally: [e.close() for e in es]
        self.assertEqual(len(tr), 4 * 12); self.assertEqual(len(fr), 4 * 12 * 2); self.assertTrue(all(r['nps'] == 1000000 for r in tr)); self.assertTrue(all(r['nodes'] == 3000 and r['wall_s'] > 0 for r in fr))
        self.assertEqual(sorted({r['worker'] for r in tr}), [0, 1, 2, 3])


class Refusal(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(prefix='ibr_'); self.holders = []
    def tearDown(self): [h.kill() for h in self.holders]
    def sleeper(self): p = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(60)']); self.holders.append(p); return p

    def test_free_root_passes_and_creates_nothing(self):
        self.assertEqual(ib.preconditions(self.d), []); self.assertFalse((Path(self.d) / 'leases').exists())
        self.assertEqual(ib.main(['--root', self.d, '--check-only']), 0)
        self.assertEqual(ib.main(['--root', self.d, '--engine', 'x', '--net', 'y', '--pack', 'z']), 4)  # no GPU approval flag: nothing started

    def test_live_lease_ctl9_and_child_each_refuse(self):
        h = self.sleeper(); nl.acquire(self.d, 'cpu_fixed', units=1, pid=h.pid, owner='queue4', cap=4)
        r = ib.preconditions(self.d); self.assertTrue(any('cpu_fixed' in x and str(h.pid) in x for x in r), r); self.assertEqual(ib.main(['--root', self.d, '--check-only']), 3)
        nl.release(self.d, 'cpu_fixed', h.pid); self.assertEqual(ib.preconditions(self.d), [])
        (Path(self.d) / 'ctl9').mkdir(); (Path(self.d) / 'ctl9' / 'RUNNING').write_text(str(h.pid)); self.assertTrue(any('ctl9' in x for x in ib.preconditions(self.d)))
        (Path(self.d) / 'ctl9' / 'RUNNING').unlink(); (Path(self.d) / 'auto').mkdir(); (Path(self.d) / 'auto' / 'state.json').write_text(json.dumps({'child': {'pid': h.pid, 'stage': 'train-x'}}))
        self.assertTrue(any('orchestrator child' in x for x in ib.preconditions(self.d)))
        h.kill(); h.wait(); self.assertEqual(ib.preconditions(self.d), [])  # dead pids do not block


if __name__ == '__main__': unittest.main(verbosity=1)
