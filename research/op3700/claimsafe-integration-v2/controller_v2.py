"""Isolated controller V2, no automatic live deployment. Fail-closed verification."""
import argparse,collections,datetime,fcntl,hashlib,json,os,resource,shutil,sqlite3,subprocess,sys,time,tempfile
from pathlib import Path
import chess,numpy as np
from verify_night_selfplay import game_rows,sha,require,orbit
from verify_claimsafe import verify
from gate_v2 import gate_load
from run_quarantine_op3700 import dump
from produce_night_selfplay import prefix_moves,digest_hit
D=Path(__file__).parent.resolve()
def check_batch(shards,out,db,digest,gate_sha,cfg,scope):
 require(not out.exists(),"output exists")
 counts=collections.Counter();budget_counts=collections.Counter();stats=collections.Counter();handles={};worker_receipts=[];ids=set();seeds=set();evalkeys=set()
 with tempfile.TemporaryDirectory(prefix="claimsafe-stage-",dir=out.parent) as temp:
  stage=Path(temp)
  try:
   with db:
    for run in shards:
     r=json.loads((run/'receipt.json').read_text())
     require(r["schema"]=="RAM72_CLAIMSAFE_WORKER_V2" and r["scope"]==scope and r["gate_sha256"]==gate_sha and r["status"]=="PRODUCED_CLAIMSAFE_V2","bad receipt")
     require(r["sources"]==cfg["sources"] and r["source_sha256"]==sha(D/'produce_v2.py'),"source receipt mismatch")
     b=r["budget"];require(b in (10000,20000),"bad budget")
     require(sha(run/'attempts.jsonl')==r["attempts_sha256"] and sha(run/'all-trajectories.jsonl')==r["ledger_sha256"],"ledger/attempt hash mismatch")
     att=[json.loads(l) for l in (run/'attempts.jsonl').open()]
     require(len(att)==r["attempts"] and sum(x["nodes"] for x in att)==r["native_nodes"],"attempt receipt mismatch")
     lookup={};worker=collections.Counter()
     for i,a in enumerate(att):
      gid=a["gid"];seed=a["seed"];require(gid==r["game_id_base"]+i and seed==r["seed_base"]+i and gid not in ids and seed not in seeds,"nonunique attempt ID/range")
      require(not db.execute("SELECT 1 FROM games WHERE gid=? OR seed=?",(gid,str(seed))).fetchone(),"prior eligible ID/seed reused")
      ids.add(gid);seeds.add(seed);worker[a["reason"]]+=1
      if a["reason"]=="TERMINAL_PREFIX":require(prefix_moves(seed) is None and a["nodes"]==0,"invalid prefix rejection")
      else:lookup[gid]=a
     accepted=0
     for line in (run/'all-trajectories.jsonl').open():
      g=json.loads(line);gid=g["game_id"];a=lookup.pop(gid,None);require(a is not None and g["seed"]==a["seed"] and g["budget"]==b and g["prefix"]==prefix_moves(g["seed"]) and a["nodes"]==g["native_nodes"] and a["reason"]==g["eligibility"],"trajectory/attempt mismatch")
      v=verify(g,scope=scope)
      worker["raw_candidates"]+=v["raw_candidates"];worker["admitted_candidates"]+=v["admitted_candidates"];worker["protected_rejected"]+=sum(x["protected_rejected"] for x in g["search"]);worker["misaligned"]+=sum(not x["aligned"] for x in g["search"])
      board=chess.Board()
      if scope=="EVAL_ONLY":evalkeys.add(orbit(board))
      for u in g["prefix"]:
       board.push_uci(u)
       if scope=="EVAL_ONLY":evalkeys.add(orbit(board))
      for m in g["search"]:
       if m["sel"]:require(not digest_hit(board,digest),"selected protected key")
       if m["protected_rejected"]:require(digest_hit(board,digest),"false protected rejection")
       board.push_uci(m["uci"])
       if scope=="EVAL_ONLY":evalkeys.add(orbit(board))
      if v["status"]!="NATURAL_ELIGIBLE":
       require(v["admitted_candidates"]==0,"held/unresolved row leak");continue
      _,_,seed,split,rows,_,_=game_rows(g)
      db.execute("INSERT INTO games VALUES (?,?)",(gid,str(seed)))
      for k,key,record,phase in rows:
       if db.execute("INSERT OR IGNORE INTO seen VALUES (?)",(k,)).rowcount==0:stats["dedup"]+=1;continue
       name=f"{'EVAL_ONLY' if scope=='EVAL_ONLY' else 'QUARANTINE'}-{split}-n{b}-{phase}.btd"
       if name not in handles:handles[name]=(stage/name).open("xb")
       handles[name].write(record);counts[name]+=1;accepted+=1
     require(not lookup and dict(+worker)=={k:n for k,n in r["counts"].items() if n},"worker complete accounting mismatch")
     budget_counts[b]+=accepted;stats.update(worker)
     worker_receipts.append(dict(path=run.name,receipt_sha256=sha(run/"receipt.json"),budget=b,wall_seconds=r["wall_seconds"],nodes=r["native_nodes"],terminal_games=worker["NATURAL_ELIGIBLE"]+worker["HELD_AMBIGUOUS"],accepted=accepted,candidates=worker["admitted_candidates"],counts=dict(worker)))
    for f in handles.values():f.flush();os.fsync(f.fileno());f.close()
    files={n:{"sha256":sha(stage/n),"rows":c} for n,c in counts.items()}
    if scope=="EVAL_ONLY":(stage/"eval-only-orbits.hex").write_text("".join(k.hex()+"\n" for k in sorted(evalkeys)))
    receipt=dict(schema="RAM72_CLAIMSAFE_VERIFIED_V2",status="VERIFIED_EVAL_ONLY" if scope=="EVAL_ONLY" else "VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY",gate_sha256=gate_sha,sources=cfg["sources"],counts=dict(counts),budgets=dict(budget_counts),dedup=stats["dedup"],policy_counts=dict(stats),files=files,workers=worker_receipts,authorization="Sentinel_8d216818f8688191b4c054fb28a75653")
    dump(stage/"verified.json",receipt)
    # No partial published BTD on failed verification. Publish only verified whole batch.
    stage.rename(out)
  finally:
   for f in handles.values():
    if not f.closed:f.close()
 return receipt
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--root",required=True);ap.add_argument("--gate",required=True);ap.add_argument("--gate-sha256",required=True);ap.add_argument("--stop-utc",required=True);ap.add_argument("--workers",type=int,choices=(4,6,8),default=6);a=ap.parse_args()
 root=Path(a.root).resolve();gate=Path(a.gate).resolve();require(gate.parent==root,"gate root mismatch");cfg,checked=gate_load(gate,a.gate_sha256,"QUARANTINE_ONLY");stop=datetime.datetime.fromisoformat(a.stop_utc).timestamp();require(0<stop-time.time()<=36000,"deadline cap")
 lock=(root/"night-controller.lock").open("a");fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 n=a.workers;cpus=sorted(os.sched_getaffinity(0));require(len(cpus)>n,"reserve audit CPU")
 digest=np.memmap(checked("known_all_digests"),dtype="<u8",mode="r")
 require(len(digest)>0 and bool(np.all(digest[1:]>digest[:-1])),"invalid digest order")
 runroot=root/"runs";db=sqlite3.connect(root/"night-dedup.sqlite");status_file=root/"night-status.json"
 require(status_file.exists(),"cannot bootstrap V2 on unknown state")
 state=json.loads(status_file.read_text());require(state["status"] in ("WAVE_COMPLETE","DEADLINE_COMPLETE"),"previous controller not cleanly terminal")
 totals=collections.Counter({int(k):v for k,v in state["totals"].items()});w=state["next_wave"]
 while time.time()<stop-90:
  require(shutil.disk_usage(root).free>=3*1024**3,"3GiB disk reserve")
  seconds=int(min(360,stop-time.time()-60));require(seconds>=30,"time below minimum")
  folder=runroot/f"wave-{w:03d}";folder.mkdir(exist_ok=False)
  state=dict(status="WAVE_RUNNING",wave=w,next_wave=w,totals=dict(totals),workers=n,seconds=seconds,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),stop_utc=a.stop_utc,controller="CLAIMSAFE_V2",gate_sha256=a.gate_sha256);dump(status_file,state)
  procs=[];streams=[];start=time.monotonic()
  for i in range(n):
   b=10000 if i<n//2 else 20000;gid=3500000000+w*100000+i*10000;seed=202612300000000000+w*100000+i*10000
   stream=(folder/f"worker-{i}.log").open("xb");streams.append(stream)
   cmd=["taskset","-c",str(cpus[i]),"timeout",str(seconds+30)+"s",sys.executable,"-B",str(D/"produce_v2.py"),"--gate",str(gate),"--gate-sha256",a.gate_sha256,"--run-dir",str(folder/f"worker-{i}"),"--budget",str(b),"--seed-base",str(seed),"--game-id-base",str(gid),"--attempts","10000","--seconds",str(seconds),"--scope","QUARANTINE_ONLY"]
   procs.append(subprocess.Popen(cmd,stdout=stream,stderr=subprocess.STDOUT))
  codes=[p.wait() for p in procs]
  for stream in streams:stream.close()
  require(all(x==0 for x in codes),"worker failed; retain raw and stop")
  rc=check_batch([folder/f"worker-{i}" for i in range(n)],folder/"verified",db,digest,a.gate_sha256,cfg,"QUARANTINE_ONLY")
  counts={int(k):v for k,v in rc["budgets"].items()};totals.update(counts)
  state=dict(status="WAVE_COMPLETE",next_wave=w+1,totals=dict(totals),workers=n,last_wave=w,last_budget_counts=counts,last_wall_seconds=time.monotonic()-start,receipt_sha256=sha(folder/"verified/verified.json"),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),stop_utc=a.stop_utc,controller="CLAIMSAFE_V2",gate_sha256=a.gate_sha256);dump(status_file,state);print(json.dumps(state),flush=True);w+=1
 dump(status_file,dict(status="DEADLINE_COMPLETE",next_wave=w,totals=dict(totals),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope="QUARANTINE only; no training or clearance",controller="CLAIMSAFE_V2",gate_sha256=a.gate_sha256));db.close()
if __name__=="__main__":
 require(resource.getrlimit(resource.RLIMIT_STACK)[0]>=64*1024*1024 or resource.getrlimit(resource.RLIMIT_STACK)[0]==resource.RLIM_INFINITY,"stack limit too low")
 main()
