"""Versioned worker: all searched trajectories retained, exact claimsafe policy."""
import argparse,collections,json,os,time
from pathlib import Path
import chess,chess.engine,numpy as np
from gate_v2 import gate_load
from produce_claimsafe import run_trajectory
from produce_night_selfplay import prefix_moves
from verify_night_selfplay import sha,require,DEPTHS
def main():
 p=argparse.ArgumentParser()
 for k in ("gate","gate-sha256","run-dir"):p.add_argument("--"+k,required=True)
 for k in ("budget","seed-base","game-id-base","attempts","seconds"):p.add_argument("--"+k,type=int,required=True)
 p.add_argument("--scope",choices=("EVAL_ONLY","QUARANTINE_ONLY"),required=True);a=p.parse_args()
 cfg,checked=gate_load(a.gate,a.gate_sha256,a.scope)
 dig=np.memmap(checked("known_all_digests"),dtype="<u8",mode="r")
 require(len(dig)>0 and bool(np.all(dig[1:]>dig[:-1])),"invalid sorted digest")
 require(a.budget in DEPTHS and 0<a.attempts<=10000 and 0<a.seconds<=1800 and 0<=a.game_id_base and a.game_id_base+a.attempts<2**32,"bounded shard")
 out=Path(a.run_dir);out.mkdir(exist_ok=False);start=time.monotonic();counts=collections.Counter();nodes=0
 with chess.engine.SimpleEngine.popen_uci([str(checked("engine"))],timeout=20) as eng, (out/"all-trajectories.jsonl").open("x") as logs,(out/"attempts.jsonl").open("x") as attempts:
  eng.configure({"EvalFile":str(checked("network")),"Threads":1,"Hash":64})
  for i in range(a.attempts):
   if time.monotonic()>=start+a.seconds:break
   gid=a.game_id_base+i;seed=a.seed_base+i;prefix=prefix_moves(seed);g=None
   if prefix is not None:g=run_trajectory(eng,seed,gid,a.budget,start+a.seconds,dig,prefix,scope=a.scope)
   kind=g["eligibility"] if g else "TERMINAL_PREFIX";n=g["native_nodes"] if g else 0
   counts[kind]+=1;nodes+=n
   if g:
    logs.write(json.dumps(g,separators=(",",":"))+"\n");logs.flush();os.fsync(logs.fileno())
    counts["raw_candidates"]+=g["raw_candidate_count"];counts["admitted_candidates"]+=g["admitted_candidate_count"];counts["protected_rejected"]+=sum(x["protected_rejected"] for x in g["search"]);counts["misaligned"]+=sum(not x["aligned"] for x in g["search"])
   attempts.write(json.dumps(dict(gid=gid,seed=seed,nodes=n,reason=kind))+"\n");attempts.flush();os.fsync(attempts.fileno())
 receipt=dict(schema="RAM72_CLAIMSAFE_WORKER_V2",scope=a.scope,status="PRODUCED_CLAIMSAFE_V2",gate_sha256=a.gate_sha256,source_sha256=sha(__file__),sources=cfg["sources"],budget=a.budget,seed_base=a.seed_base,game_id_base=a.game_id_base,attempts=sum(counts[k] for k in ("NATURAL_ELIGIBLE","HELD_AMBIGUOUS","UNRESOLVED_REJECT","TERMINAL_PREFIX")),counts=dict(counts),native_nodes=nodes,wall_seconds=time.monotonic()-start,ledger_sha256=sha(out/"all-trajectories.jsonl"),attempts_sha256=sha(out/"attempts.jsonl"))
 (out/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
