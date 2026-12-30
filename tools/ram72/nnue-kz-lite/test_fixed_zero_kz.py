#!/usr/bin/env python3
"""Short fixed-node equivalence test; timing descriptive, not NPS significance."""
import json,sys,time,hashlib
from pathlib import Path
import chess,chess.engine
from migrate_zero import migrate
from test_engine_kz import FENS
p=Path(sys.argv[1]).resolve(); n=Path(sys.argv[2]).resolve(); z=Path(sys.argv[3]).resolve()
if not z.exists(): z.write_bytes(migrate(n.read_bytes()))
assert z.read_bytes()==migrate(n.read_bytes())
states={}
for label,net in (('A',n),('B',z)):
    e=chess.engine.SimpleEngine.popen_uci([str(p)],timeout=15)
    try:
        e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
        results=[]
        for i,fen in enumerate(FENS):
            b=chess.Board(fen)
            q=e.play(b,chess.engine.Limit(nodes=20000),game=object(),info=chess.engine.INFO_ALL)
            assert q.move in b.legal_moves
            results.append({'move':q.move.uci(),'cp':q.info['score'].relative.score(mate_score=32000),'nodes':q.info.get('nodes'),'depth':q.info.get('depth')})
        states[label]=results
    finally:
        e.quit()
assert states['A']==states['B'],states
print(json.dumps({'status':'PASS_ZERO_FIXED_NODE_EQUIVALENCE','count':len(FENS),'exe_sha':hashlib.sha256(p.read_bytes()).hexdigest(),'base_sha':hashlib.sha256(n.read_bytes()).hexdigest(),'zero_sha':hashlib.sha256(z.read_bytes()).hexdigest(),'results':states['A']}))
