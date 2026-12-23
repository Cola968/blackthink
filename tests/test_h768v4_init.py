#!/usr/bin/env python3
"""H768 v4 init: exact integer parity with the parent, gradient reaches the new units, paired units start identical.
Uses a synthetic H512 parent (no private weights)."""
import sys, unittest
from pathlib import Path
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import n7_h768v4_init as v4  # noqa: E402
import nnue_train as nt  # noqa: E402


def parent(seed=1):
    g = torch.Generator().manual_seed(seed)
    ft = torch.randn(6145, 512, generator=g) * 0.15; ft[-1] = 0
    w1 = (torch.randn(8, 1024, generator=g) * 0.2).clamp(-1.98, 1.98)
    return {'ft.weight': ft.clamp(-1.98, 1.98), 'b0': torch.randn(512, generator=g) * 0.1, 'w1': w1, 'b1': torch.randn(8, generator=g) * 0.1}


def batch(n=512, seed=2):
    g = torch.Generator().manual_seed(seed)
    f = [torch.randint(0, 6144, (n, 32), generator=g) for _ in range(2)]
    for x in f:
        x[:, 24:] = 6144
    return f[0], f[1], torch.randint(0, 8, (n,), generator=g)


def int_eval(s, f1, f2, bucket):
    ft = torch.round(s['ft.weight'].double() * 255).long(); b0 = torch.round(s['b0'].double() * 255).long()
    w1 = torch.round(s['w1'].double() * 64).long(); b1 = torch.round(s['b1'].double() * 255 * 255 * 64).long()
    a, b = (torch.clamp(ft[f].sum(1) + b0, 0, 255) for f in (f1, f2))
    c = torch.cat([a, b], 1)
    return torch.div(((c * c * w1[bucket]).sum(1) + b1[bucket]) * 400, 255 * 255 * 64, rounding_mode='trunc')


class V4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = parent(); cls.c = v4.widen(cls.p, 768); cls.b = batch()

    def test_exact_integer_parity_at_any_scale(self):
        want = int_eval(self.p, *self.b)
        self.assertGreater(int(want.abs().max()), 0)
        for s in (dict(), dict(input_scale=2.0, output_scale=4.0), dict(seed=9)):
            self.assertTrue(torch.equal(int_eval(v4.widen(self.p, 768, **s), *self.b), want), s)

    def test_new_units_on_parent_scale_and_within_limits(self):
        c, p = self.c, self.p
        new_w1 = torch.cat([c['w1'][:, 512:768], c['w1'][:, 768 + 512:]], 1)
        self.assertGreater(float(new_w1.abs().mean()), 0.5 * float(p['w1'].abs().mean()))
        self.assertTrue(bool((torch.round(new_w1 * 64) != 0).all()))
        self.assertLessEqual(float(c['ft.weight'].abs().max()), 1.98)
        self.assertEqual(float(c['ft.weight'][-1].abs().max()), 0.0)
        self.assertTrue(torch.equal(c['ft.weight'][:, 512::2], c['ft.weight'][:, 513::2]))

    def test_gradient_reaches_new_units_and_pairs_separate(self):
        net = nt.BTNet(768, 6, qat=True, arch=3, scheme=1); net.load_state_dict(self.c)
        opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=0)
        f1, f2, bucket = self.b
        target = torch.linspace(0, 1, len(bucket))
        for step in range(3):
            opt.zero_grad(); loss = ((torch.sigmoid(net(f1, f2, bucket)) - target) ** 2).mean(); loss.backward()
            if step == 0:
                self.assertGreater(float((net.ft.weight.grad[:, 512:].abs().sum(0) > 0).float().mean()), 0.99)
            opt.step(); net.clip_()
        diff = (net.ft.weight[:, 512::2] - net.ft.weight[:, 513::2]).abs().sum(0)
        self.assertGreater(float((diff > 0).float().mean()), 0.99)


if __name__ == '__main__':
    unittest.main()
