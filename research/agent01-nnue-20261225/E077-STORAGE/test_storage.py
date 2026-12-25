from pathlib import Path
import tempfile,json,hashlib,os
from unittest.mock import patch
from checkpoint_store import Store,StorageError,GIB
CHECKS=[]
def check(name,condition):
 assert condition,name;CHECKS.append(name)
def throws(name,fn,kinds=(StorageError,ValueError,OSError)):
 try:fn()
 except kinds:CHECKS.append(name)
 else:raise AssertionError(name)
def bytesof(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def state(step):
 # synthetic deterministic momentum update, complete model/optimizer/step/config
 x={"model":{"w":7},"optimizer":{"m":0},"step":0,"config":{"lr":1,"seed":79}}
 for i in range(step):advance(x)
 return x
def advance(x):
 g=(x["step"]*13+5)%17-8;x["optimizer"]["m"]=3*x["optimizer"]["m"]+g;x["model"]["w"]-=x["optimizer"]["m"];x["step"]+=1
def validate(p,expected=None):
 x=json.loads(p.read_bytes())
 if set(x)!={"model","optimizer","step","config"}or x!=state(x["step"])or(expected is not None and x!=expected):raise StorageError("incomplete or different full state")
 return x
def snap(p):return {f.name:hashlib.sha256(f.read_bytes()).hexdigest()for f in p.iterdir()if f.is_file()}
with tempfile.TemporaryDirectory() as td:
 d=Path(td)/"run";d.mkdir();lock=Path(td)/"lock";free=[3*GIB]
 def mk(active=None):return Store(d,lock,4096,(2,),best=True,dataforge_active=active,free_bytes=lambda _:free[0],export_cap=1024,other_reserved_bytes=512)
 store=mk()
 check("unknown DataForge conservative 2GiB floor",store.floor==2*GIB)
 check("explicit non-DataForge 1.5GiB emergency floor",mk(False).floor==3*GIB//2)
 def save(x,name="checkpoint.pt",writer=None,validator=None):
  return store.save(name,writer or(lambda f:f.write(bytesof(x))),validator or(lambda p:validate(p,x)),validate)
 save(state(1));save(state(2));save(state(2),"milestone-2.pt");save(state(2),"best.pt")
 check("current full optimizer exact",validate(d/"checkpoint.pt")==state(2))
 check("rolling prev full optimizer exact",validate(d/"checkpoint.prev.pt")==state(1))
 check("planned slots include best and milestone",len(store.preflight()["slot_sizes"])==4)
 old=snap(d);free[0]=2*GIB
 throws("insufficient disk fail closed",lambda:save(state(3)))
 check("insufficient disk preserves every file",snap(d)==old)
 free[0]=3*GIB
 throws("truncated write rejected",lambda:save(state(3),writer=lambda f:f.write(b'{"model"')))
 check("truncated write preserves current prev milestone best",snap(d)==old)
 throws("oversize rejected",lambda:save(state(3),writer=lambda f:f.write(b"x"*4097)))
 check("oversize preserves every file",snap(d)==old)
 def short(f):
  f.write(bytesof(state(3)));free[0]=2*GIB-1
 throws("postwrite emergency floor rechecked",lambda:save(state(3),writer=short))
 check("postwrite reserve breach preserves all",snap(d)==old);free[0]=3*GIB
 throws("immutable milestone reject",lambda:save(state(2),"milestone-2.pt"))
 throws("unplanned snapshot reject",lambda:save(state(3),"epoch-03.pt"))
 # Simulate crash/failure at replace: current and prior both remain exact.
 original=os.replace
 def fail_current(src,dest):
  if Path(dest).name=="checkpoint.pt":raise OSError("injected replace failure")
  return original(src,dest)
 with patch("os.replace",side_effect=fail_current):throws("precommit replace failure",lambda:save(state(3)))
 check("precommit replace failure preserves all",snap(d)==old)
 # Simulate postcommit rotation failure: old current retained by pending hardlink.
 def fail_prev(src,dest):
  if Path(dest).name=="checkpoint.prev.pt":raise OSError("injected postcommit failure")
  return original(src,dest)
 with patch("os.replace",side_effect=fail_prev):throws("postcommit rotation failure",lambda:save(state(3)))
 check("pending old current present after rotation interruption",validate(d/store.PENDING)==state(2))
 path,x=store.resume(validate);check("recovery gets committed exact state", x==state(3) and path.name=="checkpoint.pt")
 check("recovery retains old current as prev",validate(d/"checkpoint.prev.pt")==state(2)and not(d/store.PENDING).exists())
 # Process-independent recurrence continuation exact after resumed checkpoint.
 for _ in range(5):advance(x)
 save(x)
 check("resumption exact model optimizer recipe step",validate(d/"checkpoint.pt")==state(8))
 check("prior checkpoint retained",validate(d/"checkpoint.prev.pt")==state(3))
 # Simulated aborted transaction before os.replace (current and pending same inode).
 os.link(d/"checkpoint.pt",d/store.PENDING);path,x=store.resume(validate)
 check("aborted transaction recovery current exact",x==state(8) and not(d/store.PENDING).exists())
 check("aborted transaction keeps old previous",validate(d/"checkpoint.prev.pt")==state(3))
 # Corrupt current fallback; no destructive automatic recovery or replacement.
 (d/"checkpoint.pt").write_bytes(b"truncated")
 p,x=store.resume(validate);check("corrupt current falls back to intact prior",p.name=="checkpoint.prev.pt" and x==state(3))
 old=snap(d);throws("corrupt current cannot overwrite intact prior",lambda:save(state(9)))
 check("corrupt current preserved and prior not overwritten",snap(d)==old)
 check("milestone and best preserved exact",validate(d/"milestone-2.pt")==state(2)and validate(d/"best.pt")==state(2))
 # Synthetic-only restoration for independent final-export tests.
 (d/"checkpoint.pt").write_bytes(bytesof(state(8)))
 # Exact immutable final hypothetical artifact; synthetic payload only.
 expected=b"RESEARCH-ONLY:"+bytesof(state(8))
 def artifact_check(p):
  if p.read_bytes()!=expected:raise StorageError("invalid synthetic export")
 old=snap(d)
 throws("export wrong fixed checkpoint rejected",lambda:store.publish_final(lambda p,f:f.write(expected),lambda p:validate(p,state(7)),artifact_check))
 throws("export truncated rejected",lambda:store.publish_final(lambda p,f:f.write(b"partial"),lambda p:validate(p,state(8)),artifact_check))
 check("failed export preserves all checkpoint files",snap(d)==old)
 store.publish_final(lambda p,f:f.write(b"RESEARCH-ONLY:"+p.read_bytes()),lambda p:validate(p,state(8)),artifact_check)
 check("actual synthetic export exact",(d/"final-research.bnn").read_bytes()==expected)
 throws("immutable final export refuses overwrite",lambda:store.publish_final(lambda p,f:f.write(expected),validate,artifact_check))
 throws("fixed final artifact closes checkpoint writes",lambda:save(state(9)))
 # Unplanned existing checkpoint is never ignored or removed.
 (d/"foreign.pt").write_bytes(b"unmanaged")
 throws("unplanned existing checkpoint blocks",store.preflight)
 check("foreign checkpoint untouched",(d/"foreign.pt").read_bytes()==b"unmanaged")
print(json.dumps({"run_id":"DOT-E077-AG01-STORAGE-SYNTHETIC-20261225T1955Z","scope":"synthetic tiny JSON only; no project train/checkpoint; injected free-space/time faults are simulated, actual file operations verified","checks":CHECKS,"passed":len(CHECKS),"total":len(CHECKS),"max_state_bytes":len(bytesof(state(8)))},indent=2))
