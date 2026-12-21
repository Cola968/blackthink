#!/usr/bin/env python3
"""Diagnostic analysis of lost Lichess games with an independent reference engine (Stockfish, diagnostic only, never training data). 1 thread, 64 MB hash, 150 ms/position, lease cpu_fixed 1 unit.
Sample: all lost games of the Gen13-c0 build + a seeded random sample of lost games of the 0.4 n4b builds (reliable header hashes) -> 40 games. Per own move: eval before (our POV) and after the move played.
Reported per game: max advantage reached, whether a win (>= +200 cp) was blown, first own move losing >= 150 cp vs the best line (swing), move number, phase, own clock at that moment, sudden vs gradual.
No causal attribution beyond these observable facts (tactical = single-move swing >= 150 cp; positional = accumulated loss without a single 150 cp move; time = own clock < 10 s at the first big swing)."""
import chess, chess.engine, chess.pgn, json, random, sys, io, statistics as S
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
SF = str(W / 'stockfish/stockfish/stockfish-windows-x86-64-universal.exe'); A = R / 'lichess/archive'
rows = [json.loads(l) for l in (R / 'lichess/games.jsonl').read_text(encoding='utf-8').splitlines()]
lost = [r for r in rows if r['own_score'] == 0 and r['binary_sha']]
g13 = [r for r in lost if r['binary_sha'].startswith('197abac0')]; n4 = [r for r in lost if r['binary_sha'][:8] in ('2916de56', '3140311f')]
random.Random(20261221).shuffle(n4); sample = g13 + n4[:40 - len(g13)]
def cp(sc, pov): s = sc.pov(pov); return s.score(mate_score=3000)
out = []
with Lease(R, 'cpu_fixed', units=1, owner='claude-lichess-analysis', note='Lichess loss analysis (Stockfish diagnostic, 1 thread, 40 games)', max_hold=3 * 3600, timeout=24 * 3600):
    e = chess.engine.SimpleEngine.popen_uci(SF); e.configure({'Threads': 1, 'Hash': 64}); lim = chess.engine.Limit(time=0.15)
    for r in sample:
        f = next(A.glob(f"* - {r['id']}.pgn"), None)
        if not f: continue
        game = chess.pgn.read_game(io.StringIO(f.read_text(encoding='utf-8', errors='replace'))); me = chess.WHITE if r['colour'] == 'white' else chess.BLACK
        b = game.board(); prev = None; peak = -9999; first = None; moves = []; cum = 0; node = game
        while node.variations:
            nx = node.variation(0); mv = nx.move
            if b.turn == me:
                before = cp(e.analyse(b, lim)['score'], me); b.push(mv); after = -cp(e.analyse(b, lim)['score'], not me) if not b.is_game_over() else (0 if not b.is_checkmate() else -3000)
                swing = before - after; peak = max(peak, before); n = b.fullmove_number if me == chess.BLACK else b.fullmove_number - 1
                clk = nx.clock(); moves.append((n, before, after, swing, clk))
                if first is None and swing >= 150 and before > -300: first = (n, before, after, swing, clk, len(b.piece_map()))
            else: b.push(mv)
            node = nx
        big = [m for m in moves if m[3] >= 150]; tot = sum(max(0, m[3]) for m in moves)
        cls = 'none' if first is None else ('time (own clock <10 s at first big swing)' if first[4] is not None and first[4] < 10 else 'tactical/sudden (single-move swing >=150 cp)')
        if first is None: cls = 'gradual (no single move >=150 cp)'
        phase = None if first is None else ('opening (<=12)' if first[0] <= 12 else 'endgame (<=10 pieces)' if first[5] <= 10 else 'middlegame')
        out.append(dict(id=r['id'], ver=r['version'], tc=r['tc'], opp=r['opponent'], opp_elo=r['opp_elo'], peak_adv=peak, blown_win=peak >= 200, first_swing=first, big_swings=len(big), cls=cls, phase=phase))
    e.quit()
Path(R / 'lichess/loss-analysis.json').write_text(json.dumps(out, indent=1))
n = len(out); bw = [o for o in out if o['blown_win']]
lines = [f'games analysed {n} (Gen13-c0 {len(g13)}, 0.4 builds {n - len(g13)}); blown wins (peak >= +200 cp, then lost): {len(bw)} ({100 * len(bw) // max(n, 1)} %)']
for key in ('cls', 'phase'):
    c = {}
    for o in out: c[o[key]] = c.get(o[key], 0) + 1
    lines.append(f'{key}: {c}')
lines.append('median first-swing move: ' + str(S.median([o['first_swing'][0] for o in out if o['first_swing']])) if any(o['first_swing'] for o in out) else '')
Path(R / 'lichess/loss-analysis.txt').write_text('\n'.join(lines) + '\n')
