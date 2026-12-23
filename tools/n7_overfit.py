#!/usr/bin/env python3
"""Overfitting detection for trainings (owner 2026-12-22). One update per epoch with the validation loss.
- best epoch: any improvement (the trainer keeps best.pt), independent of the noise band;
- a change counts only beyond a noise band: rel. min_delta (default 0.1 %) - on the 1.26 M validation positions one standard error of a
  paired difference was about 0.05 % (positions of one game are not independent, so the true noise is somewhat larger);
- warning after `warn` consecutive epochs without a real improvement and worse than the best by more than the band;
- early stop after `patience` such epochs (0 = never stop);
- optional learning-rate factor after `lr_patience` such epochs (0 = off).
Selection rule for comparisons: always report BEST (lowest validation loss) and FINAL, the same rule for every architecture."""

class OverfitMonitor:
    def __init__(s, patience=0, warn=3, min_delta=0.001, lr_patience=0, lr_factor=0.5):
        s.patience, s.warn, s.min_delta, s.lr_patience, s.factor = patience, warn, min_delta, lr_patience, lr_factor
        s.best = s.ref = float('inf'); s.best_epoch = 0; s.stale = 0; s.lr_scale = 1.0; s.history = []
    def update(s, epoch, val, train=None):
        improved = val < s.best
        before = s.stale
        if improved: s.best, s.best_epoch = val, epoch
        if val < s.ref * (1 - s.min_delta): s.ref, s.stale = val, 0          # a real improvement
        elif val > s.best * (1 + s.min_delta): s.stale += 1                   # really worse than the best
        msg = []
        if s.warn and s.stale >= s.warn: msg.append(f'overfitting warning: {s.stale} epochs without improvement, val {val:.6f} is {100 * (val / s.best - 1):+.2f} % above the best (epoch {s.best_epoch})')
        if s.lr_patience and s.stale > before and s.stale % s.lr_patience == 0: s.lr_scale *= s.factor; msg.append(f'learning rate scaled to {s.lr_scale:g}')
        stop = bool(s.patience and s.stale >= s.patience)
        if stop: msg.append(f'early stop: patience {s.patience} reached, best epoch {s.best_epoch}')
        r = dict(epoch=epoch, val=val, train=train, best=s.best, best_epoch=s.best_epoch, improved=improved, stale=s.stale, lr_scale=s.lr_scale, stop=stop, messages=msg)
        s.history.append(r); return r

def replay(monitor, records, step):
    """Rebuild the monitor of a resumed run from metrics records up to `step`. One value per epoch: a run killed between
    logging and checkpointing writes the same epoch twice, and only the later value belongs to the continued run."""
    by_epoch = {r['epoch']: r['val_loss'] for r in records if 'val_loss' in r and r['step'] <= step}
    for epoch in sorted(by_epoch):
        monitor.update(epoch, by_epoch[epoch])
