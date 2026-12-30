"""Bounded isolated real MID_V1 EVAL_ONLY smoke, no live database or training.
Root explicitly approves assigned CPUs and numeric test ID range before launch.
All actual smoke paths must be added to protected union before production.
"""
import argparse,hashlib,json,os,pathlib,resource,sqlite3,subprocess,sys,time
import numpy as np
from verify_night_selfplay import sha
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--root",required=True,type=pathlib.Path);p.add_argument("--gate",required=True,type=pathlib.Path);p.add_argument("--gate-sha",required=True)
 p.add_argument("--variant",required=True,type=pathlib.Path);p.add_argument("--pool",required=True,type=pathlib.Path);p.add_argument("--pool-receipt-sha",required=True);p.add_argument("--variant-sha",required=True)
 p.add_argument("--out",required=True,type=pathlib.Path);p.add_argument("--gid-base",required=True,type=int);p.add_argument("--seed-base",required=True,type=int);p.add_argument("--cpu",type=int,required=True);p.add_argument("--lease",required=True,type=pathlib.Path);a=p.parse_args()
 assert tuple(os.sched_getaffinity(0))==(a.cpu,) and 0<=a.gid_base<=2**32-200 and a.seed_base>=0
 assert resource.getrlimit(resource.RLIMIT_STACK)[0]>=64*1024**2 or resource.getrlimit(resource.RLIMIT_STACK)[0]==resource.RLIM_INFINITY
 root=a.root.resolve();gate=a.gate.resolve();out=a.out.resolve();assert gate.parent==root and sha(gate)==a.gate_sha and not out.exists()
 lease=json.loads(a.lease.read_text());assert lease==dict(scope="EVAL_ONLY",approved=True,cpu=a.cpu,gate_sha=a.gate_sha,pool_receipt_sha=a.pool_receipt_sha,variant_sha=a.variant_sha,gid_base=a.gid_base,seed_base=a.seed_base,max_attempts_per_budget=3,max_seconds_per_budget=45)
 assert sha(a.pool/"receipt.json")==a.pool_receipt_sha and sha(a.variant/"variant-manifest.json")==a.variant_sha
 os.environ["RAM72_MID_POOL_DIR"]=str(a.pool.resolve());os.environ["RAM72_MID_POOL_RECEIPT_SHA"]=a.pool_receipt_sha;os.environ["RAM72_MID_VARIANT_SHA"]=a.variant_sha
 sys.path.insert(0,str(a.variant.resolve()))
 from gate_v2 import gate_load
 from controller_mid import check_batch
 from mid_prefix import binding
 cfg,checked=gate_load(gate,a.gate_sha,"QUARANTINE_ONLY");binding(cfg["known_all_digests"]["sha256"])
 # EVAL_ONLY gate copies only scope; root/base/digest/engine pins unchanged.
 eg=root/f"mid-v1-smoke-eval-gate-{a.gid_base}.json";assert not eg.exists()
 egc=dict(cfg);egc["scope"]="EVAL_ONLY"
 with eg.open("x")as f:json.dump(egc,f,sort_keys=True,indent=2);f.write("\n")
 eh=sha(eg);ec,checked=gate_load(eg,eh,"EVAL_ONLY")
 out.mkdir(parents=True,exist_ok=False);start=time.monotonic();shards=[]
 for i,b in enumerate((10000,20000)):
  shard=out/f"worker-{i}";shards.append(shard)
  cmd=[sys.executable,"-B",str(a.variant.resolve()/"produce_mid.py"),"--gate",str(eg),"--gate-sha256",eh,"--run-dir",str(shard),"--budget",str(b),"--seed-base",str(a.seed_base+i*100),"--game-id-base",str(a.gid_base+i*100),"--attempts","3","--seconds","45","--scope","EVAL_ONLY"]
  with (out/f"worker-{i}.log").open("x")as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=75)
 db=sqlite3.connect(out/"isolated.sqlite");db.execute("CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID");db.execute("CREATE TABLE games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)");db.commit()
 dig=np.memmap(checked("known_all_digests"),dtype="<u8",mode="r")
 ver=check_batch(shards,out/"verified",db,dig,eh,ec,"EVAL_ONLY")
 n=db.execute("select count(*) from seen").fetchone()[0];db.close()
 assert n==sum(ver["counts"].values())
 kp=out/"verified/eval-only-orbits.hex";assert kp.is_file()
 success=all(int(ver["budgets"].get(b,ver["budgets"].get(str(b),0)))>0 for b in (10000,20000))
 report=dict(status="PASS_BOTH_BUDGETS_EVAL_ONLY" if success else "INCONCLUSIVE_NO_ELIGIBLE_ROWS_BOTH_BUDGETS",smoke_gate_sha=eh,production_gate_sha=a.gate_sha,pool_receipt_sha=a.pool_receipt_sha,variant_sha=a.variant_sha,verified_receipt_sha=sha(out/"verified/verified.json"),verified_rows=n,budget_counts=ver["budgets"],policy_counts=ver["policy_counts"],eval_only_orbits=sum(1 for _ in kp.open()),eval_only_orbits_sha=sha(kp),wall_seconds=time.monotonic()-start,scope="All actual prefix/search paths EVAL_ONLY. Add them to known digest and regenerate pool before final production. No live DB touched; no training.")
 (out/"receipt.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n");print(json.dumps(report,sort_keys=True),flush=True)
 if not success:raise SystemExit(4)
if __name__=="__main__":main()
