#!/usr/bin/env python3
"""Set the game result to unknown for rows of games ended only by a claimable draw (threefold-next, 50claim). usage: mask_claims.py IN.btd POOL_DIR OUT.btd
POOL_DIR/g<i>/stats/<game>.json belongs to game_index i*25000+game. Checks the mapping against mate and draw results first. RESEARCH_ONLY."""
import json, sys
from pathlib import Path
import numpy as np
src, root, out = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
d = np.fromfile(src, np.uint8).reshape(-1, 32).copy(); game = d[:, 28:32].copy().view('<u4').reshape(-1); wdl = d[:, 26]
over = {}
for g in np.unique(game):
    over[g] = json.loads((root / f'g{g // 25000}/stats/{g % 25000:09d}.json').read_text()).get('native_over')
why = np.array([over[g] or '' for g in game])
assert (wdl[why == 'checkmate'] != 1).all() and (wdl[np.isin(why, ['threefold-next', '50claim', 'insufficient', 'stalemate'])] == 1).all(), 'game_index does not match the stats files'
claim = np.isin(why, ['threefold-next', '50claim']); d[claim, 26] = 255; d.tofile(out)
print(f'masked {claim.mean():.3f} of {len(d)} rows; games checked {len(over)}')
