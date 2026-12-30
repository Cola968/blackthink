"""Recover fully produced private quarantine wave after executor interruption.
No process-exit assertion; reverify all six complete worker receipts from zero DB insertions.
Never change missing-holdout status, skip incomplete wave here, or replay existing committed rows.
"""
import argparse,pathlib,json,hashlib,sqlite3,fcntl,datetime,collections,numpy as np,time
from run_quarantine_night import check_batch,dump,sha,require

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--wave',type=int,required=True);a=p.parse_args();r=pathlib.Path(a.root).resolve();w=a.wave
 with (r/'night-controller.lock').open('a') as f:
  fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  st=json.loads((r/'night-status.json').read_text());require(st['status']=='WAVE_RUNNING' and st['wave']==w,'state')
  last=json.loads([x for x in (r/'night-controller.log').read_text().splitlines() if x.startswith('{')][-1]);require(last['status']=='WAVE_COMPLETE' and last['totals']==st['totals'],'last verified state')
  total=collections.Counter();ng=0
  for q in (r/'runs').glob('**/verified.json'):
   v=json.loads(q.read_text());require(v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY','status');total.update({str(k):n for k,n in v['budgets'].items()});ng+=sum(x['terminal_games'] for x in v['workers'])
  require(dict(total)==st['totals'],'prior totals');db=sqlite3.connect(r/'night-dedup.sqlite');require(db.execute('pragma quick_check').fetchone()==('ok',),'db integrity');require(db.execute('select count(*) from seen').fetchone()[0]==sum(total.values()) and db.execute('select count(*) from games').fetchone()[0]==ng,'db counts')
  lo=3500000000+w*100000;require(db.execute('select count(*) from games where gid>=? and gid<?',(lo,lo+100000)).fetchone()[0]==0,'wave already committed')
  raw=r/'runs'/f'wave-{w:03}';out=raw/'verified';require(not (out/'verified.json').exists() and len(list(raw.glob('worker-*/receipt.json')))==6,'incomplete worker or verified existing');require(datetime.datetime.now().timestamp()-max(x.stat().st_mtime for x in raw.rglob('*.jsonl'))>120,'raw not stale')
  gate=sha(r/'quarantine-gate-op3700.json');dig=r/'known-all-digests-op3700.u64';require(gate=='ab68f734dacd2377cf7a92784fa4896a76a2c2dcc1dd46041da623d3177485ef' and sha(dig)=='18b1ccf5fb0c9d404007fd76979cf77f2edd29bf82e9a17c196294c6ffc79064','original gate/digests');require(sha(pathlib.Path(__file__).with_name('run_quarantine_night.py'))=='54f61873fe3ac102cbf3b4a6d8fcef106fa85bae523bf14132efec4fbaf97a99','controller SHA')
  for i in range(6):
   x=raw/f'worker-{i}';q=json.loads((x/'receipt.json').read_text());require(q['status']=='PRODUCED_QUARANTINE_ONLY' and st['seconds']<=q['wall_seconds']<=st['seconds']+30 and q['budget']==(10000 if i<3 else 20000) and q['gate_sha256']==gate and q['ledger_sha256']==sha(x/'games.jsonl'),'producer receipt');at=[json.loads(l) for l in (x/'attempts.jsonl').open()];require(all(y['gid']==lo+i*10000+j and y['seed']==202612300000000000+w*100000+i*10000+j for j,y in enumerate(at)),'seed and gid')
  old=r/f'interrupted-wave{w:03}-verifier-output';require(not old.exists(),'prior partial path exists');partial=out.exists()
  if partial:out.rename(old)
  started=time.monotonic();rc=check_batch([raw/f'worker-{i}' for i in range(6)],out,db,np.memmap(dig,dtype='<u8',mode='r'),gate);sec=time.monotonic()-started;total.update({str(k):n for k,n in rc['budgets'].items()});require(db.execute('select count(*) from seen').fetchone()[0]==sum(total.values()) and db.execute('select count(*) from games').fetchone()[0]==ng+sum(x['terminal_games'] for x in rc['workers']),'new counts');db.close()
  report={'status':'RECOVERED_COMPLETE_WORKER_RECEIPTS_VERIFIED_QUARANTINE_ONLY','prior_state':st,'last_verified':last,'original_worker_process_exit_codes_not_directly_captured':True,'interrupted_verifier_partial_retained':partial,'completed_worker_receipts':[x['receipt_sha256'] for x in rc['workers']],'independent_verifier_sha':sha(out/'verified.json'),'reverification_seconds':sec,'totals':dict(total),'next_wave':w+1};p=r/f'recovered-wave{w:03}.json';dump(p,report)
  state=dict(status='WAVE_COMPLETE',next_wave=w+1,totals=dict(total),workers=6,last_wave=w,last_budget_counts={str(k):n for k,n in rc['budgets'].items()},last_wall_seconds=max(x['wall_seconds'] for x in rc['workers'])+sec,receipt_sha256=sha(out/'verified.json'),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),stop_utc=st['stop_utc'],recovery_receipt_sha256=sha(p),rate_note='max actual producer wall + observed reverify; excludes interruption idle and prior partial verifier');dump(r/'night-status.json',state)
  with (r/'night-controller.log').open('a') as l:l.write(json.dumps(state)+'\n')
  print(json.dumps(state),flush=True)
if __name__=='__main__':main()
