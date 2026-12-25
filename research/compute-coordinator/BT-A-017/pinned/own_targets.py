#!/usr/bin/env python3
"""Own-teacher labels -> BTDATA1 with the score replaced (game result, side to move and pieces unchanged). usage: own_targets.py ROWS.btd LABEL_DIR OUT.btd [--index FILE.npy]
Uses all finished parts (contiguous from 0). Rows with a mate score or without a score are dropped. Clip +-2000 cp. RESEARCH_ONLY."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
p = argparse.ArgumentParser(description=__doc__); p.add_argument('rows'); p.add_argument('labels', type=Path); p.add_argument('out', type=Path); p.add_argument('--index'); p.add_argument('--quiet', action='store_true', help='also drop rows whose best move is a capture/promotion or that are in check'); a = p.parse_args()
parts = sorted(a.labels.glob('part-?????.npy')); assert parts and [int(f.stem[5:]) for f in parts] == list(range(len(parts)))
lab = np.concatenate([np.load(f) for f in parts]); d = np.memmap(a.rows, np.uint8, 'r').reshape(-1, 32)
d = np.array(d[np.load(a.index)[:len(lab)]] if a.index else d[:len(lab)]); ok = (lab[:, 4] == 0) & (lab[:, 5] & 4 == 0)
if a.quiet: ok &= (lab[:, 5] & 3 == 0)
old = d[:, 24:26].copy().view('<i2').reshape(-1); d[:, 24:26] = np.clip(lab[:, 0], -2000, 2000).astype('<i2').reshape(-1, 1).view(np.uint8); d[ok].tofile(a.out)
n = np.unpackbits(d[ok, :8], axis=1).sum(1); new = np.clip(lab[ok, 0], -2000, 2000).astype(float)
info = dict(rows=int(ok.sum()), dropped_mate_or_none=int((~ok).sum()), black_to_move=float((d[ok, 27] == 1).mean()), phase_pieces={'25-32': float((n >= 25).mean()), '13-24': float(((n >= 13) & (n < 25)).mean()), '2-12': float((n < 13).mean())},
            decided_over_500cp=float((abs(new) > 500).mean()), balanced_under_100cp=float((abs(new) < 100).mean()), corr_with_old_2k_classical=float(np.corrcoef(new, np.clip(old[ok], -2000, 2000))[0, 1]),
            wdl_known=float((d[ok, 26] != 255).mean()), sha256=hashlib.sha256(d[ok].tobytes()).hexdigest())
a.out.with_suffix('.json').write_text(json.dumps(info, indent=1)); print(info)
if a.out.name == 'b20.btd':   # copy without results from claim-ended games, for the result-weight arm
    import subprocess, sys
    subprocess.run([sys.executable, str(Path(__file__).parent / 'mask_claims.py'), str(a.out), str(Path(a.rows).parents[2] / 'scale'), str(a.out.with_name('b20w.btd'))], check=True)
