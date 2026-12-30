"""Counter-only synthetic FEN changes on an already-protected position."""
import json
from pathlib import Path
import chess,chess.engine,logging
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).parent
logging.basicConfig(filename=D/"uci-clock.log",filemode="w",level=logging.DEBUG)
N=D.parents[1];H=N/'handover-g3';P=N.parent/'endgame/claimsafe-generator'
cfg=json.loads((H/'quarantine-gate-op3700.json').read_text());first=json.loads((D/'report.json').read_text())['cases'][0];rows=[]
for count in (98,99,100,149,150):
 b=chess.Board(first['root_fen']);b.halfmove_clock=count
 assert orbit(b).hex() in set((P/'eval-only-orbits.hex').read_text().splitlines())
 with chess.engine.SimpleEngine.popen_uci([str(H/cfg['engine']['path'])],timeout=20) as eng:
  eng.configure({'EvalFile':str(H/cfg['network']['path']),'Threads':1,'Hash':64})
  ans=eng.play(b,chess.engine.Limit(nodes=10000),info=chess.engine.INFO_ALL);assert ans.move in b.legal_moves
  n,cp,dep,aligned=telemetry(ans.info,ans.move,10000)
 o=b.outcome(claim_draw=False);row=dict(halfmove=count,fen=b.fen(),legal_fifty_claim=b.can_claim_fifty_moves(),current_fifty=b.is_fifty_moves(),mandatory=o.termination.name if o else None,bestmove=ans.move.uci(),score=cp,completed_depth=dep,aligned=aligned,nodes=n)
 rows.append(row)
(D/'clock-report.json').write_text(json.dumps({'scope':'EVAL_ONLY_COUNTER_FIXTURES','all_keys_previously_protected':True,'rows':rows},indent=2)+'\n')
print(json.dumps(rows,indent=2))
