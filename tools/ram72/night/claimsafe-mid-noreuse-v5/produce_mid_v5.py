"""Isolated MID V5 worker; same claimsafe trajectory/teacher/label policy."""
import argparse,collections,os,time,pathlib
import chess.engine,numpy as np
from gate_v2 import gate_load
from produce_claimsafe import run_trajectory
from produce_night_selfplay import digest_hit
from verify_night_selfplay import sha,require
from mid_v5_common import *
def main():
 p=argparse.ArgumentParser()
 for k in ("gate","gate-sha","plan","plan-sha","run-dir"):p.add_argument("--"+k,required=True)
 p.add_argument("--lane",type=int,required=True);a=p.parse_args()
 planp=pathlib.Path(a.plan);require(sha(planp)==a.plan_sha,"plan file hash");plan=load(planp);scope=plan["scope"]
 require(scope in("EVAL_ONLY","QUARANTINE_ONLY")and plan["gate_sha"]==a.gate_sha,"plan gate")
 cfg,checked=gate_load(a.gate,a.gate_sha,scope);mb=binding(cfg["known_all_digests"]["sha256"]);pr,rows,_=pool();require(cfg['engine']['sha256']==pr['engine_sha']and cfg['network']['sha256']==pr['net_sha'],'teacher identity')
 require(plan["binding"]==mb,"plan binding");assignment_check(plan,rows);ass=[x for x in plan["assignments"]if x["lane"]==a.lane];require(len(ass)==1,"lane absent");ass=ass[0]
 require(tuple(os.sched_getaffinity(0))==(ass["cpu"],),"worker CPU");b=ass["budget"];seconds=plan["seconds"];require(0<seconds<=360 and (scope!="EVAL_ONLY"or len(ass["sources"])<=3),"scope bounds")
 out=pathlib.Path(a.run_dir);require(out.parent.resolve()==planp.parent.resolve()and out.name==f"worker-{a.lane}","run path");out.mkdir(exist_ok=False);syncdir(out.parent)
 dig=np.memmap(checked("known_all_digests"),dtype="<u8",mode="r");require(len(dig)>0 and (dig[1:]>dig[:-1]).all(),"digest order")
 cnt=collections.Counter();nodes=0;attempts=0;start=time.monotonic()
 with chess.engine.SimpleEngine.popen_uci([str(checked("engine"))],timeout=20,setpgrp=False)as eng,(out/"all-trajectories.jsonl").open("xb")as logs,(out/"attempts.jsonl").open("xb")as fin,(out/"starts.jsonl").open("xb")as starts:
  engine_pid=eng.transport.get_pid();engine_ident=proc_identity(engine_pid);engine_pgid=engine_ident['pgid'];require(engine_pgid==os.getpgrp(),'engine group escape');eng.configure({"EvalFile":str(checked("network")),"Threads":1,"Hash":64})
  for i,s in enumerate(ass["sources"]):
   if time.monotonic()>=start+seconds:break
   z=source(ass,i,rows);board=chess.Board()
   for u in z["prefix"]:
    board.push(board.parse_uci(u))
    if board.ply()>=12:require(not digest_hit(board,dig),"protected prefix before query")
   gid=ass["game_id_base"]+i;seed=ass["seed_base"]+i
   rec=dict(index=i,gid=gid,seed=seed,source=identity(z),source_index=s["index"],budget=b,plan_sha=a.plan_sha);append(starts,rec)
   g=run_trajectory(eng,seed,gid,b,start+seconds,dig,z["prefix"],scope=scope)
   g["prefix_source"]=prefix_source(z);g["source_assignment"]=rec
   append(logs,g);kind=g["eligibility"];n=g["native_nodes"]
   append(fin,dict(rec,nodes=n,reason=kind));attempts+=1;nodes+=n;cnt[kind]+=1
   cnt["raw_candidates"]+=g["raw_candidate_count"];cnt["admitted_candidates"]+=g["admitted_candidate_count"];cnt["protected_rejected"]+=sum(x["protected_rejected"]for x in g["search"]);cnt["misaligned"]+=sum(not x["aligned"]for x in g["search"])
  eng.quit();engine_rc=eng.returncode.result(timeout=20);require(type(engine_rc)is int and engine_rc==0,'engine did not exit cleanly')
 # Receipt only after explicit graceful quit AND awaited zero exit, context shutdown and complete journals.
 receipt=dict(mid_binding=mb,schema="RAM72_CLAIMSAFE_WORKER_MIDV5",scope=scope,status="PRODUCED_CLAIMSAFE_MIDV5",gate_sha256=a.gate_sha,source_sha256=sha(pathlib.Path(__file__)),sources=cfg["sources"],budget=b,seed_base=ass["seed_base"],game_id_base=ass["game_id_base"],attempts=attempts,counts=dict(cnt),native_nodes=nodes,wall_seconds=time.monotonic()-start,ledger_sha256=sha(out/"all-trajectories.jsonl"),attempts_sha256=sha(out/"attempts.jsonl"),starts_sha256=sha(out/"starts.jsonl"),plan_sha=a.plan_sha,lane=a.lane,engine_context_closed=True,engine_pid=engine_pid,engine_pgid=engine_pgid,engine_start_ticks=engine_ident['start_ticks'],engine_returncode=engine_rc)
 durable(out/"receipt.json",receipt)
if __name__=="__main__":main()
