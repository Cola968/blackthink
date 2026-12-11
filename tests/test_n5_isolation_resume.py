import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from n5_isolation_resume import parse_args, fingerprint, load_resume, save_checkpoint


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.out = self.root / 'out.json'
        self.engine = self.root / 'engine.exe'
        self.n4 = self.root / 'N4.bnn'
        self.b1 = self.root / 'B1.bnn'
        self.a3 = self.root / 'A3.bnn'
        self.script = self.root / 'isolate.py'
        for p in (self.engine, self.n4, self.b1, self.a3, self.script):
            p.write_bytes(p.name.encode())
        self.nets = {'N4': self.n4, 'B1': self.b1}
        self.cands = [{'game': 'abc', 'ply': 10, 'fen': 'fixture', 'played': 'a2a3', 'build': 'old'}]
        self.budgets = (100000, 1000000, 5000000)

    def identity(self, nets=None, gap=150, deep=False):
        return fingerprint(self.engine, nets or self.nets, b'input', self.cands,
                           self.budgets, gap, deep, self.script)

    def row(self):
        return dict(self.cands[0], matrix={n: {str(b): {'gap': 0} for b in self.budgets} for n in self.nets})

    def test_flag_values_do_not_become_a3_path(self):
        a = parse_args(['in', 'out', 'engine', 'n4', 'b1', '--gap', '200', '--limit', '4', '--games', 'abc,def'])
        self.assertIsNone(a.net_a3)
        self.assertEqual((a.gap, a.limit, a.games), (200, 4, {'abc', 'def'}))

    def test_new_path_and_identical_resume(self):
        ident = self.identity()
        self.assertEqual(load_resume(self.out, ident, self.cands), {})
        save_checkpoint(self.out, ident, [self.row()])
        self.assertEqual(load_resume(self.out, ident, self.cands), {('abc', 10): self.row()})

    def test_legacy_checkpoint_is_not_reused_or_overwritten(self):
        self.out.write_text(json.dumps({'candidates': [self.row()]}))
        old = self.out.read_bytes()
        with self.assertRaises(ValueError):
            load_resume(self.out, self.identity(), self.cands)
        self.assertEqual(self.out.read_bytes(), old)

    def test_adding_a3_requires_new_output(self):
        save_checkpoint(self.out, self.identity(), [self.row()])
        with self.assertRaises(ValueError):
            load_resume(self.out, self.identity({**self.nets, 'A3': self.a3}), self.cands)

    def test_same_path_changed_net_is_detected(self):
        save_checkpoint(self.out, self.identity(), [self.row()])
        self.b1.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            load_resume(self.out, self.identity(), self.cands)

    def test_changed_threshold_or_deep_mode_is_detected(self):
        save_checkpoint(self.out, self.identity(), [self.row()])
        for ident in (self.identity(gap=200), self.identity(deep=True)):
            with self.assertRaises(ValueError):
                load_resume(self.out, ident, self.cands)

    def test_missing_budget_rejected(self):
        row = self.row()
        del row['matrix']['B1']['5000000']
        save_checkpoint(self.out, self.identity(), [row])
        with self.assertRaises(ValueError):
            load_resume(self.out, self.identity(), self.cands)

    def test_wrong_position_rejected(self):
        save_checkpoint(self.out, self.identity(), [dict(self.row(), fen='other')])
        with self.assertRaises(ValueError):
            load_resume(self.out, self.identity(), self.cands)


if __name__ == '__main__':
    unittest.main()
