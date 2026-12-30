"""Preserve unfinished worker raw only, advance exact unused wave number after stale lock/DB checks."""
import argparse,pathlib,json,sqlite3,fcntl,datetime,collections
from run_quarantine_night import dump,sha,require

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--wave',type=int,required=True);a=p.parse_args();r=pathlib.Path(a.root).resolve();w=a.wave
 with (r/'night-controller.lock').open('a') as f:
  fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);st=json.loads((r/'night-status.json').read_text());require(st['status']=='WAVE_RUNNING' and st['wave']==w,'state');last=json.loads([x for x in (r/'night-controller.log').read_text().splitlines() if x.startswith('{')][-1]);require(last['status']=='WAVE_COMPLETE' and last['totals']==st['totals'],'last verified state')
  total=collections.Counter();ng=0
  for q in (r/'runs').glob('**/verified.json'):
   v=json.loads(q.read_text());require(v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY','status');total.update(v['budgets']);ng+=sum(x['terminal_games'] for x in v['workers'])
  require(dict(total)==st['totals'],'prior totals');db=sqlite3.connect(r/'night-dedup.sqlite');require(db.execute('pragma quick_check').fetchone()==('ok',),'db integrity');require(db.execute('select count(*) from seen').fetchone()[0]==sum(total.values()) and db.execute('select count(*) from games').fetchone()[0]==ng,'db counts');lo=3500000000+w*100000;require(db.execute('select count(*) from games where gid>=? and gid<?',(lo,lo+100000)).fetchone()[0]==0,'wave already committed');db.close()
  raw=r/'runs'/f'wave-{w:03}';require(not (raw/'verified').exists() and len(list(raw.glob('worker-*/receipt.json')))<6,'complete worker or verified output present');require(datetime.datetime.now().timestamp()-max(x.stat().st_mtime for x in raw.rglob('*.jsonl'))>120,'raw not stale');require(not (r/'runs'/f'wave-{w+1:03}').exists(),'next wave already exists');require(sha(r/'quarantine-gate-op3700.json')=='ab68f734dacd2377cf7a92784fa4896a76a2c2dcc1dd46041da623d3177485ef','gate');require(sha(r/'known-all-digests-op3700.u64')=='18b1ccf5fb0c9d404007fd76979cf77f2edd29bf82e9a17c196294c6ffc79064','digest')
  report={'status':'INTERRUPTED_UNVERIFIED_RAW_RETAINED','prior_state':st,'last_verified':last,'terminal_ids':ng,'raw_files':{str(x.relative_to(raw)):sha(x) for x in raw.rglob('*.jsonl')},'restart_wave':w+1};p=r/f'interrupted-wave{w:03}.json';dump(p,report);last['next_wave']=w+1;last['recovery_receipt_sha256']=sha(p);last['interrupted_wave']=w;dump(r/'night-status.json',last);print(sha(p),ng,dict(total),flush=True)
if __name__=='__main__':main()
