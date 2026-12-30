"""Conservative V2 interrupted-wave recovery. Default report-only; --apply explicit.
Never delete raw/stage evidence, never apply if exact ledger/DB state is uncertain.
"""
import argparse,collections,datetime,fcntl,hashlib,json,sqlite3,time,tempfile
from pathlib import Path
import numpy as np
from controller_v2 import check_batch
from gate_v2 import gate_load
from verify_night_selfplay import require,sha,game_rows,REC,board_from_key,orbit
from run_quarantine_op3700 import dump
def count(db,table):return db.execute("SELECT COUNT(*) FROM "+table).fetchone()[0]
def candidates(shards):
 for s in shards:
  for line in (s/'all-trajectories.jsonl').open():
   g=json.loads(line)
   if g["eligibility"]=="NATURAL_ELIGIBLE":
    yield g["game_id"],g["seed"],game_rows(g)[4]
def published_keys(out,rc,db):
 keys=set();gids=set()
 for name,spec in rc["files"].items():
  p=out/name;require(p.parent==out and sha(p)==spec["sha256"] and p.stat().st_size==spec["rows"]*REC.size,"published BTD mismatch")
  with p.open('rb') as f:
   for row in iter(lambda:f.read(REC.size),b''):
    occ,pcs,cp,wdl,stm,gid=REC.unpack(row);k=orbit(board_from_key(occ.to_bytes(8,'little')+pcs+bytes((stm,))))
    require(k not in keys,"published duplicate key");keys.add(k);gids.add(gid)
 require(len(keys)==sum(rc["counts"].values()),"published count mismatch")
 return keys,gids
def dbnew():
 q=sqlite3.connect(":memory:");q.execute("CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID");q.execute("CREATE TABLE games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)");return q
def classify_state(complete,empty,published,exact_committed):
 if not complete:
  require(empty and not published,"incomplete receipts with DB/verified changes: manual audit")
  return 'SAFE_SKIP_RAW_RETAINED'
 if empty:return 'RECOVER_UNCOMMITTED_PUBLISHED' if published else 'RECOVER_UNCOMMITTED_STAGE_OR_RAW'
 require(published and exact_committed,"partial or unmatched DB commit: manual audit")
 return 'FINALIZE_COMMITTED_VERIFIED'
def inspect(root,gate,gate_sha,w,apply=False):
 require(gate.parent==root,"gate root mismatch");cfg,checked=gate_load(gate,gate_sha,"QUARANTINE_ONLY")
 with (root/'night-controller.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  st=json.loads((root/'night-status.json').read_text());require(st['status']=='WAVE_RUNNING' and st['controller']=='CLAIMSAFE_V2' and st['wave']==w and st['next_wave']==w and st['gate_sha256']==gate_sha,"wrong interrupted V2 state")
  n=st['workers'];raw=root/'runs'/f'wave-{w:03d}';out=raw/'verified';require(raw.is_dir() and not (root/'runs'/f'wave-{w+1:03d}').exists(),"invalid wave path")
  # Lock alone is insufficient if orphaned workers still run after parent crash.
  require(time.time()>datetime.datetime.fromisoformat(st['started_utc']).timestamp()+st['seconds']+120,"worker deadline not stale")
  require(time.time()-max(x.stat().st_mtime for x in raw.rglob('*') if x.is_file())>120,"wave artifacts not stale")
  totals=collections.Counter();prior_games=0
  inv=[root/'runs'/'scout-verified'/'verified.json']+sorted((root/'runs').glob('wave-*/verified/verified.json'))
  for p in inv:
   if not p.exists() or p.parent==out:continue
   v=json.loads(p.read_text());require(v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY',"prior receipt scope")
   totals.update({str(k):x for k,x in v['budgets'].items()})
   prior_games+=sum(x["counts"]["NATURAL_ELIGIBLE"] if "counts" in x and "NATURAL_ELIGIBLE" in x["counts"] else (0 if v.get("schema")=="RAM72_CLAIMSAFE_VERIFIED_V2" else x["terminal_games"]) for x in v['workers'])
  require(dict(totals)==st['totals'],"prior receipt totals disagree")
  db=sqlite3.connect(root/'night-dedup.sqlite');require(db.execute('PRAGMA quick_check').fetchone()==('ok',),"DB integrity")
  old_n=sum(totals.values());lo=3500000000+w*100000
  committed_ids=dict(db.execute("SELECT gid,seed FROM games WHERE gid>=? AND gid<?",(lo,lo+100000)))
  empty=(not committed_ids and count(db,'seen')==old_n and count(db,'games')==prior_games)
  receipts=list(raw.glob('worker-*/receipt.json'));complete=len(receipts)==n
  stages=[str(x.relative_to(raw)) for x in raw.glob('claimsafe-stage-*')]
  report=dict(wave=w,gate_sha256=gate_sha,previous_totals=dict(totals),prior_games=prior_games,existing_stage_paths=stages,complete_workers=len(receipts),committed_game_ids=len(committed_ids),published=out.exists())
  if not complete:
   report['decision']=classify_state(complete,empty,out.exists(),False)
  else:
   shards=[raw/f'worker-{i}' for i in range(n)]
   for i,s in enumerate(shards):
    r=json.loads((s/'receipt.json').read_text());require(r['game_id_base']==lo+i*10000 and r['seed_base']==202612300000000000+w*100000+i*10000 and r['budget']==(10000 if i<n//2 else 20000),"wave lease mismatch")
   dig=np.memmap(checked("known_all_digests"),dtype='<u8',mode='r')
   pub=None;pubkeys=set()
   if out.exists():
    require((out/'verified.json').is_file(),"partial published directory, manual audit")
    pub=json.loads((out/'verified.json').read_text());require(pub['schema']=='RAM72_CLAIMSAFE_VERIFIED_V2' and pub['gate_sha256']==gate_sha,"published receipt mismatch")
    pubkeys,_=published_keys(out,pub,db)
   cands=list(candidates(shards));gids={gid:str(seed) for gid,seed,_ in cands}
   exact_commit=pub is not None and committed_ids==gids and count(db,'games')==prior_games+len(gids) and count(db,'seen')==old_n+len(pubkeys)
   report['decision']=classify_state(complete,empty,pub is not None,exact_commit)
   if not empty:
    require(all(db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone() for k in pubkeys),"missing committed BTD keys")
    report['decision']='FINALIZE_COMMITTED_VERIFIED'
   # Independently reproduce exact batch against a subset of prior dedup keys.
   # For committed case exclude published new keys; for rollback use DB as-is.
   probe=dbnew()
   for gid,seed,rows in cands:
    for k,*_ in rows:
     in_db=db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone()
     if in_db and (empty or k not in pubkeys):probe.execute('INSERT OR IGNORE INTO seen VALUES (?)',(k,))
   probe.commit()
   with tempfile.TemporaryDirectory(prefix='recovery-probe-',dir=raw) as tmp:
    rc=check_batch(shards,Path(tmp)/'verified',probe,dig,gate_sha,cfg,'QUARANTINE_ONLY')
    if pub is not None:require(json.loads(json.dumps(rc))==pub,"published exact independent reverify mismatch")
   probe.close();report['reverified_receipt']=rc
   if apply and empty:
    if out.exists():
     old=raw/'verified-pre-recovery-retained';require(not old.exists(),"existing recovery backup");out.rename(old)
    actual=check_batch(shards,out,db,dig,gate_sha,cfg,'QUARANTINE_ONLY');require(actual==rc,"actual recovery differs from probe")
   if apply:
    totals.update({str(k):x for k,x in rc['budgets'].items()})
    require(count(db,'seen')==sum(totals.values()) and count(db,'games')==prior_games+len(gids),"post-recovery counts mismatch")
  if apply:
   report['raw_files']={str(x.relative_to(raw)):sha(x) for x in raw.rglob('*.jsonl')}
   p=root/f'claimsafe-v2-recovery-wave{w:03d}.json';require(not p.exists(),"prior recovery report exists");dump(p,report)
   state=dict(status='WAVE_COMPLETE',next_wave=w+1,totals=dict(totals),controller='CLAIMSAFE_V2',gate_sha256=gate_sha,updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),stop_utc=st['stop_utc'],recovery_receipt_sha256=sha(p))
   if complete:state.update(last_wave=w,last_budget_counts={str(k):v for k,v in rc['budgets'].items()},receipt_sha256=sha(out/'verified.json'))
   else:state.update(interrupted_wave=w)
   dump(root/'night-status.json',state)
  db.close();return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--gate',required=True);p.add_argument('--gate-sha256',required=True);p.add_argument('--wave',type=int,required=True);p.add_argument('--apply',action='store_true');a=p.parse_args()
 print(json.dumps(inspect(Path(a.root).resolve(),Path(a.gate).resolve(),a.gate_sha256,a.wave,a.apply),indent=2))
