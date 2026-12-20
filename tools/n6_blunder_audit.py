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
        files = [Path(d)] if Path(d).is_file() else sorted(Path(d).glob('*.state.jsonl'))
        for st in files:
            eng = st.name.split('.state')[0] if '.state' in st.name else st.stem
            for line in st.read_text().splitlines():
                r = json.loads(line)
                for g in r['pgn']:
                    rd = re.search(r'Round "([^"]*)"', g).group(1); yield eng, rd, r['idx'], g
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['collect', 'analyze']); ap.add_argument('--src', nargs='+', required=True); ap.add_argument('--out', required=True); ap.add_argument('--nodes', type=int, default=1000000)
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
    if a.select == 'sample300':   # NOT result-based: deterministic hash order inside fixed strata (opponent / length / net duel); all results and lengths allowed
        QUOTA = {'princhess-0.19.0:long': 70, 'princhess-0.19.0:short': 30, 'zangdar-2.30': 40, 'drofa-4.1.0': 30, 'cadie-2.1': 30, 'blackmarlin-5.0': 30, 'stash-33': 25, 'stash-37': 25, 'stash-30': 10, 'stash-25': 5, 'koivisto-8.0': 5,
                 'confirm-h512-a13c0-vs-h512-a11w': 40, 'h512-a13c0-vs-h512-a12c0-stc': 40, 'h512-a13c0-vs-h512-a12c0': 20}
        by = {}
        for eng, rd, idx, g in allg:
            k = eng
            if eng == 'princhess-0.19.0': k += ':long' if len(re.findall(r'\d+\.\s', g)) >= 80 else ':short'
            if k in QUOTA: by.setdefault(k, []).append((hashlib.sha256(f'{eng}:{rd}'.encode()).hexdigest(), eng, rd, idx, g))
        for k, v in by.items(): sel += [(e, r, i, g) for _, e, r, i, g in sorted(v)[:QUOTA[k]]]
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

# ------------------------------------------------------------------ analyze
CAP = 3000; CLASSES = [(10, '0-10'), (30, '10-30'), (60, '30-60'), (100, '60-100'), (200, '100-200'), (10**9, '>200')]
def cpv(e):   # mover-POV centipawn value, mate mapped to +-(CAP + 100 - n) (kept flagged separately)
    if e['kind'] == 'cp': return max(-CAP, min(CAP, e['val']))
    return (CAP + 100 - abs(e['val'])) * (1 if e['val'] > 0 else -1)
def wp(e): w = e['wdl']; return (w[0] + w[1] / 2) / 1000 if w else None
def flip(e): return {'kind': e['kind'], 'val': -e['val'], 'wdl': e['wdl'][::-1] if e['wdl'] else None}
def cls(l): return next(n for t, n in CLASSES if l < t) if l >= 0 else '0-10'
def phase(fen):
    b = chess.Board(fen); v = {chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}; n = sum(v[p.piece_type] for p in b.piece_map().values() if p.piece_type in v)
    return 'opening' if n >= 50 else ('middlegame' if n >= 20 else 'endgame')
def matbal(fen, white):
    b = chess.Board(fen); v = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}; s = sum(v.get(p.piece_type, 0) * (1 if p.color == chess.WHITE else -1) for p in b.piece_map().values())
    s = s if white else -s; return 'up' if s >= 2 else ('down' if s <= -2 else 'equal')
def move_losses(g):
    P = g['plies']; out = []
    for i in range(len(P) - 1):
        a, bb = P[i], P[i + 1]
        if not a['eval'] or not bb['eval'] or not a['played']: continue
        before = a['eval']; after = flip(bb['eval']); lb, la = cpv(before), cpv(after); loss = max(0, lb - la); w0, w1 = wp(before), wp(after)
        out.append({'i': i, 'ply': a['ply'], 'movenr': a['ply'] // 2 + 1, 'fen': a['fen'], 'san': a['san'], 'played': a['played'], 'best': before['best'], 'loss_cp': loss, 'cp_before': lb, 'cp_after': la,
                    'wp_before': w0, 'wp_after': w1, 'wp_loss': (w0 - w1) if w0 is not None else None, 'mate_before': before['kind'] == 'mate', 'mate_after': after['kind'] == 'mate', 'bt': a['bt_to_move'],
                    'already_lost': (lb < -600) or (w0 is not None and w0 < 0.05), 'already_won': (lb > 600), 'phase': phase(a['fen']), 'mat': matbal(a['fen'], a['stm'] == 'w'), 'stm': a['stm']})
    return out
def analyze(a):
    import statistics as st
    src = Path(a.out); games_ = [json.loads(f.read_text()) for f in sorted(src.glob('*__*.json'))]; rows = []
    for g in games_:
        for m in move_losses(g): m.update(engine=g['engine'], round=g['round'], result=g['result'], bt_white=g['blackthink_white']); rows.append(m)
    md = [f'# Blunder audit ({len(games_)} games, {len(rows)} moves, SF fixed {games_[0]["nodes"]} nodes/position)', '']
    def agg(sel, label):
        if not sel: return
        L = [r['loss_cp'] for r in sel]; err = sum(1 for r in sel if r['loss_cp'] >= 60 and not r['already_lost']); dec = sum(1 for r in sel if r['loss_cp'] >= 100 and not r['already_lost'] and not r['already_won'])
        cl = {n: sum(1 for r in sel if cls(r['loss_cp']) == n) for _, n in CLASSES}; ng = len({(r['engine'], r['round']) for r in sel})
        md.append(f"| {label} | {len(sel)} | {ng} | {st.mean(L):.1f} | {st.median(L):.1f} | {1000*err/len(sel):.1f} | {100*dec/ng:.1f} | " + ' | '.join(str(cl[n]) for _, n in CLASSES) + ' |')
    hdr = '| group | moves | games | mean cp loss | median | errors>=60cp /1000 moves (not already lost) | decisive (>=100cp, undecided) /100 games | ' + ' | '.join(n for _, n in CLASSES) + ' |'; sep = '|' + '---|' * (7 + len(CLASSES))
    md += ['## By mover (BT = Blackthink)', hdr, sep]; agg([r for r in rows if r['bt']], 'Blackthink'); agg([r for r in rows if not r['bt']], 'opponents')
    md += ['', '## By engine (Blackthink moves | opponent moves)', hdr, sep]
    for e in sorted({r['engine'] for r in rows}): agg([r for r in rows if r['engine'] == e and r['bt']], e + ' BT'); agg([r for r in rows if r['engine'] == e and not r['bt']], e + ' opp')
    for key in ('phase', 'mat'):
        md += ['', f'## Blackthink by {key}', hdr, sep]; [agg([r for r in rows if r['bt'] and r[key] == v], v) for v in sorted({r[key] for r in rows})]
    def tc_of(e): return '3+0.03 (internal duel)' if ('stc' in e or e.startswith('confirm')) else ('fixed 25k nodes (internal duel)' if e.startswith('h512-') else '10+0.1 (external reference)')
    def net_of(r):
        e = r['engine']
        if e.startswith('confirm-h512-a13c0-vs-h512-a11w'): return 'a13c0' if r['bt'] else 'a11w'
        if e.startswith('h512-a13c0-vs-h512-a12c0'): return 'a13c0' if r['bt'] else 'a12c0'
        return 'a11w' if r['bt'] else 'external'
    md += ['', '## By time control (mover = candidate side)', hdr, sep]
    for t in sorted({tc_of(r['engine']) for r in rows}): agg([r for r in rows if r['bt'] and tc_of(r['engine']) == t], t + ' cand'); agg([r for r in rows if not r['bt'] and tc_of(r['engine']) == t], t + ' other')
    md += ['', '## By mover net', hdr, sep]
    for n in sorted({net_of(r) for r in rows}): agg([r for r in rows if net_of(r) == n], n)
    md += ['', '## Blackthink by colour', hdr, sep]; agg([r for r in rows if r['bt'] and r['stm'] == 'w'], 'white'); agg([r for r in rows if r['bt'] and r['stm'] == 'b'], 'black')
    mm = [r for r in rows if r['bt'] and r['mate_before'] and r['cp_before'] > 0 and not r['mate_after']]; ma = [r for r in rows if r['bt'] and r['mate_after'] and r['cp_after'] < 0 and not (r['mate_before'] and r['cp_before'] < 0)]
    md += ['', f'Blackthink moves that gave up a forced mate for the mover (best had mate, played not): {len(mm)}; moves that allowed a forced mate against Blackthink (not already mated): {len(ma)} (single-budget results, unconfirmed)', '']
    # critical cases: re-search at higher budget
    crit = [r for r in rows if r['loss_cp'] >= 100 and not r['already_lost'] and not r['already_won'] and r['bt']]; conf = []
    if crit and a.recheck_nodes:
        import concurrent.futures as cf; tl = threading.local(); allsf = []
        def rc(r):
            if not hasattr(tl, 'sf'): tl.sf = SFE(a.recheck_nodes); allsf.append(tl.sf)
            sf = tl.sf; b = chess.Board(r['fen']); e0 = sf.eval(r['fen']); b.push_uci(r['played']); e1 = sf.eval(b.fen()); l2 = max(0, cpv(e0) - cpv(flip(e1)))
            r['recheck_loss_cp'] = l2; r['recheck_best'] = e0['best']; r['recheck_wdl_before'] = e0['wdl']; r['recheck_wdl_after'] = flip(e1)['wdl']; return r
        with cf.ThreadPoolExecutor(max(1, a.recheck_workers)) as ex: conf = list(ex.map(rc, crit))
        for x in allsf: x.close()
    md += [f'## Critical Blackthink moves (loss >= 100 cp at base budget, position not decided): {len(crit)}; confirmed (>= 100 cp at {a.recheck_nodes} nodes): {sum(1 for r in conf if r["recheck_loss_cp"] >= 100)}', '',
           '| game | move | stm | played | SF best (recheck) | loss base | loss recheck | WDL before (W/D/L per mille, mover) | WDL after | FEN |', '|---|---|---|---|---|---|---|---|---|---|']
    for r in sorted(conf, key=lambda r: -r['recheck_loss_cp']): md.append(f"| {r['engine']} R{r['round']} | {r['movenr']} | {r['stm']} | {r['san']} ({r['played']}) | {r['recheck_best']} | {r['loss_cp']} | {r['recheck_loss_cp']} | {r['recheck_wdl_before']} | {r['recheck_wdl_after']} | `{r['fen']}` |")
    # named games: top 4 Blackthink drops each
    NAMED = ['princhess-0.19.0:128.1', 'princhess-0.19.0:24.1', 'stash-37:19.2', 'stash-37:48.2', 'stash-37:7.2', 'stash-37:4.2', 'stash-33:27.2', 'stash-33:9.1']
    md += ['', '## Named games: largest Blackthink evaluation drops (base budget, unconfirmed unless listed above)', '']
    for nm in NAMED:
        e, rd = nm.split(':'); sel = sorted([r for r in rows if r['engine'] == e and r['round'] == rd and r['bt']], key=lambda r: -r['loss_cp'])[:4]
        if not sel: md.append(f'- {nm}: not in this sample'); continue
        md.append(f"- **{nm}** (result {sel[0]['result']}, Blackthink {'white' if sel[0]['bt_white'] else 'black'}):")
        for r in sel: md.append(f"  - move {r['movenr']} {r['san']} (best {r['best']}): loss {r['loss_cp']} cp ({r['cp_before']} -> {r['cp_after']}), win-prob {None if r['wp_before'] is None else round(r['wp_before'],3)} -> {None if r['wp_after'] is None else round(r['wp_after'],3)}; FEN `{r['fen']}`")
    (src / 'analysis.md').write_text('\n'.join(md), encoding='utf-8'); (src / 'moves.jsonl').write_text('\n'.join(json.dumps(r) for r in rows)); print('\n'.join(md)[:2500])
def _main2():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('--out', required=True); ap.add_argument('--recheck-nodes', type=int, default=5000000); ap.add_argument('--recheck-workers', type=int, default=1); a, _ = ap.parse_known_args()
    if a.cmd == 'analyze': analyze(a)
if len(sys.argv) > 1 and sys.argv[1] == 'analyze': _main2(); sys.exit(0)

if __name__ == '__main__': main()
