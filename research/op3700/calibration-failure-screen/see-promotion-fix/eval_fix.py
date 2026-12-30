"""Own same-build OFF/promotion fallback A/B fixed nodes, no match/training."""
import json,re,logging,subprocess,time,math,statistics
from pathlib import Path
import chess,chess.engine
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();P=D.parent;H=P.parent.parent/'night/handover-g3';M=P/'diagnostic-manifest.json'
assert sha(M)=='28bb9b308ac3f11fcb02a49098e254711859c4634a900e303c72205f0f152a0d'
m=json.loads(M.read_text());cfg=json.loads((H/'quarantine-gate-op3700.json').read_text());net=H/cfg['network']['path'];assert sha(net)==cfg['network']['sha256']
exe={'BASE':D/'blackthink-see-base','FIX':D/'blackthink-see-promo','STATS':D/'blackthink-see-stats'}
assert sha(exe['FIX'])=='11b4ce0416d849d5b41d340e0888a9f19c30b930ab1ed0b519e0eae1a64d2142'
logging.basicConfig(filename=D/'uci-eval.log',filemode='w',level=logging.DEBUG)
keys=set();results=[];start=time.monotonic()
def replay(c):
 b=chess.Board()
 for u in c['history']:b.push_uci(u)
 assert b.fen()==c['root_fen'];return b
def run(b,n,arm,forced=None,tag=''):
 with chess.engine.SimpleEngine.popen_uci([str(exe[arm])],timeout=20) as e:
  e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
  t=time.monotonic();r=e.play(b,chess.engine.Limit(nodes=n),root_moves=None if forced is None else [chess.Move.from_uci(forced)],info=chess.engine.INFO_ALL);elapsed=time.monotonic()-t
  actual,cp,dep,aligned=telemetry(r.info,r.move,n);assert r.move in b.legal_moves and (forced is None or r.move.uci()==forced)
  pv=r.info.get('pv',[]);q=b.copy();keys.add(orbit(b).hex())
  for z in pv:assert z in q.legal_moves;q.push(z);keys.add(orbit(q).hex())
  q=b.copy();q.push(r.move);keys.add(orbit(q).hex())
  row=dict(tag=tag,arm=arm,budget=n,nodes=actual,cp_stm=cp,white_cp=cp if b.turn else -cp,depth=dep,aligned=aligned,played=r.move.uci(),pv=[z.uci() for z in pv],wall=elapsed,forced=forced or 'free')
  results.append(row);return row
c=m['passer_loss'][0];root=replay(c);after=root.copy();after.push_uci(c['actual_g3_move']);grand=after.copy();grand.push_uci(c['actual_opponent_reply'])
for n in (20000,200000,1000000):
 for tag,b,move in [('325_WHITE',root,'g7g8q'),('325_BLACK',after,'c8g8')]:
  for forced in (None,move):
   for arm in ('BASE','FIX'):run(b,n,arm,forced,tag)
for arm in ('BASE','FIX'):run(grand,200000,arm,None,'325_AFTER_CAPTURE')
mix=m['passer_loss']+m['passer_draw_control']+m['queen_quiet_loss']
# deterministic alternated run order by index to reduce time bias
for i,c in enumerate(mix):
 b=replay(c)
 for arm in (('BASE','FIX') if i%2==0 else ('FIX','BASE')):run(b,200000,arm,None,'MIX_'+str(c['idx']))
# Separate instrumented frequency only; not used for NPS. Logs stderr contains thread stats.
for c in mix:
 b=replay(c);run(b,200000,'STATS',None,'MIX_'+str(c['idx']))
out=dict(scope='EVAL_ONLY',binaries={k:sha(v) for k,v in exe.items()},manifest_sha=sha(M),queries=len(results),nodes=sum(r['nodes'] for r in results),wall_seconds=time.monotonic()-start,results=results,keys=len(keys))
(D/'eval-results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');(D/'eval-only-orbits.hex').write_text(''.join(k+'\n' for k in sorted(keys)))
print('queries',len(results),'nodes',out['nodes'],'wall',out['wall_seconds'],'keys',len(keys))
for x in results:
 if x['tag'].startswith('325'):print(x['tag'],x['budget'],x['arm'],x['forced'],x['played'],x['white_cp'],x['depth'],x['aligned'])
