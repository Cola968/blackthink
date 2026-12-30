"""Actual AG03 v3 UCI forced clock-boundary queries, EVAL_ONLY; no live host calls."""
import json,logging,time
from pathlib import Path
import chess,chess.engine
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();P=D.parent;N=P.parents[1];H=N/'handover-g3'
cfg=json.loads((H/'quarantine-gate-op3700.json').read_text());exe=Path('/tmp/AG03-G3-CLAIM-20261230-v3/blackthink-claim-ram72');net=H/cfg['network']['path']
assert sha(exe)=='d8cb405cdf43aae335f2ec33141ef2b6e2898d64e427c80225de8aad16696f3f' and sha(net)==cfg['network']['sha256']
logging.basicConfig(filename=D/'uci-clock.log',filemode='w',level=logging.DEBUG)
keys=set();results=[]
for name,fen,move in [
 ('reached50','8/8/8/8/8/8/4k3/R5K1 w - - 99 50','a1a2'),
 ('mate100','7k/5Q2/6K1/8/8/8/8/8 w - - 99 50','f7g7')]:
 b=chess.Board(fen);m=b.parse_uci(move);assert m in b.legal_moves and not b.outcome(claim_draw=False)
 q=b.copy();q.push(m);assert q.halfmove_clock==100
 assert q.is_fifty_moves() if name=='reached50' else q.is_checkmate()
 for arm in (0,2):
  with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as e:
   e.configure({'EvalFile':str(net),'Threads':1,'Hash':64,'ClaimDraw':arm})
   r=e.play(b,chess.engine.Limit(nodes=20000),root_moves=[m],info=chess.engine.INFO_ALL)
   actual,cp,dep,aligned=telemetry(r.info,r.move,20000);assert r.move==m
   keys.add(orbit(b).hex());keys.add(orbit(q).hex());z=b.copy()
   for mv in r.info.get('pv',[]):
    assert mv in z.legal_moves;z.push(mv);keys.add(orbit(z).hex())
   assert (cp==0 if name=='reached50' else cp>=31990),(name,arm,cp)
   results.append(dict(fixture=name,fen=fen,forced=move,arm=arm,nodes=actual,cp=cp,depth=dep,aligned=aligned,child_fen=q.fen(),child_natural=(q.outcome(claim_draw=False).termination.name if q.outcome(claim_draw=False) else None),child_fifty=q.is_fifty_moves(),child_mate=q.is_checkmate()))
(D/'clock-report.json').write_text(json.dumps(dict(scope='EVAL_ONLY',results=results,status='PASS'),indent=2)+'\n');(D/'clock-eval-only.hex').write_text(''.join(k+'\n' for k in sorted(keys)));print('PASS',len(results))
