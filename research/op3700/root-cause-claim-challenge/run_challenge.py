"""Frozen EVAL-only claim suite own G3 testing; Syzygy root/child reference only."""
import collections,json,logging,time
from pathlib import Path
import chess,chess.engine,chess.syzygy
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();N=D.parents[1];H=N/'handover-g3';TB=N.parent/'endgame/op3700-200/tb'
cfg=json.loads((H/'quarantine-gate-op3700.json').read_text());exe=H/cfg['engine']['path'];net=H/cfg['network']['path']
assert sha(exe)==cfg['engine']['sha256'] and sha(net)==cfg['network']['sha256']
M=D/'challenge-manifest.json';assert sha(M)=='a37c86e4face25f83bdfedb8894fa795c1ad13f4018f579837094a80bbded4c4'
m=json.loads(M.read_text());tb=chess.syzygy.open_tablebase(str(TB))
for p,h in m['tb_files'].items():assert sha(TB/p)==h
logging.basicConfig(filename=D/'uci-challenge.log',filemode='w',level=logging.DEBUG)
keys=set((D/'challenge-start-orbits.hex').read_text().splitlines());start=time.monotonic();stats=collections.defaultdict(collections.Counter)
def run(b,n,forced=None):
 with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as e:
  e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
  r=e.play(b,chess.engine.Limit(nodes=n),root_moves=None if forced is None else [chess.Move.from_uci(forced)],info=chess.engine.INFO_ALL)
  actual,cp,dep,aligned=telemetry(r.info,r.move,n);assert r.move in b.legal_moves and (forced is None or r.move.uci()==forced)
  pv=r.info.get('pv',[]);q=b.copy();keys.add(orbit(b).hex())
  for z in pv:
   assert z in q.legal_moves;q.push(z);keys.add(orbit(q).hex())
  q=b.copy();q.push(r.move);keys.add(orbit(q).hex());o=q.outcome(claim_draw=False)
  try:child=-tb.probe_wdl(q)
  except KeyError:child=None
  return dict(cp=cp,bestmove=r.move.uci(),nodes=actual,depth=dep,aligned=aligned,pv=[z.uci() for z in pv],child_threefold=q.is_repetition(3),child_wdl_root_stm=child,child_natural_terminal=o.termination.name if o else None)
results=[]
for case in m['cases']:
 b=chess.Board(case['start_fen'])
 for u in case['moves']:
  assert b.outcome(claim_draw=False) is None;b.push_uci(u)
 assert b.fen()==case['root_fen'] and tb.probe_wdl(b)==case['tb_wdl_stm'] and b.can_claim_threefold_repetition()
 rows=[]
 for n in (10000,20000,40000,100000,200000):
  for mode,board in [('FULL_HISTORY',b),('FEN_ONLY',chess.Board(b.fen()))]:
   r=run(board,n)
   # Evaluate actual chosen move on full history even for FEN-only search.
   q=b.copy();q.push_uci(r['bestmove']);r['actual_history_child_threefold']=q.is_repetition(3)
   label=(str(case['tb_wdl_stm']),case['claim_type'],str(n),mode);s=stats[label];s['cases']+=1;s['actual_history_child_threefold']+=r['actual_history_child_threefold'];s['positive_cp']+=r['cp']>0;s['negative_cp']+=r['cp']<0;s['zero_cp']+=r['cp']==0;s['aligned']+=r['aligned'];s['bare_board_wdl_preserved']+=r['child_wdl_root_stm']==case['tb_wdl_stm']
   rows.append(dict(mode=mode,budget=n,**r))
  if case['witness'] is not None:
   r=run(b,n,case['witness']);assert r['child_threefold'];rows.append(dict(mode='FORCED_LEGAL_WITNESS',budget=n,**r))
 results.append(dict(id=case['id'],rows=rows));print('DONE',case['id'],flush=True)
(D/'challenge-report.json').write_text(json.dumps(dict(scope='EVAL_ONLY',manifest_sha=sha(M),results=results,stats={'|'.join(k):dict(v) for k,v in stats.items()},wall_seconds=time.monotonic()-start,keys=len(keys)),indent=2,sort_keys=True)+'\n')
(D/'challenge-eval-only.hex').write_text(''.join(k+'\n' for k in sorted(keys)));tb.close();print('COMPLETE',len(results),'KEYS',len(keys),'WALL',time.monotonic()-start)
