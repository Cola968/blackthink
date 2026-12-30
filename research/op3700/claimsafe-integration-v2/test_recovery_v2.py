"""Crash-state unit tests + actual EVAL-only receipt reconstruction; no live root."""
import json,sqlite3,tempfile,time
from pathlib import Path
import numpy as np
from recover_v2 import classify_state,published_keys,candidates,dbnew
from controller_v2 import check_batch
from gate_v2 import gate_load
from verify_night_selfplay import sha
D=Path(__file__).parent
G=D.parent/'handover-g3/claimsafe-v2-EVAL-gate.json'
cfg,checked=gate_load(G,sha(G),'EVAL_ONLY');dig=np.memmap(checked('known_all_digests'),dtype='<u8',mode='r')
shards=sorted((D/'smoke').glob('worker-*'));out=D/'smoke/verified';pub=json.loads((out/'verified.json').read_text())
cases=[
 ((False,True,False,False),'SAFE_SKIP_RAW_RETAINED'),
 ((False,True,True,False),None),
 ((False,False,False,False),None),
 ((False,False,True,True),None),
 ((True,True,False,False),'RECOVER_UNCOMMITTED_STAGE_OR_RAW'),
 ((True,True,True,False),'RECOVER_UNCOMMITTED_PUBLISHED'),
 ((True,False,True,True),'FINALIZE_COMMITTED_VERIFIED'),
 ((True,False,True,False),None),
 ((True,False,False,True),None)]
for args,expected in cases:
 try:actual=classify_state(*args)
 except ValueError:actual=None
 assert actual==expected,(args,actual,expected)
db=sqlite3.connect(D/'smoke/isolated.sqlite');pubkeys,pubgids=published_keys(out,pub,db)
assert all(db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone() for k in pubkeys)
cands=list(candidates(shards));gids={gid:str(seed) for gid,seed,_ in cands};assert gids==dict(db.execute('SELECT gid,seed FROM games'))
probe=dbnew()
for gid,seed,rows in cands:
 for k,*_ in rows:
  if k not in pubkeys and db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():probe.execute('INSERT OR IGNORE INTO seen VALUES (?)',(k,))
probe.commit()
with tempfile.TemporaryDirectory(dir=D/'smoke') as tmp:
 rc=check_batch(shards,Path(tmp)/'verified',probe,dig,sha(G),cfg,'EVAL_ONLY')
 assert json.loads(json.dumps(rc))==pub
probe.close();db.close()
print(json.dumps(dict(crash_cases=len(cases),actual_committed_smoke_rows=len(pubkeys),actual_committed_smoke_games=len(gids),exact_probe_receipt=True,scope='EVAL_ONLY_NO_LIVE_RECOVERY')))
