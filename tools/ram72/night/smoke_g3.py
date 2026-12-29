"""Actual gated candidate-specific smoke, only after separate direct quarantine approval.
No rows retained or training. All test FENs screened against known digests."""
import pathlib, json, time, sys, hashlib
import chess, chess.engine, numpy as np
from produce_night_selfplay import prefix_moves,digest_hit,telemetry
from verify_night_selfplay import sha,require
D=pathlib.Path(sys.argv[1]).resolve(); d=np.memmap(D/'known-all-digests.u64',dtype='<u8',mode='r')
net=D/'g3-e04.bnn'; assert sha(net)=='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
positions=[]
for i in range(98210000,98210100):
 b=chess.Board()
 for move in prefix_moves(i) or []:b.push_uci(move)
 if b.fullmove_number<5 or digest_hit(b,d):continue
 positions.append(b)
 if len(positions)>=12:break
assert len(positions)==12
results=[];start=time.monotonic()
with chess.engine.SimpleEngine.popen_uci([str(D/'build/blackthink-original')],timeout=20) as a, chess.engine.SimpleEngine.popen_uci([str(D/'build/blackthink-ram72')],timeout=20) as b:
 for e in (a,b): e.configure({"EvalFile":str(net),"Threads":1,"Hash":64})
 for budget in (10000,20000):
  for i,pos in enumerate(positions):
   p=a.play(pos,chess.engine.Limit(nodes=budget),game=f"{budget}-{i}",info=chess.engine.INFO_ALL)
   q=b.play(pos,chess.engine.Limit(nodes=budget),game=f"{budget}-{i}",info=chess.engine.INFO_ALL)
   n,cp,depth,aligned=telemetry(q.info,q.move,budget)
   require(n>=budget,"smoke node budget unexpectedly short")
   require(p.move==q.move and p.info["score"].pov(pos.turn).score(mate_score=32000)==q.info["score"].pov(pos.turn).score(mate_score=32000),"instrumentation changed results")
   require(cp==q.info["score"].pov(pos.turn).score(),"raw cp differs from score")
   results.append(dict(budget=budget,nodes=n,depth=depth,aligned=aligned,position_sha256=hashlib.sha256(pos.fen().encode()).hexdigest()))
out=dict(status="PASS",quarantine_owner="Sentinel_8d216818f8688191b4c054fb28a75653",tested=len(results),net_sha256=sha(net),orig_sha256=sha(D/'build/blackthink-original'),instrumented_sha256=sha(D/'build/blackthink-ram72'),known_digest_sha256=sha(D/'known-all-digests.u64'),elapsed=time.monotonic()-start,tests=results,scope="fresh known-exclusion screened technical positions only; no training rows; Linux source parity, not Windows binary equivalence")
(D/'smoke.json').write_text(json.dumps(out,indent=2))
print(json.dumps({k:v for k,v in out.items() if k!='tests'}));print("misaligned",sum(not x["aligned"] for x in results))
