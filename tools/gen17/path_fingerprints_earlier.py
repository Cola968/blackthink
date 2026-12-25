#!/usr/bin/env python3
"""Digest-only fingerprints (bt-canon-1) of the earlier matches of this session that no earlier list covered, plus a game count
reconciliation (games in the files against distinct (start, moves) paths) for all match sets. usage: ... SCRATCHPAD OUT_DIR"""
import hashlib, io, json, sys
from pathlib import Path
import chess.pgn
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import holdout_manifest as hm  # noqa: E402
S, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
def texts(f):
    if f.suffix == '.pgn':
        return f.read_text()
    return '\n\n'.join(g for line in f.read_text().splitlines() if '"pgn"' in line for g in json.loads(line).get('pgn', []))
def count(files):
    n, seen = 0, set()
    for f in files:
        s = io.StringIO(texts(f))
        while (g := chess.pgn.read_game(s)) is not None:
            n += 1; seen.add((g.headers.get('FEN', hm.START), ' '.join(m.uci() for m in g.mainline_moves())))
    return n, len(seen)
earlier = sorted(f for d in ('scale/w/match', 'exp/match', 'smoke/w/match', 'smoke-champ/out', 'smoke-champ/out2') for f in (S / d).glob('*.jsonl'))
done = out / 'earlier-session-games.u64'
if done.exists():   # written by an earlier run of this script; hashing millions of paths again is not needed
    d = np.fromfile(done, '<u8'); assert (np.diff(d.astype(np.uint64)) > 0).all()
else:
    acc, seen = hm.Acc(), set()
    for f in earlier:
        hm.add_pgn(acc, texts(f), seen)
    items = sorted(acc.pos); b = [hm.fen_board(*s.split()) for s in items]
    d = np.unique(hm.canon_digests(np.stack([x[0] for x in b]), np.array([x[1] for x in b], np.uint8))).astype('<u8'); d.tofile(done)
rec = {'earlier-session-games.u64': dict(canonical_positions=len(d), sha256=hashlib.sha256(d.tobytes()).hexdigest(), files=len(earlier))}
for name, files in (('earlier-session-games', earlier), ('gen17-screen-games', sorted((S / 'gen17/e/match').glob('*.jsonl'))), ('maxb-games', [S / 'gen17/elite/maxb.pgn'])):
    n, u = count(files); rec.setdefault(name + '.u64', {}).update(games_in_files=n, distinct_paths=u, identical_repeats=n - u, files_counted=len(files)); print(name, rec[name + '.u64'], flush=True)
old = S / 'wt-nnue/docs/holdout'
allf = [old / '20261224-paths/union.u64'] + sorted((old / '20261225-paths').glob('*.u64'))
parts = [np.fromfile(f, '<u8') for f in allf if f.name != 'union-all.u64']
night = np.unique(np.concatenate([np.fromfile(old / f'20261225-paths/{n}.u64', '<u8') for n in ('gen17-screen-games', 'gen13-calibration-games', 'maxb-games')]))
u = np.unique(np.concatenate(parts + [d])); u.astype('<u8').tofile(out / 'union-all.u64')
rec['union-all.u64'] = dict(canonical_positions=len(u), sha256=hashlib.sha256(u.astype('<u8').tobytes()).hexdigest(), of=[str(f.relative_to(old)) for f in allf if f.name != 'union-all.u64'] + ['earlier-session-games.u64'])
rec['check-night-union-of-three'] = len(night)
(out / 'manifest-earlier.json').write_text(json.dumps(dict(version=hm.VERSION, coverage='PARTIAL: matches of this cloud session; matches on the owner PC and Ram runs not included', sets=rec), indent=1) + '\n')
print('night union of three', len(night), 'union-all', len(u))
