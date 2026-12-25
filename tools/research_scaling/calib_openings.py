#!/usr/bin/env python3
"""Fresh balanced openings for an external match: 8 random plies, kept if a short search of ENGINE says |score| <= 60 cp,
and if the start position is not in the books used so far, not in the committed holdouts and not in the training pool.
usage: calib_openings.py ENGINE HOLDOUT_DIR COUNT OUT.txt POOL_GLOB [SEED]"""
import glob, random, sys
from pathlib import Path
import chess, chess.engine
import numpy as np
T = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(T))
import data_audit, holdout_manifest as hm, nnue_pack  # noqa: E402,E401

engine, holdout, count, out, pool = sys.argv[1], sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
used = set()
for book in (T / 'openings').glob('*.txt'):
    for line in book.read_text().splitlines():
        if line.strip() and not line.startswith('#'):
            b = chess.Board()
            for m in line.split():
                b.push_uci(m)
            used.add(b.epd())

rng = random.Random(int(sys.argv[6]) if len(sys.argv) > 6 else 2026122451)
candidates, seen = [], set()
with chess.engine.SimpleEngine.popen_uci(engine) as e:
    while len(candidates) < count * 3 // 2:
        b, moves = chess.Board(), []
        for _ in range(8):
            if not b.legal_moves.count():   # random line ended the game early
                break
            m = rng.choice(sorted(b.legal_moves, key=chess.Move.uci))
            moves.append(m.uci()); b.push(m)
        if b.is_game_over() or b.epd() in used or b.epd() in seen:
            continue
        seen.add(b.epd())
        score = e.analyse(b, chess.engine.Limit(nodes=20000))['score'].relative.score(mate_score=10000)
        if abs(score) <= 60:
            candidates.append((' '.join(moves), b.copy()))

rec = np.frombuffer(b''.join(nnue_pack.pack_board(b, 0, 1, 0) for _, b in candidates), np.uint8).reshape(-1, 32)
keys = data_audit.canon(rec)
bad = hm.excluded_mask(rec, hm.load(holdout, 'AB'))
for f in sorted(glob.glob(pool)):
    bad |= np.isin(keys, data_audit.canon(np.fromfile(f, np.uint8).reshape(-1, 32)))
fresh = [line for (line, _), x in zip(candidates, bad) if not x]
if len(fresh) < count:
    raise SystemExit(f'only {len(fresh)} fresh openings')
out.write_text('\n'.join(fresh[:count]) + '\n')
print(f'{count} openings written; {int(bad.sum())} of {len(candidates)} candidates dropped for overlap')
