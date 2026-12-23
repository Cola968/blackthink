#!/usr/bin/env python3
"""Teacher-quality arm: search the SAME positions again with more nodes (classical teacher, one thread, hash cleared per position).
usage: relabel.py ENGINE EXPORT OUT_DIR --rows N --nodes N [--workers 4]   -> OUT_DIR/part-*.btd and old.btd (same rows, original labels)
Rows whose new search returns a mate score are dropped from both files, so that the two stay aligned. Resumable per part."""
import argparse, json, random, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import chess
import chess.engine
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_pack  # noqa: E402

PART = 5000


def work(job):
    engine, rows, nodes, out, part = job
    new, old = out / f'part-{part:05d}.btd', out / f'old-{part:05d}.btd'
    if new.exists() and old.exists():
        return
    e = chess.engine.SimpleEngine.popen_uci(engine)
    e.configure({'Hash': 8})
    a, b = [], []
    for r in rows:
        board = chess.Board(r['fen'])
        # a new game id per position: python-chess then sends ucinewgame, which clears the hash
        score = e.analyse(board, chess.engine.Limit(nodes=nodes), game=object()).get('score')
        cp = None if score is None else score.pov(board.turn).score()
        if cp is None:
            continue
        wdl = nnue_pack.wdl_of(r['result_stm'])
        a.append(nnue_pack.pack_board(board, max(-32000, min(32000, cp)), wdl, r['game_index']))
        b.append(nnue_pack.pack_board(board, r['score_cp'], wdl, r['game_index']))
    e.quit()
    old.write_bytes(b''.join(b))
    new.with_suffix('.tmp').write_bytes(b''.join(a))
    new.with_suffix('.tmp').rename(new)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('engine'); p.add_argument('export', type=Path); p.add_argument('out', type=Path)
    p.add_argument('--rows', type=int, required=True); p.add_argument('--nodes', type=int, required=True)
    p.add_argument('--workers', type=int, default=4); p.add_argument('--seed', type=int, default=1)
    a = p.parse_args()
    rows = [r for f in sorted(a.export.glob('*.jsonl')) for r in map(json.loads, f.open()) if r.get('score_cp') is not None]
    random.Random(a.seed).shuffle(rows)
    rows = rows[:a.rows]
    a.out.mkdir(parents=True, exist_ok=True)
    jobs = [(a.engine, rows[i:i + PART], a.nodes, a.out, i // PART) for i in range(0, len(rows), PART)]
    with ProcessPoolExecutor(a.workers) as pool:
        for n, _ in enumerate(pool.map(work, jobs), 1):
            print(f'part {n}/{len(jobs)}', flush=True)


if __name__ == '__main__':
    main()
