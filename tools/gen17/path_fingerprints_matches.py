#!/usr/bin/env python3
"""Digest-only fingerprints (bt-canon-1) of the GEN17 night matches: screen matches (PGN inside sprt state files), Gen13 calibration and
MAX-B time test. usage: path_fingerprints_matches.py SCRATCHPAD OUT_DIR . No positions are written. RESEARCH_ONLY."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import holdout_manifest as hm  # noqa: E402
S, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); sets = {}
def texts(files):
    for f in files:
        if f.suffix == '.pgn':
            yield f.read_text()
        else:
            yield '\n\n'.join(g for line in f.read_text().splitlines() for g in json.loads(line).get('pgn', []))
for name, files in (('gen17-screen-games', sorted((S / 'gen17/e/match').glob('*.jsonl'))), ('gen13-calibration-games', sorted((S / 'calib/match-gen13').glob('*.pgn'))), ('maxb-games', [S / 'gen17/elite/maxb.pgn'])):
    acc, seen = hm.Acc(), set()
    for t in texts(files):
        hm.add_pgn(acc, t, seen)
    items = sorted(acc.pos); b = [hm.fen_board(*s.split()) for s in items]
    d = np.unique(hm.canon_digests(np.stack([x[0] for x in b]), np.array([x[1] for x in b], np.uint8))).astype('<u8')
    (out / f'{name}.u64').write_bytes(d.tobytes()); sets[f'{name}.u64'] = dict(canonical_positions=len(d), games=len(acc.games), files=len(files), sha256=hashlib.sha256(d.tobytes()).hexdigest())
    print(name, sets[f'{name}.u64'], flush=True)
(out / 'manifest.json').write_text(json.dumps(dict(version=hm.VERSION, digest='first 8 bytes of SHA-256(canonical key25), little-endian u64, sorted ascending', coverage='PARTIAL: matches of this session only; local holdouts missing', sets=sets), indent=1) + '\n')
