#!/usr/bin/env python3
"""Bounded randomized paired synthetic speed check, 18×200k nodes per mode.
A=BTN4, B=XRQ1 zero disabled fast path, C=XRQ1 forced zero, D=XRQ1 ±.01 untrained aux rows.
No labels, no training or game-strength claims. Preserve eval-only starts/prefixes.
"""
import json,sys,time,hashlib,random,struct,statistics,os
from pathlib import Path
import chess,chess.engine
from migrate_zero import migrate,N
from verify_night_selfplay import orbit
p=Path(sys.argv[1]).resolve(); n=Path(sys.argv[2]).resolve(); out=Path(sys.argv[3]).resolve()
out.mkdir(exist_ok=False)
z=out/'zero.bnn';z.write_bytes(migrate(n.read_bytes()))
d=bytearray(z.read_bytes());rng=random.Random(37001230)
for i in range(N//4):struct.pack_into('<f',d,len(d)-N+4*i,rng.uniform(-.01,.01))
q=out/'synthetic-nonzero.bnn';q.write_bytes(d[:16]+hashlib.sha256(d[48:]).digest()+d[48:])
boards=[]; seen=set(); prefixes=set()
for k in range(18):
    plen=12+12*(k%6)
    while True:
        b=chess.Board();moves=[];hist=[orbit(b)]
        for t in range(plen):
            moves.append(b.uci(rng.choice(sorted(b.legal_moves,key=lambda m:m.uci()))) if not b.is_game_over() else None)
            if moves[-1] is None:break
            b.push_uci(moves[-1]);hist.append(orbit(b))
        key=orbit(b)
        if len(moves)==plen and moves[-1] is not None and not b.is_game_over() and key not in seen:
            boards.append(b);seen.add(key);prefixes.update(hist);break
(out/'eval-only-starts.hex').write_text(''.join(i.hex()+'\n' for i in sorted(seen)))
(out/'eval-only-prefixes.hex').write_text(''.join(i.hex()+'\n' for i in sorted(prefixes)))
(out/'manifest.json').write_text(json.dumps({'scope':'EVAL_ONLY','seed':37001230,'node_budget':200000,'boards':[{'fen':b.fen(),'history':[m.uci() for m in b.move_stack]} for b in boards]},sort_keys=True,indent=2))
engines={}
try:
    for label,net in (('A',n),('B',z),('C',z),('D',q)):
        env=os.environ.copy();env['BT_XRQ_FORCE_ZERO_DIAGNOSTIC']='1' if label=='C' else '0'
        e=chess.engine.SimpleEngine.popen_uci([str(p)],timeout=15,env=env)
        e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
        engines[label]=e
    rows=[]
    for i,b in enumerate(boards):
        order=list(engines);rng.shuffle(order);r={'position':i,'order':order}
        for label in order:
            t=time.perf_counter()
            q=engines[label].play(b,chess.engine.Limit(nodes=200000),game=object(),info=chess.engine.INFO_ALL)
            elapsed=time.perf_counter()-t
            assert q.move in b.legal_moves
            r[label]={'move':q.move.uci(),'cp':q.info['score'].relative.score(mate_score=32000),'nodes':q.info['nodes'],'depth':q.info['depth'],'seconds':elapsed,'engine_nps':q.info.get('nps'),'engine_time':q.info.get('time')}
        for mode in 'BC':
            assert all(r['A'][k]==r[mode][k] for k in ('move','cp','nodes','depth')),r
        rows.append(r);print(i+1,flush=True)
        with open(out/'results.jsonl','a') as f:f.write(json.dumps(r)+'\n');f.flush();os.fsync(f.fileno())
finally:
    for e in engines.values():e.quit()
report={'status':'COMPLETE_18_PAIRED_SYNTHETIC_COST_CHECK','count':len(rows),'exe_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'base_sha256':hashlib.sha256(n.read_bytes()).hexdigest(),'zero_sha256':hashlib.sha256(z.read_bytes()).hexdigest(),'synthetic_sha256':hashlib.sha256((out/'synthetic-nonzero.bnn').read_bytes()).hexdigest(),'tree_identical_A_B_C':True,'mode':{}}
for mode in 'ABCD':
    wall=sum(r[mode]['seconds'] for r in rows);nodes=sum(r[mode]['nodes'] for r in rows)
    ratios=[(r[mode]['nodes']/r[mode]['seconds'])/(r['A']['nodes']/r['A']['seconds']) for r in rows]
    report['mode'][mode]={'sum_reported_nodes':nodes,'sum_wall':wall,'reported_nodes_per_wall_s':nodes/wall,'median_paired_ratio_to_A':statistics.median(ratios),'median_engine_nps':statistics.median(r[mode]['engine_nps'] for r in rows if r[mode]['engine_nps'] is not None),'changed_moves':sum(r[mode]['move']!=r['A']['move'] for r in rows)}
report['limitations']='Search info nodes are last completed iteration; elapsed includes incomplete tail. A/B/C identical scores and tree telemetry; D changes score/tree, not causal speed. No exclusive clock frequency or physical-core guarantee; synthetic EVAL_ONLY.'
(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,sort_keys=True))
