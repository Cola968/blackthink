"""Bounded private overnight controller; no training or clear delivery.
Actual owner approval, known scope, smoke, and unique per-wave leases required.
Each complete shard independently replayed and filtered to quarantine BTD."""
import argparse,collections,datetime,fcntl,hashlib,json,os,resource,shutil,sqlite3,subprocess,sys,time
from pathlib import Path
import numpy as np
from verify_night_selfplay import game_rows,sha,require
D=Path(__file__).parent.resolve()
def dump(p,v):
 tmp=p.with_suffix(".tmp"); tmp.write_text(json.dumps(v,indent=2,sort_keys=True)+"\n");os.replace(tmp,p)
def check_batch(shards,out,db,digest,gate_sha):
 out.mkdir(exist_ok=False); counts=collections.Counter(); budget_counts=collections.Counter(); stats=collections.Counter(); handles={}; worker_receipts=[]
 try:
  with db:
   for run in shards:
    r=json.loads((run/'receipt.json').read_text());require(r["gate_sha256"]==gate_sha and r["status"]=="PRODUCED_QUARANTINE_ONLY","bad receipt")
    require(r["source_sha256"]==sha(D/'produce_night_selfplay.py'),"producer code receipt mismatch")
    b=r["budget"]; attempts=[json.loads(l) for l in (run/'attempts.jsonl').open()]
    require(len(attempts)==r["attempts"] and sum(x["nodes"] for x in attempts)==r["native_nodes"],"attempt receipt mismatch")
    require(r["terminal_games"]==sum(x["reason"]=="terminal" for x in attempts),"terminal count mismatch")
    accepted=0; raw=0;games=0; total_retained_nodes=0
    if r["terminal_games"]:
     require(sha(run/'games.jsonl')==r["ledger_sha256"],"ledger hash mismatch")
     att={x["gid"]:x for x in attempts if x["reason"]=="terminal"}
     for line in (run/'games.jsonl').open():
      g=json.loads(line); b2,gid,seed,split,rows,n,ph=game_rows(g)
      require(b==b2 and gid in att and att[gid]["seed"]==seed and att[gid]["nodes"]==n,"game/attempt linkage mismatch")
      db.execute("INSERT INTO games VALUES (?,?)",(gid,str(seed)));games+=1;raw+=len(rows);total_retained_nodes+=n
      for k,key,record,phase in rows:
       h=np.uint64(int.from_bytes(hashlib.sha256(k).digest()[:8],"little"));ix=int(np.searchsorted(digest,h))
       require(ix==len(digest) or h!=digest[ix],"selected known protected key")
       if db.execute("INSERT OR IGNORE INTO seen VALUES (?)",(k,)).rowcount==0:stats["dedup"]+=1;continue
       name=f"QUARANTINE-{split}-n{b}-{phase}.btd"
       if name not in handles:handles[name]=(out/name).open("xb")
       handles[name].write(record);counts[name]+=1;accepted+=1
     require(games==r["terminal_games"] and raw==r["candidates"],"ledger/candidate receipt mismatch")
    budget_counts[b]+=accepted;worker_receipts.append(dict(path=run.name,receipt_sha256=sha(run/"receipt.json"),budget=b,wall_seconds=r["wall_seconds"],nodes=r["native_nodes"],terminal_games=r["terminal_games"],accepted=accepted,candidates=r["candidates"],protected_rejected=r["protected_rejected"],misaligned=r["misaligned"]))
   for f in handles.values():f.flush();os.fsync(f.fileno());f.close()
   files={n:{"sha256":sha(out/n),"rows":c} for n,c in counts.items()}
   receipt=dict(status="VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY",counts=dict(counts),budgets=dict(budget_counts),dedup=stats["dedup"],files=files,workers=worker_receipts,authorization="Sentinel_8d216818f8688191b4c054fb28a75653")
   dump(out/"verified.json",receipt)
 finally:
  for f in handles.values():
   if not f.closed:f.close()
 return receipt
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--root",required=True);ap.add_argument("--gate-sha256",required=True);ap.add_argument("--stop-utc",required=True);ap.add_argument("--workers",type=int,choices=(4,6,8),default=6);a=ap.parse_args()
 root=Path(a.root).resolve();gate=root/'quarantine-gate-op3700.json';require(sha(gate)==a.gate_sha256,"gate hash mismatch");cfg=json.loads(gate.read_text());require(cfg["continuation_owner_message"]=="Sentinel_30eb04b21e848191b967ce84fe02272b","missing continuation");require(cfg["quarantine_owner_message"]=="Sentinel_8d216818f8688191b4c054fb28a75653" and cfg["quarantine_only"] is True and cfg["p0_pass"] is False,"quarantine scope mismatch")
 stop=datetime.datetime.fromisoformat(a.stop_utc).timestamp(); require(stop-time.time()<=36000,"deadline cap")
 lock=(root/"night-controller.lock").open("a");fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 n=a.workers; cpus=sorted(os.sched_getaffinity(0));require(len(cpus)>n,"reserve CPU for audit")
 dig=root/cfg["known_all_digests"]["path"];require(sha(dig)==cfg["known_all_digests"]["sha256"],"digest hash mismatch")
 digest=np.memmap(dig,dtype="<u8",mode="r")
 runroot=root/"runs";db=sqlite3.connect(root/"night-dedup.sqlite");db.execute("CREATE TABLE IF NOT EXISTS seen(k BLOB PRIMARY KEY) WITHOUT ROWID");db.execute("CREATE TABLE IF NOT EXISTS games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)")
 status_file=root/"night-status.json"; totals=collections.Counter()
 if status_file.exists():
  state=json.loads(status_file.read_text()); require(state["status"] in ("WAVE_COMPLETE","DEADLINE_COMPLETE"),"previous controller not cleanly terminal; do not blindly restart")
  totals.update({int(k):v for k,v in state["totals"].items()});w=state["next_wave"]
 else:
  w=0;rc=check_batch([runroot/f"scout-{i}" for i in range(4)],runroot/'scout-verified',db,digest,a.gate_sha256); totals.update({int(k):v for k,v in rc["budgets"].items()})
  dump(status_file,dict(status="WAVE_COMPLETE",next_wave=0,totals=dict(totals),scout_receipt=sha(runroot/'scout-verified/verified.json')))
 while time.time()<stop-90:
  require(shutil.disk_usage(root).free>=3*1024**3,"3GiB disk reserve; stop")
  # 2-minute first 6-core scale trial; subsequent 6-minute checkpoints
  seconds=int(min(120 if w==0 else 360,stop-time.time()-60));require(seconds>=30,"time left below minimum")
  folder=runroot/f"wave-{w:03d}";folder.mkdir(exist_ok=False)
  state=dict(status="WAVE_RUNNING",wave=w,next_wave=w,totals=dict(totals),workers=n,seconds=seconds,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),stop_utc=a.stop_utc)
  dump(status_file,state);procs=[];streams=[];start=time.monotonic()
  for i in range(n):
   b=10000 if i<n//2 else 20000;gid=3500000000+w*100000+i*10000;seed=202612300000000000+w*100000+i*10000
   stream=(folder/f"worker-{i}.log").open("xb");streams.append(stream)
   cmd=["taskset","-c",str(cpus[i]),"timeout",str(seconds+30)+"s",sys.executable,"-B",str(D/"produce_night_selfplay.py"),"--gate",str(gate),"--gate-sha256",a.gate_sha256,"--run-dir",str(folder/f"worker-{i}"),"--budget",str(b),"--seed-base",str(seed),"--game-id-base",str(gid),"--attempts","10000","--seconds",str(seconds)]
   procs.append(subprocess.Popen(cmd,stdout=stream,stderr=subprocess.STDOUT))
  codes=[p.wait() for p in procs]
  for stream in streams:stream.close()
  require(all(x==0 for x in codes),"worker failed; retain raw quarantine and stop")
  rc=check_batch([folder/f"worker-{i}" for i in range(n)],folder/"verified",db,digest,a.gate_sha256)
  counts={int(k):v for k,v in rc["budgets"].items()};totals.update(counts)
  state=dict(status="WAVE_COMPLETE",next_wave=w+1,totals=dict(totals),workers=n,last_wave=w,last_budget_counts=counts,last_wall_seconds=time.monotonic()-start,receipt_sha256=sha(folder/"verified/verified.json"),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),stop_utc=a.stop_utc)
  dump(status_file,state);print(json.dumps(state),flush=True);w+=1
 dump(status_file,dict(status="DEADLINE_COMPLETE",next_wave=w,totals=dict(totals),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope="QUARANTINE only; no training or clearance"))
 db.close()
if __name__=="__main__":
 require(resource.getrlimit(resource.RLIMIT_STACK)[0]>=64*1024*1024 or resource.getrlimit(resource.RLIMIT_STACK)[0]==resource.RLIM_INFINITY,"stack limit too low")
 main()
