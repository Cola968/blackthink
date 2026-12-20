#!/usr/bin/env python3
"""Reproducible independent position analysis of the calibration games (Stockfish = DIAGNOSTIC reference only, never a training source).
collect: for every position of the selected games (before each move, plus the final one) run Stockfish with a FIXED NODE budget (same for every position, Threads=1, Hash 64, ucinewgame before each search => deterministic),
store score (side-to-move POV; cp or mate), WDL, best move. One search per position; move quality of ply n = eval(position n) - (-eval(position n+1)) is computed in `analyze` (same budget for best and played move).
usage: n6_blunder_audit.py collect --src <state dir>... --out <dir> [--nodes 1000000] [--workers 2] [--select pilot|all|SPEC,...]
SPEC = <engine>:<round>.<game>  e.g. princhess-0.19.0:128.1 (Round tag of the PGN)."""
import argparse, hashlib, io, json, os, re, subprocess, sys, threading, queue, time
from pathlib import Path
import chess, chess.pgn
SF = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\stockfish\stockfish\stockfish-windows-x86-64-universal.exe')
SF_SHA = '45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0'
class SFE:
    def __init__(s, nodes, hash_mb=64):
        s.p = subprocess.Popen([str(SF)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1, creationflags=0x08000000 | 0x4000); s.nodes = nodes
        s.w('uci'); s.until('uciok'); s.w(f'setoption name Hash value {hash_mb}'); s.w('setoption name Threads value 1'); s.w('setoption name UCI_ShowWDL value true'); s.w('isready'); s.until('readyok')
    def w(s, x): s.p.stdin.write(x + '\n'); s.p.stdin.flush()
    def until(s, tag):
        out = []
        for l in s.p.stdout:
            out.append(l)
            if l.startswith(tag): break
        return out
    def eval(s, fen, nodes=None):
        s.w('ucinewgame'); s.w('isready'); s.until('readyok'); s.w('position fen ' + fen); s.w(f'go nodes {nodes or s.nodes}'); out = s.until('bestmove'); last = None
        for l in out:
            if l.startswith('info') and ' score ' in l and ' pv ' in l: last = l
        m = re.search(r'score (cp|mate) (-?\d+)', last); wd = re.search(r'wdl (\d+) (\d+) (\d+)', last); d = re.search(r'depth (\d+)', last); n = re.search(r' nodes (\d+)', last)
        return {'kind': m.group(1), 'val': int(m.group(2)), 'wdl': [int(x) for x in wd.groups()] if wd else None, 'depth': int(d.group(1)), 'nodes': int(n.group(1)), 'best': out[-1].split()[1]}
    def close(s):
        try: s.w('quit'); s.p.wait(5)
        except Exception: s.p.kill()
def games(srcs):
    for d in srcs:
        for st in sorted(Path(d).glob('*.state.jsonl')):
            eng = st.name.split('.state')[0]
            for line in st.read_text().splitlines():
                r = json.loads(line)
                for g in r['pgn']:
                    rd = re.search(r'Round "([^"]*)"', g).group(1); yield eng, rd, r['idx'], g
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['collect']); ap.add_argument('--src', nargs='+', required=True); ap.add_argument('--out', required=True); ap.add_argument('--nodes', type=int, default=1000000)
    ap.add_argument('--workers', type=int, default=2); ap.add_argument('--select', default='pilot'); ap.add_argument('--limit', type=int, default=0); a = ap.parse_args()
    if hashlib.sha256(SF.read_bytes()).hexdigest() != SF_SHA: sys.exit('Stockfish binary hash mismatch')
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    PILOT = ['princhess-0.19.0:128.1', 'princhess-0.19.0:24.1', 'stash-37:19.2', 'stash-37:48.2', 'stash-37:7.2', 'stash-33:27.2', 'stash-33:9.1', 'stash-37:4.2']
    allg = list(games(a.src)); sel = []
    if a.select == 'all': sel = allg
    else:
        want = PILOT if a.select == 'pilot' else a.select.split(',')
        for eng, rd, idx, g in allg:
            if f'{eng}:{rd}' in want: sel.append((eng, rd, idx, g))
        if a.select == 'pilot':   # + representative extra: first 6 games vs princhess and zangdar with >=80 moves (fixed rule, no result-based picking beyond length/engine)
            ex = {'princhess-0.19.0': 0, 'zangdar-2.30': 0}
            for eng, rd, idx, g in allg:
                if eng in ex and ex[eng] < 6 and len(re.findall(r'\d+\.\s', g)) >= 80 and (eng, rd, idx, g) not in sel: sel.append((eng, rd, idx, g)); ex[eng] += 1
    if a.limit: sel = sel[:a.limit]
    (out / 'selection.json').write_text(json.dumps([f'{e}:{r}' for e, r, _, _ in sel], indent=1)); (out / 'meta.json').write_text(json.dumps({'stockfish': str(SF.name), 'sf_sha256': SF_SHA, 'sf_id': 'Stockfish 19', 'nodes': a.nodes, 'threads': 1, 'hash_mb': 64, 'games': len(sel), 'time': time.strftime('%F %T')}, indent=1))
    q = queue.Queue(); [q.put(x) for x in sel]; lock = threading.Lock(); done = [0]
    def worker():
        sf = SFE(a.nodes)
        while True:
            try: eng, rd, idx, g = q.get_nowait()
            except queue.Empty: break
            fp = out / f'{eng}__{rd}.json'
            if fp.exists(): continue
            game = chess.pgn.read_game(io.StringIO(g)); b = game.board(); plies = []; cand_white = game.headers.get('White') == 'candidate'
            for mv in list(game.mainline_moves()) + [None]:
                if b.is_game_over(claim_draw=False) and mv is None: break
                e = sf.eval(b.fen()) if not b.is_game_over() else None
                plies.append({'ply': b.ply(), 'fen': b.fen(), 'stm': 'w' if b.turn else 'b', 'played': mv.uci() if mv else None, 'san': b.san(mv) if mv else None, 'eval': e, 'bt_to_move': (b.turn == chess.WHITE) == cand_white})
                if mv is None: break
                b.push(mv)
            fp.write_text(json.dumps({'engine': eng, 'round': rd, 'idx': idx, 'result': game.headers.get('Result'), 'termination': game.headers.get('Termination'), 'blackthink_white': cand_white, 'nodes': a.nodes, 'plies': plies}))
            with lock: done[0] += 1; print(f'{time.strftime("%H:%M:%S")} {done[0]}/{len(sel)} {eng}:{rd} {len(plies)} plies', flush=True)
        sf.close()
    ts = [threading.Thread(target=worker) for _ in range(a.workers)]; [t.start() for t in ts]; [t.join() for t in ts]; print('collect done')
if __name__ == '__main__': main()
