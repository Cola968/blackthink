"""Near-duplicate and per-game cap filtering (inside one game only)."""
import numpy as np

from . import records


def near_duplicate_filter(a, run_id, min_changed_squares=5, window=8):
    """Greedy in game order: keep a row if it differs on at least `min_changed_squares` squares from each of the last
    `window` KEPT rows of the same game with the same side to move."""
    b = records.boards(a)
    stm = a[:, 27]
    keep = np.zeros(len(a), dtype=bool)
    recent = []
    current = None
    for i in range(len(a)):
        if run_id[i] != current:
            current, recent = run_id[i], []
        if all(stm[i] != stm[j] or np.count_nonzero(b[i] != b[j]) >= min_changed_squares for j in recent):
            keep[i] = True
            recent.append(i)
            del recent[:-window]
    return keep


def cap_per_game(keep, run_id, cap):
    """At most `cap` of the kept rows per game, evenly spaced over the kept rows."""
    out = np.zeros(len(keep), dtype=bool)
    idx = np.flatnonzero(keep)
    if not len(idx):
        return out
    _, first, count = np.unique(run_id[idx], return_index=True, return_counts=True)
    for f, c in zip(first, count):
        if c <= cap:
            out[idx[f:f + c]] = True
        else:
            out[idx[f + (np.arange(cap) * c) // cap]] = True
    return out
