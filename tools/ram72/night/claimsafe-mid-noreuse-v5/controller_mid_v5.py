"""Isolated MID V5 no-reuse controller. Root lease only. No automatic recovery of ambiguous state."""
import argparse,collections,datetime,fcntl,os,resource,shutil,sqlite3,subprocess,sys,time,pathlib
import chess,numpy as np
from verify_night_selfplay import game_rows,sha,require,orbit
from verify_claimsafe import verify
from gate_v2 import gate_load
from produce_night_selfplay import digest_hit
from mid_v5_common import *
def dbinit(db):
 db.execute("PRAGMA synchronous=FULL")
 db.execute("CREATE TABLE IF NOT EXISTS mid_v5_consumed(budget INTEGER NOT NULL,source_gid INTEGER NOT NULL,orbit TEXT NOT NULL,plan_sha TEXT NOT NULL,PRIMARY KEY(budget,source_gid),UNIQUE(budget,orbit))")
 db.execute("CREATE TABLE IF NOT EXISTS mid_v5_commits(wave INTEGER PRIMARY KEY,plan_sha TEXT NOT NULL UNIQUE,receipt_sha TEXT NOT NULL,status_json TEXT NOT NULL)")
 db.commit()
def used(db,rows):
 ans={10000:set(),20000:set()};gidmap={int(x["gid"]):x["feature_orbit"]for x in rows};orbmap={x["feature_orbit"]:int(x["gid"])for x in rows}
 for b,g,o in db.execute("SELECT budget,source_gid,orbit FROM mid_v5_consumed"):
  require(b in ans and (g not in gidmap or gidmap[g]==o)and(o not in orbmap or orbmap[o]==g),"source identity changed between pools")
  ans[b].add((g,o))
 return ans
def group_members(pgid):
 result=[]
 for p in pathlib.Path("/proc").iterdir():
  if not p.name.isdigit():continue
  try:t=(p/"stat").read_text();f=t[t.rindex(")")+2:].split();group=int(f[2])
  except (FileNotFoundError,ProcessLookupError):continue
  except (PermissionError,ValueError,IndexError):raise RuntimeError('cannot prove process-group emptiness')
  if group==pgid:result.append(int(p.name))
 return result
def run_workers(folder,planp,plan,gate,gate_sha):
 procs=[];streams=[];failed=False;inv=[]
 try:
  for a in plan["assignments"]:
   lane=a["lane"];log=folder/f"worker-{lane}.log";f=log.open("xb");streams.append(f)
   cmd=["taskset","-c",str(a["cpu"]),"timeout","--kill-after=10s",str(plan["seconds"]+30)+"s",sys.executable,"-B",str(D/"produce_mid_v5.py"),"--gate",str(gate),"--gate-sha",gate_sha,"--plan",str(planp),"--plan-sha",sha(planp),"--run-dir",str(folder/f"worker-{lane}"),"--lane",str(lane)]
   ip=folder/f"spawn-intent-{lane}.json";rp=folder/f"spawn-receipt-{lane}.json";durable(ip,dict(lane=lane,plan_sha=sha(planp),cmd=cmd,start_new_session=True))
   sub=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,start_new_session=True);procs.append((lane,sub))
   ident=proc_identity(sub.pid);require(ident["pid"]==ident["pgid"] and ident["start_ticks"]>0,"timeout group identity")
   durable(rp,dict(lane=lane,plan_sha=sha(planp),intent_sha=sha(ip),identity=ident));inv.append(dict(lane=lane,identity=ident,cmd=cmd,intent_sha=sha(ip),spawn_receipt_sha=sha(rp)))
  durable(folder/"workers-started.json",dict(workers=inv))
 except Exception:failed=True
 finally:
  # On a partial launch, wait only own already spawned bounded workers; never silently restart.
  results=[]
  for lane,p in procs:
   code=p.wait();survivors=group_members(p.pid);ident=next((x['identity']for x in inv if x['lane']==lane),None);results.append(dict(lane=lane,identity=ident,exit=code,group_survivors=survivors))
  for f in streams:f.close()
  durable(folder/"workers-ended.json",dict(results=results,launch_failed=failed,all_worker_groups_empty=all(not x["group_survivors"]for x in results)))
 require(not failed and len(procs)==len(plan["assignments"])and all(x["exit"]==0 and not x["group_survivors"]for x in results),"worker failure/survivor; raw and full reservations held; no restart")
def check_batch(folder,planp,plan,db,digest,gate_sha,cfg,scope,prior_status):
 stage=folder/"verified-staged";out=folder/"verified";require(not stage.exists()and not out.exists(),"stage exists")
 stage.mkdir();syncdir(folder);counts=collections.Counter();budget_counts=collections.Counter();stats=collections.Counter();handles={};worker_receipts=[];ids=set();seeds=set();evalkeys=set();_,rows,_=pool();ps=sha(planp);assignment_check(plan,rows);before=used(db,rows)
 status=None;consumed=collections.defaultdict(set);started=load(folder/'workers-started.json');ended=load(folder/'workers-ended.json');identities=spawn_inventory(plan,folder,started,ended);prior_games=db.execute('SELECT count(*) FROM games').fetchone()[0]
 try:
  with db:
   for ass in plan["assignments"]:
    run=folder/f"worker-{ass['lane']}";r=load(run/"receipt.json");b=ass["budget"]
    require(r["schema"]=="RAM72_CLAIMSAFE_WORKER_MIDV5" and r["scope"]==scope and r["gate_sha256"]==gate_sha and r["status"]=="PRODUCED_CLAIMSAFE_MIDV5" and r["plan_sha"]==ps and r["lane"]==ass["lane"]and r["engine_context_closed"] is True and r['engine_pgid']==identities[ass['lane']]['pgid'] and r['engine_pid']>0 and r['engine_start_ticks']>0 and type(r['engine_returncode'])is int and r['engine_returncode']==0,"worker receipt binding")
    require(r["sources"]==cfg["sources"] and r["source_sha256"]==sha(D/"produce_mid_v5.py") and r["mid_binding"]==plan["binding"] and r["budget"]==b and r["game_id_base"]==ass["game_id_base"]and r["seed_base"]==ass["seed_base"],"worker source binding")
    require(sha(run/"attempts.jsonl")==r["attempts_sha256"]and sha(run/"all-trajectories.jsonl")==r["ledger_sha256"]and sha(run/"starts.jsonl")==r["starts_sha256"],"journal hashes")
    starts=[json.loads(l)for l in(run/"starts.jsonl").open()];att=[json.loads(l)for l in(run/"attempts.jsonl").open()]
    begun=journals(ass,starts,att,ps,rows);require(not begun&before[b]and not begun&consumed[b],"prior source reuse");consumed[b].update(begun)
    require(len(att)==r["attempts"] and sum(x["nodes"]for x in att)==r["native_nodes"],"attempt receipt")
    lookup={};worker=collections.Counter()
    for i,a in enumerate(att):
     gid=a["gid"];seed=a["seed"];require(gid not in ids and seed not in seeds and not db.execute("SELECT 1 FROM games WHERE gid=? OR seed=?",(gid,str(seed))).fetchone(),"prior eligible generated ID/seed reused")
     ids.add(gid);seeds.add(seed);worker[a["reason"]]+=1;lookup[gid]=a
     sg,so=a["source"];db.execute("INSERT INTO mid_v5_consumed VALUES (?,?,?,?)",(b,sg,so,ps))
    accepted=0
    for j,line in enumerate((run/"all-trajectories.jsonl").open()):
     g=json.loads(line);gid=g["game_id"];a=lookup.pop(gid,None);require(a is not None and j<len(att) and gid==att[j]['gid'],"unmatched/out-of-order trajectory")
     z=source(ass,a["index"],rows)
     require(g["source_assignment"]==starts[a["index"]] and g["seed"]==a["seed"] and g["budget"]==b and g["prefix"]==z["prefix"]and a["nodes"]==g["native_nodes"] and a["reason"]==g["eligibility"] and g["prefix_source"]==prefix_source(z),"trajectory/attempt/source mismatch")
     v=verify(g,scope=scope)
     worker["raw_candidates"]+=v["raw_candidates"];worker["admitted_candidates"]+=v["admitted_candidates"];worker["protected_rejected"]+=sum(x["protected_rejected"]for x in g["search"]);worker["misaligned"]+=sum(not x["aligned"]for x in g["search"])
     board=chess.Board()
     if scope=="EVAL_ONLY":evalkeys.add(orbit(board))
     for u in g["prefix"]:
      board.push_uci(u)
      if board.ply()>=12:require(not digest_hit(board,digest),"protected mid prefix root/path")
      if scope=="EVAL_ONLY":evalkeys.add(orbit(board))
     for m in g["search"]:
      if m["sel"]:require(not digest_hit(board,digest),"selected protected key")
      if m["protected_rejected"]:require(digest_hit(board,digest),"false protected rejection")
      board.push_uci(m["uci"])
      if scope=="EVAL_ONLY":evalkeys.add(orbit(board))
     if v["status"]!="NATURAL_ELIGIBLE":require(v["admitted_candidates"]==0,"held/unresolved row leak");continue
     _,_,seed,split,data,_,_=game_rows(g);db.execute("INSERT INTO games VALUES (?,?)",(gid,str(seed)))
     for k,key,record,phase in data:
      if db.execute("INSERT OR IGNORE INTO seen VALUES (?)",(k,)).rowcount==0:stats["dedup"]+=1;continue
      name=f"{'EVAL_ONLY'if scope=='EVAL_ONLY'else'QUARANTINE'}-{split}-n{b}-{phase}.btd"
      if name not in handles:handles[name]=(stage/name).open("xb")
      handles[name].write(record);counts[name]+=1;accepted+=1
    require(not lookup and dict(+worker)=={k:n for k,n in r["counts"].items()if n},"worker complete accounting mismatch")
    budget_counts[b]+=accepted;stats.update(worker)
    worker_receipts.append(dict(path=run.name,receipt_sha256=sha(run/"receipt.json"),budget=b,wall_seconds=r["wall_seconds"],nodes=r["native_nodes"],terminal_games=worker["NATURAL_ELIGIBLE"]+worker["HELD_AMBIGUOUS"],accepted=accepted,candidates=worker["admitted_candidates"],counts=dict(worker),reserved=len(ass["sources"]),attempts=len(att),source_gids=[s["source"][0]for s in starts],unstarted=len(ass["sources"])-len(att)))
   for f in handles.values():f.flush();os.fsync(f.fileno());f.close()
   files={n:{"sha256":sha(stage/n),"rows":c}for n,c in counts.items()}
   if scope=="EVAL_ONLY":
    with(stage/"eval-only-orbits.hex").open("xb")as f:f.write("".join(k.hex()+"\n"for k in sorted(evalkeys)).encode());f.flush();os.fsync(f.fileno())
   require(stats["admitted_candidates"]-stats["dedup"]==sum(counts.values()),"row conservation")
   coverage={str(b):len({tuple(identity(x))for x in rows}&(before[b]|consumed[b]))for b in(10000,20000)}
   receipt=dict(mid_binding=plan["binding"],schema="RAM72_CLAIMSAFE_VERIFIED_MIDV5",status="VERIFIED_EVAL_ONLY"if scope=="EVAL_ONLY"else"VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY",gate_sha256=gate_sha,sources=cfg["sources"],counts=dict(counts),budgets=dict(budget_counts),dedup=stats["dedup"],policy_counts=dict(stats),files=files,workers=worker_receipts,authorization="Sentinel_8d216818f8688191b4c054fb28a75653",plan_sha=ps,worker_start_receipt_sha=sha(folder/"workers-started.json"),worker_end_receipt_sha=sha(folder/"workers-ended.json"),pool_count=len(rows),source_coverage_by_budget=coverage)
   if scope=="EVAL_ONLY":receipt["eval_only_orbits_sha"]=sha(stage/"eval-only-orbits.hex")
   durable(stage/"verified.json",receipt);rh=sha(stage/"verified.json");syncdir(stage)
   totals=collections.Counter({int(k):v for k,v in prior_status["totals"].items()});totals.update(budget_counts)
   status=dict(status="WAVE_COMPLETE",next_wave=plan["wave"]+1,last_wave=plan["wave"],totals=dict(totals),workers=len(plan["assignments"]),last_budget_counts=dict(budget_counts),receipt_sha256=rh,plan_sha256=ps,controller="CLAIMSAFE_V2",variant="RAM72_MID_V5_NOREUSE",gate_sha256=gate_sha,source_coverage_by_budget=coverage,scope=scope)
   require(db.execute("SELECT count(*) FROM seen").fetchone()[0]==sum(totals.values()) and db.execute('SELECT count(*) FROM games').fetchone()[0]==prior_games+stats['NATURAL_ELIGIBLE'],"DB/row/game totals")
   db.execute("INSERT INTO mid_v5_commits VALUES (?,?,?,?)",(plan["wave"],ps,rh,canonical(status).decode()))
  # Marker committed in SAME transaction as games/seen/consumed. No final publication before commit.
  marker=db.execute("SELECT plan_sha,receipt_sha,status_json FROM mid_v5_commits WHERE wave=?",(plan["wave"],)).fetchone();require(marker==(ps,rh,canonical(status).decode()),"commit marker")
  stage.rename(out);syncdir(folder)
 finally:
  for f in handles.values():
   if not f.closed:f.close()
 return status,receipt
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def stop_requested(path,lease_sha):
 if not path.exists():return False
 require(load(path)=={"lease_sha256":lease_sha,"action":"STOP_AFTER_WAVE"},"invalid boundary stop request");return True
def terminal(root,state,gate_sha,reason):
 x=dict(state,status=reason,updated_utc=now(),gate_sha256=gate_sha,scope="QUARANTINE_ONLY_NO_TRAINING",no_active_workers=True)
 durable(root/"night-status.json",x,replace=True);print(json.dumps(x),flush=True)
def main():
 ap=argparse.ArgumentParser()
 for k in("root","gate","gate-sha","lease","lease-sha","stop-utc"):ap.add_argument("--"+k,required=True)
 ap.add_argument("--smoke-out");a=ap.parse_args();root=pathlib.Path(a.root).resolve();gate=pathlib.Path(a.gate).resolve();leasep=pathlib.Path(a.lease).resolve();require(sha(leasep)==a.lease_sha,"root lease hash")
 lease=load(leasep);scope="EVAL_ONLY"if a.smoke_out else"QUARANTINE_ONLY"
 require(lease["status"]=="ROOT_GRANT_MID_V5_NO_TRAINING"and lease["scope"]==scope and lease["gate_sha"]==a.gate_sha and lease["stop_utc"]==a.stop_utc and gate.parent==root,"lease scope/gate")
 cfg,checked=gate_load(gate,a.gate_sha,scope);mb=binding(cfg["known_all_digests"]["sha256"]);pr,rows,_=pool();require(cfg['engine']['sha256']==pr['engine_sha']and cfg['network']['sha256']==pr['net_sha'],'teacher identity')
 require(lease["pool_receipt_sha"]==mb["pool_receipt_sha"]and lease["variant_sha"]==mb["variant_manifest_sha"],"lease input hashes")
 cpus=lease["worker_cpus"];require(sorted(os.sched_getaffinity(0))==sorted(set(cpus+lease["verifier_cpus"]))and len(cpus)==len(set(cpus))and not set(cpus)&set(lease["verifier_cpus"]),"lease affinity")
 stop=datetime.datetime.fromisoformat(a.stop_utc).timestamp();require(0<stop-time.time()<=36000,"deadline cap")
 require(shutil.disk_usage(root).free>=3*1024**3,"3GiB reserve");dig=np.memmap(checked("known_all_digests"),dtype="<u8",mode="r");require(len(dig)>0 and (dig[1:]>dig[:-1]).all(),"digest order")
 if scope=="EVAL_ONLY":
  require(len(cpus)==2 and lease["max_attempts_per_budget"]==3 and lease["max_seconds"]==45,"smoke exact bounds")
  folder=pathlib.Path(a.smoke_out).resolve();require(str(folder)==lease["smoke_out"]and not folder.exists(),"smoke out");folder.mkdir();syncdir(folder.parent);db=sqlite3.connect(folder/"isolated.sqlite")
  db.execute("CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID");db.execute("CREATE TABLE games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)");dbinit(db)
  assignments=[]
  for lane,b in enumerate((10000,20000)):
   ix=[i for i in selection(rows,b,mb["pool_receipt_sha"]) if all(i!=z['index']for x in assignments for z in x['sources'])][:3];require(len(ix)==3,"smoke pool")
   assignments.append(dict(lane=lane,cpu=cpus[lane],budget=b,game_id_base=lease["gid_base"]+lane*100,seed_base=lease["seed_base"]+lane*100,sources=[dict(index=i,gid=identity(rows[i])[0],orbit=identity(rows[i])[1])for i in ix]))
  plan=dict(scope=scope,wave=0,gate_sha=a.gate_sha,binding=mb,seconds=45,assignments=assignments,lease_sha=a.lease_sha);assignment_check(plan,rows);pp=folder/"source-plan.json";durable(pp,plan);run_workers(folder,pp,plan,gate,a.gate_sha);state,receipt=check_batch(folder,pp,plan,db,dig,a.gate_sha,cfg,scope,{"totals":{}});db.close()
  ok=all(receipt["budgets"].get(b,0)>0 for b in (10000,20000))and all(w["attempts"]==3 for w in receipt["workers"])
  result=dict(status="PASS_BOTH_BUDGETS_EVAL_ONLY"if ok else"INCONCLUSIVE_EVAL_ONLY",verified_receipt_sha=sha(folder/"verified/verified.json"),source_plan_sha=sha(pp),budget_counts=receipt["budgets"],pool_receipt_sha=mb["pool_receipt_sha"],variant_sha=mb["variant_manifest_sha"],eval_only_orbits_sha=receipt["eval_only_orbits_sha"],held_source_gids=sorted({g for w in receipt["workers"]for g in w["source_gids"]}),all_worker_groups_empty=True)
  durable(folder/"receipt.json",result);print(json.dumps(result),flush=True)
  if not ok:raise SystemExit(4)
  return
 require(len(cpus)==3 and len(lease["verifier_cpus"])>=1,"production worker allocation")
 lock=(root/"night-controller.lock").open("a");fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);statusp=root/"night-status.json";require(sha(statusp)==lease["prior_status_sha"],"prior status changed")
 state=load(statusp);require(state["status"]in("DEADLINE_COMPLETE","POOL_EXHAUSTED_COMPLETE","BOUNDARY_STOP_COMPLETE")and state["next_wave"]==lease["next_wave"],"previous not clean terminal; root recovery required")
 require(not(root/"runs"/f"wave-{state['next_wave']:03d}").exists(),"next wave already exists")
 flag=pathlib.Path(lease["boundary_stop_file"]).resolve();require(flag.parent==root and not flag.exists(),"stop file pre-existing")
 db=sqlite3.connect(root/"night-dedup.sqlite");require(db.execute("PRAGMA quick_check").fetchone()==("ok",)and db.execute("SELECT count(*) FROM seen").fetchone()[0]==sum(state["totals"].values()),"prior DB proof")
 dbinit(db);w=state["next_wave"]
 while True:
  if stop_requested(flag,a.lease_sha):terminal(root,state,a.gate_sha,"BOUNDARY_STOP_COMPLETE");break
  if time.time()>=stop-90:terminal(root,state,a.gate_sha,"DEADLINE_COMPLETE");break
  require(shutil.disk_usage(root).free>=3*1024**3,"3GiB reserve");before=used(db,rows)
  sec=int(min(360,stop-time.time()-60));require(sec>=30,"time below minimum")
  ass=reserve(rows,before,mb["pool_receipt_sha"],cpus,3500000000+w*100000,202612300000000000+w*100000)
  if not ass:terminal(root,state,a.gate_sha,"POOL_EXHAUSTED_COMPLETE");break
  folder=root/"runs"/f"wave-{w:03d}";folder.mkdir(exist_ok=False);syncdir(folder.parent)
  plan=dict(scope=scope,wave=w,gate_sha=a.gate_sha,binding=mb,seconds=sec,assignments=ass,lease_sha=a.lease_sha,prior_status_sha=sha(statusp));assignment_check(plan,rows)
  pp=folder/"source-plan.json";durable(pp,plan)
  running=dict(status="WAVE_RUNNING",wave=w,next_wave=w,totals=state["totals"],gate_sha256=a.gate_sha,controller="CLAIMSAFE_V2",variant="RAM72_MID_V5_NOREUSE",plan_sha256=sha(pp),started_utc=now())
  durable(statusp,running,replace=True);run_workers(folder,pp,plan,gate,a.gate_sha);state,receipt=check_batch(folder,pp,plan,db,dig,a.gate_sha,cfg,scope,state)
  durable(statusp,state,replace=True);print(json.dumps(state),flush=True);w+=1
 db.close();lock.close()
if __name__=="__main__":
 require(resource.getrlimit(resource.RLIMIT_STACK)[0]>=64*1024*1024 or resource.getrlimit(resource.RLIMIT_STACK)[0]==resource.RLIM_INFINITY,"stack limit");main()
