"""Frozen36 same binary AG03 ClaimDraw off/on fixed 20k+100k, independent TB reference."""
import collections,json,logging,time
from pathlib import Path
import chess,chess.engine,chess.syzygy
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();P=D.parent;N=P.parents[1];H=N/'handover-g3';TB=N.parent/'endgame/op3700-200/tb'
cfg=json.loads((H/'quarantine-gate-op3700.json').read_text());exe=Path('/tmp/AG03-G3-CLAIM-20261230-v3/blackthink-claim-ram72');net=H/cfg['network']['path']
assert sha(exe)=='d8cb405cdf43aae335f2ec33141ef2b6e2898d64e427c80225de8aad16696f3f' and sha(net)==cfg['network']['sha256']
M=P/'challenge-manifest.json';assert sha(M)=='a37c86e4face25f83bdfedb8894fa795c1ad13f4018f579837094a80bbded4c4'
m=json.loads(M.read_text());tb=chess.syzygy.open_tablebase(str(TB))
for p,h in m['tb_files'].items():assert sha(TB/p)==h
logging.basicConfig(filename=D/'uci.log',filemode='w',level=logging.DEBUG)
keys=set((P/'challenge-start-orbits.hex').read_text().splitlines());start=time.monotonic();stats=collections.defaultdict(collections.Counter)
def run(b,n,arm):
 with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as e:
  assert 'ClaimDraw' in e.options
  e.configure({'EvalFile':str(net),'Threads':1,'Hash':64,'ClaimDraw':arm})
  t=time.monotonic();r=e.play(b,chess.engine.Limit(nodes=n),info=chess.engine.INFO_ALL);wall=time.monotonic()-t
  actual,cp,dep,aligned=telemetry(r.info,r.move,n);assert r.move in b.legal_moves
  pv=r.info.get('pv',[]);q=b.copy();keys.add(orbit(b).hex())
  for z in pv:
   assert z in q.legal_moves;q.push(z);keys.add(orbit(q).hex())
  q=b.copy();q.push(r.move);keys.add(orbit(q).hex());o=q.outcome(claim_draw=False)
  try:child=-tb.probe_wdl(q)
  except KeyError:child=None
  return dict(cp=cp,bestmove=r.move.uci(),nodes=actual,depth=dep,aligned=aligned,pv=[z.uci() for z in pv],child_threefold=q.is_repetition(3),child_wdl_root_stm=child,child_natural_terminal=o.termination.name if o else None,wall_seconds=wall)
results=[]
for case in m['cases']:
 b=chess.Board(case['start_fen'])
 for u in case['moves']:
  assert b.outcome(claim_draw=False) is None;b.push_uci(u)
 assert b.fen()==case['root_fen'] and tb.probe_wdl(b)==case['tb_wdl_stm'] and b.can_claim_threefold_repetition()
 rows=[]
 for n in (20000,100000):
  for arm in (0,2):
   r=run(b,n,arm);label=(str(case['tb_wdl_stm']),case['claim_type'],str(n),str(arm));s=stats[label];s['cases']+=1;s['reached_threefold']+=r['child_threefold'];s['positive_cp']+=r['cp']>0;s['negative_cp']+=r['cp']<0;s['zero_cp']+=r['cp']==0;s['aligned']+=r['aligned'];s['bare_board_wdl_preserved']+=r['child_wdl_root_stm']==case['tb_wdl_stm'];s['nodes']+=r['nodes'];s['wall_seconds']+=r['wall_seconds']
   rows.append(dict(arm=arm,budget=n,**r))
 results.append(dict(id=case['id'],rows=rows));print('DONE',case['id'],flush=True)
(D/'report.json').write_text(json.dumps(dict(scope='EVAL_ONLY',manifest_sha=sha(M),engine_sha=sha(exe),results=results,stats={'|'.join(k):dict(v) for k,v in stats.items()},wall_seconds=time.monotonic()-start,keys=len(keys)),indent=2,sort_keys=True)+'\n')
(D/'eval-only-orbits.hex').write_text(''.join(k+'\n' for k in sorted(keys)));tb.close();print('COMPLETE',len(results),'KEYS',len(keys),'WALL',time.monotonic()-start)
