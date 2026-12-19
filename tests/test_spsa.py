import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import n6_spsa as S

NAMES = ['RFPMargin', 'LMRBase']

def run(out, iters, seed=7, noise=0.05):
    return S.main(['rfp,lmr'.replace('rfp,lmr', ','.join(NAMES)), '--out', str(out), '--iters', str(iters), '--A', '10', '--seed', str(seed), '--dry-run', '--noise', str(noise)])

class T(unittest.TestCase):
    def test_resume_equal(self):
        with tempfile.TemporaryDirectory() as d:
            a = run(Path(d) / 'a', 10)
            b = Path(d) / 'b'
            S.main([','.join(NAMES), '--out', str(b), '--iters', '5', '--A', '10', '--seed', '7', '--dry-run'])
            # simulate kill: state reloaded from disk only; continue to 10 iterations
            r = S.main([','.join(NAMES), '--out', str(b), '--iters', '10', '--A', '10', '--seed', '7', '--dry-run'])
            self.assertEqual(a['hist'], r['hist'])
            self.assertEqual(len(r['hist']), 10)

    def test_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            st = run(Path(d), 60, noise=0.3)
            for h in st['hist']:
                for n in NAMES:
                    p = S.PARAMS[n]
                    for v in (h['theta'][n], h['plus'][n], h['minus'][n]):
                        self.assertTrue(p['min'] <= v <= p['max'])
                    self.assertIsInstance(h['plus'][n], int)

    def test_convergence(self):
        with tempfile.TemporaryDirectory() as d:
            st = run(Path(d), 300, noise=0.05)
            res = S.result(st)
            for n in NAMES:
                p = S.PARAMS[n]; opt = p['default'] + 0.15 * (p['max'] - p['min'])
                self.assertLess(abs(res[n] - opt), abs(p['default'] - opt) * 0.5, (n, res[n], opt))

    def test_stop_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'STOP').write_text('')
            st = run(Path(d), 10)
            self.assertEqual(st['k'], 0)

if __name__ == '__main__':
    unittest.main()
