"""Frozen existing protected20 roots, cold same-build promotion/dynamic/optimized fixed-node only."""
import json,logging,time,statistics,math,collections
from pathlib import Path
import chess,chess.engine
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();P=D.parent;H=P.parent.parent/'night/handover-g3';M=P/'diagnostic-manifest.json'
assert sha(M)=='28bb9b308ac3f11fcb02a49098e254711859c4634a900e303c72205f0f152a0d'
m=json.loads(M.read_text());net=H/'g3-e04.bnn';assert sha(net)=='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
exe={'OPT':P/'see-dynamic-pin-fix/blackthink-see-dynpin-opt','DISC':D/'blackthink-see-discovery'}
expected={'OPT':'70d3571df33aa274886417cf03fba94d831c99f04943f27d78a720989c7d2db9','DISC':'2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a'}
assert all(sha(exe[k])==v for k,v in expected.items())
logging.basicConfig(filename=D/'uci-mix.log',filemode='w',level=logging.DEBUG)
keys=set();results=[];start=time.monotonic();mix=m['passer_loss']+m['passer_draw_control']+m['queen_quiet_loss']
for i,c in enumerate(mix):
 b=chess.Board()
 for u in c['history']:b.push_uci(u)
 assert b.fen()==c['root_fen']
 order=list(exe);order=order[i%2:]+order[:i%2]
 for arm in order:
  with chess.engine.SimpleEngine.popen_uci([str(exe[arm])],timeout=20) as e:
   e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
   t=time.monotonic();r=e.play(b,chess.engine.Limit(nodes=200000),info=chess.engine.INFO_ALL);elapsed=time.monotonic()-t
   actual,cp,dep,aligned=telemetry(r.info,r.move,200000);assert r.move in b.legal_moves
   pv=r.info.get('pv',[]);q=b.copy();keys.add(orbit(b).hex())
   for z in pv:assert z in q.legal_moves;q.push(z);keys.add(orbit(q).hex())
   q=b.copy();q.push(r.move);keys.add(orbit(q).hex())
   results.append(dict(case=c['idx'],arm=arm,nodes=actual,cp_stm=cp,depth=dep,aligned=aligned,played=r.move.uci(),pv=[z.uci() for z in pv],wall=elapsed))
 print('DONE',c['idx'],flush=True)
rows=collections.defaultdict(dict);tot=collections.defaultdict(collections.Counter)
for r in results:
 rows[r['case']][r['arm']]=r;z=tot[r['arm']];z['nodes']+=r['nodes'];z['wall']+=r['wall'];z['aligned']+=r['aligned']
summary={}
for a,b in (('OPT','DISC'),):
 ratios=[];exact=0;changed=0
 for pair in rows.values():
  x,y=pair[a],pair[b]
  ratios.append((y['nodes']/y['wall'])/(x['nodes']/x['wall']))
  exact+=all(x[k]==y[k] for k in ('nodes','cp_stm','depth','aligned','played','pv'))
  changed+=x['cp_stm']!=y['cp_stm'] or x['played']!=y['played']
 summary[a+'_'+b]=dict(pairs=len(ratios),median_ratio=statistics.median(ratios),geometric_ratio=math.exp(statistics.mean(map(math.log,ratios))),exact_search_parity=exact,move_score_changes=changed)
out=dict(scope='EVAL_ONLY',manifest_sha=sha(M),binaries=expected,queries=len(results),nodes=sum(r['nodes'] for r in results),wall_seconds=time.monotonic()-start,summary=summary,totals={a:dict(v,nps=v['nodes']/v['wall']) for a,v in tot.items()},results=results,keys=len(keys))
(D/'mix-results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');(D/'mix-eval-only.hex').write_text(''.join(k+'\n' for k in sorted(keys)));print(json.dumps({k:v for k,v in out.items() if k!='results'},indent=2))
