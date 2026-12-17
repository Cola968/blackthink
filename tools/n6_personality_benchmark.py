#!/usr/bin/env python3
"""PERSONALITY BENCHMARK (prepared, NOT run before the quiet hold ends and the Gen9 control chain has finished).
Free opening decisions without any book: for 22 fixed opening situations (start position as White; Black replies to 1.e4/1.d4/1.c4/1.Nf3/1.g3/1.b3;
White's second move after 8 common 2-ply lines; plus 7 Black second-move situations) every net (A5, A6F, A8F by default) is asked at fixed node budgets 5k/25k/100k
(1 thread, 64 MB, ucinewgame each) for bestmove, top-3 (MultiPV 3) and score. Output: JSON repertoire map (first-move distribution, per-budget stability, score spread)
and a Markdown table. Descriptive only: no engine change, no style bonus, no strength claim; Stockfish is NOT used (no extra load). Starts only when OWNER_QUIET is absent and
gen2-run/ctl9/ctl.log contains 'control finished' (or --now). usage: n6_personality_benchmark.py [--now] [--nets a5 a6f a8f]"""
import chess,chess.engine,json,sys,time
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run';OUT=W/'bt-nr/docs/V0.5/artifacts/n6-personality'
EXE=str(W/'n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe')
NETS={'a5':R/'h512-a5.bnn','a6f':R/'h512-a6f.bnn','a8f':R/'champions/h512-a8f.bnn'}
LINES=[[],['e2e4'],['d2d4'],['c2c4'],['g1f3'],['g2g3'],['b2b3'],
 ['e2e4','e7e5'],['e2e4','c7c5'],['e2e4','e7e6'],['e2e4','c7c6'],['d2d4','d7d5'],['d2d4','g8f6'],['c2c4','e7e5'],['g1f3','d7d5'],
 ['e2e4','e7e5','g1f3'],['d2d4','d7d5','c2c4'],['d2d4','g8f6','c2c4'],['e2e4','c7c5','g1f3'],['g1f3','g8f6'],['c2c4','g8f6'],['e2e4','e7e5','g1f3','b8c6']]
def main():
    if '--now' not in sys.argv:
        while (R/'auto/OWNER_QUIET').exists() or 'control finished' not in ((R/'ctl9/ctl.log').read_text() if (R/'ctl9/ctl.log').exists() else ''):time.sleep(60)
    nets=sys.argv[sys.argv.index('--nets')+1:] if '--nets' in sys.argv else list(NETS);res={}
    for n in nets:
        e=chess.engine.SimpleEngine.popen_uci(EXE);e.configure({'EvalFile':str(NETS[n]),'Threads':1,'Hash':64,'Move Overhead':0});res[n]={}
        for ln in LINES:
            b=chess.Board();[b.push_uci(m) for m in ln];key=' '.join(ln) or 'startpos';res[n][key]={}
            for nodes in(5000,25000,100000):
                e.protocol.send_line('ucinewgame');i=e.analyse(b,chess.engine.Limit(nodes=nodes),multipv=3)
                res[n][key][nodes]=[{'move':b.san(x['pv'][0]),'cp':x['score'].pov(b.turn).score(mate_score=10000)} for x in i]
        e.quit()
    OUT.mkdir(exist_ok=True,parents=True);(OUT/'personality-benchmark.json').write_text(json.dumps(res,indent=1))
    md=['# Personality benchmark (free opening choices, no book, fixed nodes)','','| situation | '+' | '.join(f'{n} @25k (top1 / cp)' for n in nets)+' |','|---|'+'---|'*len(nets)]
    for ln in LINES:
        k=' '.join(ln) or 'startpos';md.append(f'| {k} | '+' | '.join(f"{res[n][k][25000][0]['move']} / {res[n][k][25000][0]['cp']}" for n in nets)+' |')
    (OUT/'personality-benchmark.md').write_text('\n'.join(md));print('done')
main()
