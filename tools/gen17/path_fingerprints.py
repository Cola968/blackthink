#!/usr/bin/env python3
"""Digest-only fingerprints (schema bt-canon-1) of current test games, frozen test opening books and the frozen validation rows.
usage: path_fingerprints.py SCRATCHPAD OUT_DIR . No positions or FENs are written. RESEARCH_ONLY."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import holdout_manifest as hm  # noqa: E402
S, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); T = Path(__file__).resolve().parents[1]
def digests(acc):
    items = sorted(acc.pos); b = [hm.fen_board(*s.split()) for s in items]
    return np.unique(hm.canon_digests(np.stack([x[0] for x in b]), np.array([x[1] for x in b], np.uint8)))
sets, stats = {}, {}
def put(name, d, **info):
    (out / f'{name}.u64').write_bytes(d.astype('<u8').tobytes()); sets[f'{name}.u64'] = dict(canonical_positions=len(d), sha256=hashlib.sha256(d.astype('<u8').tobytes()).hexdigest(), **info)
for name, pgns in (('external-games', sorted((S / 'calib/match').glob('*.pgn'))), ('n7a-gen13-games', [S / 'night2/match/n7a-vs-gen13-tc.pgn'])):
    acc, seen = hm.Acc(), set()
    for f in pgns:
        hm.add_pgn(acc, f.read_text(), seen)
    put(name, digests(acc), games=len(acc.games), files=len(pgns))
for name, books in (('test-openings', [T / 'openings/balanced_8ply.txt', T / 'openings/balanced_8ply_confirm.txt', S / 'calib/openings.txt']),):
    acc = hm.Acc()
    for f in books:
        for line in f.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith('#'): continue
            fen, tail = hm.START, line
            if '|' in line: fen, tail = (x.strip() for x in line.split('|', 1))
            if '/' in line.split()[0]: fen, tail = line, ''
            hm.add_line(acc, fen, tail.split(), True)
    put(name, digests(acc), books=[f.name for f in books])
rows = np.memmap(S / 'gen17/rows/val.btd', np.uint8, 'r').reshape(-1, 32)[np.load(S / 'gen17/elite/val-idx.npy')]
b, stm = hm.record_boards(np.array(rows)); put('claude-devval', np.unique(hm.canon_digests(b, stm)), rows=len(rows))
allu = np.unique(np.concatenate([np.frombuffer((out / n).read_bytes(), '<u8') for n in sets])); put('union', allu)
(out / 'manifest.json').write_text(json.dumps(dict(version=hm.VERSION, digest='first 8 bytes of SHA-256(canonical key25), little-endian u64, sorted ascending', coverage='PARTIAL: opening lines and recorded PGNs only; node-limited pilot matches kept no move lists (their openings are in test-openings); external stage still growing', sets=sets), indent=1) + '\n')
print(json.dumps(sets, indent=1))
