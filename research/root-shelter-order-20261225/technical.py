#!/usr/bin/env python3
"""Actual candidate/off parity on disjoint sample positions; no game strength claims."""
import json,io,pathlib,subprocess,chess,chess.pgn,chess.engine,sys
D=pathlib.Path(__file__).parent.resolve()
B=next(pathlib.Path('compute-coordinator-20261225/BT-A-018/package/engines').glob('00*')).resolve()
sys.path.insert(0,str(D.parent/'loss'))
from analyze import opts, analyze
games=json.loads((D.parent/'loss/run1/sample.json').read_text())
# 24 game-disjoint cases, early/late alternating; complete move history retained.
rows=[]
for i,g in enumerate(games[::2]):
    game=chess.pgn.read_game(io.StringIO(g['pgn'])); b=game.board();moves=list(game.mainline_moves())
    at=min(16 if i%2==0 else 76,len(moves)-2)
    for m in moves[:at]:b.push(m)
    if not b.legal_moves.count():continue
    rows.append((g['game_id'],b))
engs=[chess.engine.SimpleEngine.popen_uci(str(exe),cwd=str(B)) for exe in (B/'blackthink',D/'blackthink-0',D/'blackthink-1')]
try:
    for eng in engs:eng.configure({**opts,'EvalFile':str(B/'blackthink.bnn')})
    out=[]
    for gid,b in rows:
        rec=[analyze(e,b,5000) for e in engs]
        # no elapsed/nps metadata in analyze function
        assert rec[0]==rec[1],(gid,rec[0],rec[1])
        for r in rec:
            assert r['pv'] and chess.Move.from_uci(r['pv'][0]) in b.legal_moves
            q=b.copy()
            for s in r['pv']:
                m=chess.Move.from_uci(s);assert m in q.legal_moves;q.push(m)
        out.append({'game_id':gid,'fen':b.fen(),'history':[m.uci() for m in b.move_stack],'base':rec[0],'off':rec[1],'on':rec[2]})
    (D/'TECHNICAL.json').write_text(json.dumps(out,indent=2)+'\n')
    print('OFF exact',len(out),'ON legal',len(out),'changed bestmove',sum(r['base']['pv'][0]!=r['on']['pv'][0] for r in out))
finally:
    for eng in engs:eng.quit()
