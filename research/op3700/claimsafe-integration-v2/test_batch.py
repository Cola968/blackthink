"""Actual worker receipts, tamper tests with fresh isolated databases."""
import copy,json,sqlite3,tempfile,shutil,time
from pathlib import Path
import numpy as np
from controller_v2 import check_batch
from gate_v2 import gate_load
from verify_night_selfplay import sha,require,REC
D=Path(__file__).parent
G=D.parent/'handover-g3/claimsafe-v2-EVAL-gate.json'
cfg,checked=gate_load(G,sha(G),'EVAL_ONLY')
digest=np.memmap(checked('known_all_digests'),dtype='<u8',mode='r')
shards=sorted((D/'smoke').glob('worker-*'))
def dbnew(p):
 db=sqlite3.connect(p);db.execute("CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID");db.execute("CREATE TABLE games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)");db.commit();return db
def smoke():
 start=time.monotonic();db=dbnew(D/'smoke/isolated.sqlite')
 out=D/'smoke/verified';rc=check_batch(shards,out,db,digest,sha(G),cfg,'EVAL_ONLY')
 trajectories=[json.loads(l) for s in shards for l in (s/'all-trajectories.jsonl').open()]
 eligible={g['game_id'] for g in trajectories if g['eligibility']=='NATURAL_ELIGIBLE'}
 held={g['game_id'] for g in trajectories if g['eligibility']!='NATURAL_ELIGIBLE'}
 assert set(x[0] for x in db.execute('SELECT gid FROM games'))==eligible
 assert db.execute('SELECT count(*) FROM seen').fetchone()[0]==sum(rc['counts'].values())
 for f in out.glob('*.btd'):
  with f.open('rb') as h:
   for row in iter(lambda:h.read(REC.size),b''):
    gid=REC.unpack(row)[-1];assert gid in eligible and gid not in held
 db.close()
 return dict(receipt=rc,eligible_gids=sorted(eligible),held_or_unresolved_gids=sorted(held),verification_wall_sec=time.monotonic()-start,eval_keys=sum(1 for _ in (out/'eval-only-orbits.hex').open()),eval_keys_sha=sha(out/'eval-only-orbits.hex'))
def tamper():
 source=next(s for s in shards if any(json.loads(l)['eligibility']=='HELD_AMBIGUOUS' for l in (s/'all-trajectories.jsonl').open()))
 conditions=['ledger_hash','omitted_claim','held_leak','forged_result','alien_scope','duplicate_id','bad_nodes','missing_trajectory']
 results={}
 for kind in conditions:
  with tempfile.TemporaryDirectory(dir=D/'smoke') as tmp:
   p=Path(tmp);s=p/'worker';shutil.copytree(source,s);db=dbnew(p/'test.db')
   ledger=s/'all-trajectories.jsonl';attempts=s/'attempts.jsonl';r=json.loads((s/'receipt.json').read_text());g=[json.loads(l) for l in ledger.open()];a=[json.loads(l) for l in attempts.open()]
   ix=next(i for i,x in enumerate(g) if x['eligibility']=='HELD_AMBIGUOUS')
   if kind=='ledger_hash':ledger.write_text(ledger.read_text()+'\n')
   else:
    if kind=='omitted_claim':g[ix]['claims'].pop(0)
    if kind=='held_leak':g[ix]['admitted_candidate_count']=1
    if kind=='forged_result':g[ix]['result']='1/2-1/2'
    if kind=='alien_scope':g[ix]['scope']='QUARANTINE_ONLY'
    if kind=='duplicate_id':a[0]['gid']+=1
    if kind=='bad_nodes':g[ix]['native_nodes']+=1
    if kind=='missing_trajectory':g.pop(ix)
    ledger.write_text(''.join(json.dumps(x)+'\n' for x in g));attempts.write_text(''.join(json.dumps(x)+'\n' for x in a));r['ledger_sha256']=sha(ledger);r['attempts_sha256']=sha(attempts);(s/'receipt.json').write_text(json.dumps(r))
   try:check_batch([s],p/'verified',db,digest,sha(G),cfg,'EVAL_ONLY')
   except Exception as e:
    assert not (p/'verified').exists() and db.execute('SELECT count(*) FROM games').fetchone()[0]==0 and db.execute('SELECT count(*) FROM seen').fetchone()[0]==0
    results[kind]=str(e)
   else:raise AssertionError(kind)
   db.close()
 return results
if __name__=='__main__':
 report=smoke();report['tamper']=tamper();(D/'smoke/report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
