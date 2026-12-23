#!/usr/bin/env python3
"""tools/n7_overfit.py: the learning rate is scaled once per plateau step, not again on every epoch inside the noise band."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from n7_overfit import OverfitMonitor, replay  # noqa: E402


class T(unittest.TestCase):
    def test_scaled_only_when_stale_count_grows(self):
        m = OverfitMonitor(lr_patience=1, min_delta=0.001)
        m.update(1, 1.0); m.update(2, 1.01)
        self.assertEqual(m.lr_scale, 0.5)
        for e in (3, 4, 5):          # not better, not worse than the best by more than the band
            m.update(e, 1.0005)
        self.assertEqual(m.lr_scale, 0.5)
        m.update(6, 1.01)
        self.assertEqual(m.lr_scale, 0.25)

    def test_replay_counts_a_repeated_epoch_once(self):
        rows = [dict(epoch=1, val_loss=1.0, step=10), dict(epoch=2, val_loss=1.1, step=20), dict(epoch=2, val_loss=1.1, step=20),
                dict(epoch=3, val_loss=2.0, step=30), dict(step=5, train_loss=1.0)]
        m = OverfitMonitor(patience=2)
        replay(m, rows, 20)
        self.assertEqual((m.stale, len(m.history)), (1, 2))


if __name__ == '__main__':
    unittest.main()
