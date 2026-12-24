#!/usr/bin/env python3
"""Teacher pilot: the SAME positions labelled by several teachers, so that the nets differ only in the labels. RESEARCH_ONLY.
  teacher_pilot.py label EXPORT OUT NAME ENGINE NODES [OPT=VAL ...]      -> OUT/NAME.npy (side-to-move cp; resumable)
  teacher_pilot.py build EXPORT OUT REF [NAME ...]                       -> OUT/NAME.btd, scores rescaled to REF, scale.json
Scale: one factor per teacher, fitted so that sigmoid(a*cp) predicts the game result; labels are multiplied by a/a_REF.
Positions with a mate score from any teacher are dropped from all. External-engine labels must stay in their own OUT."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import chess, chess.engine
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_pack  # noqa: E402

PART, NONE = 5000, -32768


def rows_of(export):
    return [r for f in sorted(Path(export).glob('*.jsonl')) for r in map(json.loads, f.open()) if r.get('score_cp') is not None]


def work(job):
    engine, opts, nodes, fens, part = job
    if part.exists():
        return
    e = chess.engine.SimpleEngine.popen_uci(engine)
    e.configure(dict(opts, Hash=8))
    out = np.full(len(fens), NONE, np.int32)
    for i, fen in enumerate(fens):
        board = chess.Board(fen)
        score = e.analyse(board, chess.engine.Limit(nodes=nodes), game=object()).get('score')
        cp = None if score is None else score.pov(board.turn).score()
        if cp is not None:
            out[i] = max(-32000, min(32000, cp))
    e.quit()
    np.save(part.with_suffix('.tmp.npy'), out)
    part.with_suffix('.tmp.npy').rename(part)


def fit(cp, y):
    lo, hi = 1e-5, 0.1
    for _ in range(60):
        a = (lo + hi) / 2
        grad = np.sum((1 / (1 + np.exp(-np.clip(a * cp, -40, 40))) - y) * cp)
        lo, hi = (lo, a) if grad > 0 else (a, hi)
    return a


def main():
    mode, export, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    rows = rows_of(export)
    if mode == 'label':
        name, engine, nodes = sys.argv[4], sys.argv[5], int(sys.argv[6])
        opts = dict(o.split('=', 1) for o in sys.argv[7:])
        parts = out / f'{name}.parts'; parts.mkdir(exist_ok=True)
        jobs = [(engine, opts, nodes, [r['fen'] for r in rows[i:i + PART]], parts / f'{i // PART:05d}.npy') for i in range(0, len(rows), PART)]
        with ProcessPoolExecutor(4) as pool:
            list(pool.map(work, jobs))
        np.save(out / f'{name}.npy', np.concatenate([np.load(j[4]) for j in jobs]))
        return
    ref, names = sys.argv[4], sys.argv[5:]
    scores = {'cls2k': np.array([r['score_cp'] for r in rows], np.int32)}
    scores.update({n: np.load(out / f'{n}.npy') for n in names})
    keep = np.all([s != NONE for s in scores.values()], axis=0) & np.array([r['result_stm'] is not None for r in rows])
    y = np.array([r['result_stm'] if r['result_stm'] is not None else 0.5 for r in rows])[keep]
    quiet = np.all([np.abs(s[keep]) < 2000 for s in scores.values()], axis=0)
    a = {n: fit(s[keep][quiet].astype(float), y[quiet]) for n, s in scores.items()}
    report = dict(rows=int(keep.sum()), dropped=int((~keep).sum()), teachers={})
    idx = np.flatnonzero(keep)
    boards = [chess.Board(rows[i]['fen']) for i in idx]
    for n, s in scores.items():
        factor = a[n] / a[ref]
        cp = np.clip(np.rint(s[keep] * factor), -32000, 32000).astype(int)
        (out / f'{n}.btd').write_bytes(b''.join(nnue_pack.pack_board(b, int(c), nnue_pack.wdl_of(rows[i]['result_stm']), rows[i]['game_index']) for b, c, i in zip(boards, cp, idx)))
        p = 1 / (1 + np.exp(-np.clip(a[n] * s[keep], -40, 40)))
        report['teachers'][n] = dict(a=a[n], factor=factor, result_mse=float(np.mean((p - y) ** 2)),
                                     corr_with_cls2k=float(np.corrcoef(s[keep][quiet], scores['cls2k'][keep][quiet])[0, 1]))
    bad = [n for n, t in report['teachers'].items() if t['corr_with_cls2k'] < 0.3]
    (out / 'scale.json').write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    if bad:
        raise SystemExit(f'perspective or parsing suspicious for {bad}')


if __name__ == '__main__':
    main()
