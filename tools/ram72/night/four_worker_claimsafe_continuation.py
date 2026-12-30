"""Preflight/explicit wrapper for unmodified claimsafe V2 four-worker continuation.
Default READ-ONLY dry run; --execute requires pinned next-wave terminal state and root lease.
No automatic segment restart. Each segment must independently pass a current gate.
"""
import argparse,datetime,fcntl,hashlib,json,os,pathlib,resource,shutil,sqlite3,sys,time
D=pathlib.Path("blackthink-audit/ram72/night/claimsafe-v2").resolve()
sys.path.insert(0,str(D))
from gate_v2 import gate_load
from verify_night_selfplay import sha
CONT="2f4a21dd18a729db8c9f41f45a687f261c557ef68c8be01f4637b0ee23d71ec5"
ENG="2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa"
NET="73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1"
FIRST_STATE="98a654d34c305cc614aa8aa507f2e81af826f2b184b407be666c8b052d914344"
FIRST_LAST_WAVE="c86b35edf9b95e6187d2f871fe285f197f81c39fa98c41ec10d07da36334ffe9"
# 2026-12-31 07:15 CET hard stop for controller; final validation before 08:30.
STOP_MAX=datetime.datetime.fromisoformat("2026-12-31T06:15:00+00:00").timestamp()
AFF=(0,1,6,7,8)
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--root",required=True,type=pathlib.Path);p.add_argument("--gate",required=True,type=pathlib.Path);p.add_argument("--gate-sha256",required=True)
 p.add_argument("--state-sha256",required=True);p.add_argument("--expected-next-wave",required=True,type=int)
 p.add_argument("--stop-utc",required=True);p.add_argument("--lease",type=pathlib.Path,help="Owner/root-owned JSON: gate/state hashes, exact deadline, 4 workers/affinity, explicit lease")
 p.add_argument("--execute",action="store_true");a=p.parse_args()
 root=a.root.resolve();gate=a.gate.resolve();assert gate.parent==root
 assert sha(D/"controller_v2.py")==CONT
 cfg,checked=gate_load(gate,a.gate_sha256,"QUARANTINE_ONLY")
 assert cfg["engine"]["sha256"]==ENG and cfg["network"]["sha256"]==NET
 path=root/"night-status.json";assert sha(path)==a.state_sha256
 state=json.loads(path.read_text());w=state["next_wave"]
 assert state["controller"]=="CLAIMSAFE_V2" and state["status"]=="DEADLINE_COMPLETE" and w==a.expected_next_wave and w>=206
 if w==206:
  assert a.state_sha256==FIRST_STATE and state["totals"]=={"10000":3050335,"20000":1738935}
  assert sha(root/"runs/wave-205/verified/verified.json")==FIRST_LAST_WAVE
 assert not (root/f"runs/wave-{w:03d}").exists()
 last=json.loads((root/f"runs/wave-{w-1:03d}/verified/verified.json").read_text())
 assert last["schema"]=="RAM72_CLAIMSAFE_VERIFIED_V2" and last["status"]=="VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY"
 assert all(last["sources"][k]==cfg["sources"][k] for k in cfg["sources"])
 stop=datetime.datetime.fromisoformat(a.stop_utc);assert stop.tzinfo is not None
 until=stop.timestamp()-time.time()
 assert 300<until<=35900 and stop.timestamp()<=STOP_MAX
 assert shutil.disk_usage(root).free>=4*1024**3,"4GiB restart reserve, preserve 3GiB hard controller reserve"
 # Read-only lock probe, no creation. Race is separately prevented by controller lock.
 with (root/"night-controller.lock").open("r") as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(lock,fcntl.LOCK_UN)
 # Namespace is identical to verified controller. No old DB reset or attempt reuse.
 gid=3500000000+w*100000;seed=202612300000000000+w*100000
 with sqlite3.connect(f"file:{root/'night-dedup.sqlite'}?mode=ro",uri=True) as db:
  mxgid,mxseed=db.execute("SELECT max(gid),max(seed) FROM games").fetchone()
  assert int(mxgid)<gid and int(mxseed)<seed
  # The previous terminal state must match canonical global DB occupancy exactly.
  rows=db.execute("SELECT count(*) FROM seen").fetchone()[0];assert rows==sum(state["totals"].values())
 cmd=[sys.executable,"-B",str(D/"controller_v2.py"),"--root",str(root),"--gate",str(gate),"--gate-sha256",a.gate_sha256,"--workers","4","--stop-utc",a.stop_utc]
 receipt=dict(status="STATIC_PREFLIGHT_PASS_NO_LAUNCH" if not a.execute else "ROOT_LEASE_PREFLIGHT_PASS",state_sha=a.state_sha256,gate_sha=a.gate_sha256,known_digest_sha=cfg["known_all_digests"]["sha256"],engine_sha=ENG,network_sha=NET,controller_sha=CONT,next_wave=w,previous_verified_rows=rows,previous_max_gid=mxgid,previous_max_seed=mxseed,workers=[dict(cpu=c,budget=10000 if i<2 else 20000,gid_first=gid+i*10000,gid_last=gid+i*10000+9999,seed_first=seed+i*10000,seed_last=seed+i*10000+9999) for i,c in enumerate(AFF[:4])],verifier_affinity=list(AFF),reserved_audit_cpu=AFF[-1],stop_utc=a.stop_utc,seconds_until_stop=round(until,1),disk_free_bytes=shutil.disk_usage(root).free,command=cmd,limitations="Supplied gate is verified by hash, not independently complete; final union/sample/diagnostics authority must be bound by root. Old V1/V2 data remains quarantine. No training. Each new segment requires separate clean state and current lease.")
 if a.execute:
  assert a.lease is not None and a.lease.is_file()
  lease=json.loads(a.lease.read_text())
  assert lease==dict(scope="QUARANTINE_ONLY",approved=True,gate_sha256=a.gate_sha256,state_sha256=a.state_sha256,next_wave=w,workers=4,affinity=list(AFF),stop_utc=a.stop_utc)
  assert tuple(sorted(os.sched_getaffinity(0)))==AFF
  assert resource.getrlimit(resource.RLIMIT_STACK)[0]>=64*1024**2 or resource.getrlimit(resource.RLIMIT_STACK)[0]==resource.RLIM_INFINITY
  # Existing immutable controller performs own lock, gate, deadline and disk checks again.
  print(json.dumps(receipt,sort_keys=True),flush=True);os.execv(sys.executable,cmd)
 else:
  print(json.dumps(receipt,sort_keys=True),flush=True)
if __name__=="__main__":main()
