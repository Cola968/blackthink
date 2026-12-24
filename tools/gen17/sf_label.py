#!/usr/bin/env python3
"""Relabel BTDATA1 rows with an external UCI teacher (Stockfish 19, unmodified official binary, one thread). Resumable per part.
usage: sf_label.py ENGINE ROWS.btd OUT_DIR --nodes 5000 --parts 0:50 [--workers 1]
One part = 20,000 consecutive rows. OUT_DIR/part-NNNNN.npy: int16 columns cp, win, draw, loss (per mille, side to move), mate, flags
(1 best move is a capture or promotion, 2 side to move in check, 4 no score). Labels are raw; the target scale is applied later.
BTDATA1 stores no castling rights: they are assumed where king and rook stand on their home squares. RESEARCH_ONLY."""
import argparse, os, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import chess
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_pack  # noqa: E402
PART = 20000


def board_of(rec):
    r = nnue_pack.unpack_record(rec); b = chess.Board(None); b.set_piece_map(r['pieces']); b.turn = r['stm'] == 0
    b.castling_rights = chess.BB_CORNERS; b.castling_rights = b.clean_castling_rights()
    return b


def work(job):
    engine, rows, out, nodes, part = job
    f = out / f'part-{part:05d}.npy'
    if f.exists(): return part, 0, 0.0
    t = time.time(); os.nice(0)
    d = np.fromfile(rows, np.uint8, PART * 32, offset=part * PART * 32).reshape(-1, 32)
    e = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def w(s): e.stdin.write(s + '\n')
    for s in ('setoption name Threads value 1', 'setoption name Hash value 4', 'setoption name UCI_ShowWDL value true', 'ucinewgame', 'isready'): w(s)
    while 'readyok' not in e.stdout.readline(): pass
    res = np.zeros((len(d), 6), np.int16)
    for i, rec in enumerate(d):
        b = board_of(rec.tobytes()); w('position fen ' + b.fen()); w(f'go nodes {nodes}'); last = None
        while True:
            line = e.stdout.readline()
            if not line: raise RuntimeError('teacher died')
            if line.startswith('bestmove'): break
            if ' score ' in line and ' bound' not in line and 'lowerbound' not in line and 'upperbound' not in line: last = line.split()
        flags = 2 if b.is_check() else 0
        mv = line.split()[1]
        if mv in ('(none)', '0000') or last is None: res[i, 5] = flags | 4; continue
        m = chess.Move.from_uci(mv); flags |= 1 if b.is_capture(m) or m.promotion else 0
        k = last.index('score'); mate = 0
        if last[k + 1] == 'mate': mate = int(last[k + 2]); cp = 32000 if mate > 0 else -32000
        else: cp = max(-31000, min(31000, int(last[k + 2])))
        j = last.index('wdl') if 'wdl' in last else None
        res[i] = (cp, *(map(int, last[j + 1:j + 4]) if j else (0, 0, 0)), mate, flags)
    w('quit'); e.wait()
    tmp = f.with_suffix('.tmp.npy'); np.save(tmp, res); tmp.rename(f)
    return part, len(d), time.time() - t


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('engine'); p.add_argument('rows', type=Path); p.add_argument('out', type=Path); p.add_argument('--nodes', type=int, default=5000)
    p.add_argument('--parts', default='0:50'); p.add_argument('--workers', type=int, default=1); a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True); lo, hi = map(int, a.parts.split(':')); hi = min(hi, -(-a.rows.stat().st_size // (PART * 32)))
    with ProcessPoolExecutor(a.workers) as pool:
        for part, n, s in pool.map(work, [(a.engine, a.rows, a.out, a.nodes, k) for k in range(lo, hi)]):
            print(time.strftime('%T', time.gmtime()), f'part {part} rows {n} {s:.0f}s', flush=True)


if __name__ == '__main__': main()
