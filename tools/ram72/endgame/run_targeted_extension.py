"""Bounded one-spare-CPU targeted data tranche. General production untouched.
Stop on general throughput/resource or provenance failures; no training.
"""
import argparse,collections,datetime,fcntl,hashlib,json,os,shutil,sqlite3,subprocess,sys,time
from pathlib import Path
from verify_night_selfplay import REC,board_from_key,orbit,sha,require
from targeted import GATE,OWNER
D=Path(__file__).parent.resolve()
def atomic(p,o):
 tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(o,indent=2,sort_keys=True)+'\n');os.replace(tmp,p)
def latest_general(root):
 status=json.loads((root/'night-status.json').read_text());require(status['status']=='WAVE_RUNNING','general controller not actively running')
 lines=[json.loads(l) for l in (root/'night-controller.log').read_text().splitlines() if l.startswith('{')]; last=lines[-1];require(last['status']=='WAVE_COMPLETE','general controller not verified')
 age=time.time()-datetime.datetime.fromisoformat(last['updated_utc']).timestamp(); require(age<850,'general progress stale')
 rate=sum(last['last_budget_counts'].values())/last['last_wall_seconds']*3600
 return last['last_wave'],rate

def global_pack(v,out,db):
 m=json.loads((v/'verified.json').read_text()); require(m['status']=='VERIFIED_COMPOSED_QUARANTINE_ONLY' and m['owner']==OWNER,'invalid verifier receipt');out.mkdir(exist_ok=False);counts=collections.Counter();dups=0
 with db:
  for name,digest in sorted(m['files'].items()):
   src=v/name;require(name.startswith('QUARANTINE-targeted-') and sha(src)==digest and src.stat().st_size==m['counts'][name]*REC.size,'BTD receipt mismatch')
   with src.open('rb') as f,(out/name).open('xb') as g:
    while True:
     rec=f.read(REC.size)
     if not rec: break
     occ,bb,cp,wdl,stm,gid=REC.unpack(rec);require(wdl in (0,1,2) and stm in (0,1) and abs(cp)<4000,'bad record'); k=orbit(board_from_key(occ.to_bytes(8,'little')+bb+bytes([stm])))
     if db.execute('INSERT OR IGNORE INTO seen VALUES (?)',(k,)).rowcount==0:dups+=1;continue
     g.write(rec);counts[name]+=1
  report=dict(status='GLOBALLY_DEDUPED_TARGETED_QUARANTINE_ONLY',source_receipt=sha(v/'verified.json'),total=sum(counts.values()),dedup_rejected=dups,counts=dict(counts),files={f.name:sha(f) for f in out.glob('*.btd')},scope='By exact symmetric feature key across completed targeted waves; general snapshot only, full holdouts not proven')
  atomic(out/'global-verified.json',report)
 return report

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--pilot',required=True);p.add_argument('--out',required=True);p.add_argument('--stop-utc',required=True);a=p.parse_args();root=Path(a.root).resolve();pilot=Path(a.pilot).resolve();out=Path(a.out).resolve();out.mkdir(exist_ok=False);require(sha(root/'quarantine-gate.json')==GATE,'quarantine gate changed');deadline=datetime.datetime.fromisoformat(a.stop_utc).timestamp();require(0<deadline-time.time()<5400,'bounded tranche required')
 lock=(out/'controller.lock').open('x');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);db=sqlite3.connect(out/'targeted.sqlite');db.execute('CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID');m=global_pack(pilot/'verified',out/'pilot-global',db);total=m['total'];status=out/'status.json';atomic(status,dict(status='WAIT_GENERAL_WAVE5',total=total))
 try:
  while True:
   w,rate=latest_general(root)
   if w>=5:break
   require(time.time()<deadline-700,'insufficient time remaining');time.sleep(10)
  for i in range(6):
   w,rate=latest_general(root);require(rate>=373821,'general throughput below 90% pre-pilot 3-wave mean; stop targeted extension');require(shutil.disk_usage(root).free>=4*1024**3,'disk reserve');require(total<50000,'target reached')
   if time.time()>deadline-700:break
   f=out/f'wave-{i:03d}';f.mkdir();atomic(status,dict(status='RUNNING',wave=i,total=total,general_last_wave=w,general_rate=rate,started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
   for j,b in enumerate((10000,20000)):
    w,rate=latest_general(root);require(rate>=373821,'general rate guard before new worker');subprocess.run(['timeout','330s',sys.executable,'-B',str(D/'targeted.py'),'--root',str(root),'--out',str(f/f'n{b}'),'--budget',str(b),'--seconds','300','--seed-base',str(202612399000200000+i*20000+j*10000),'--gid-base',str(3900020000+i*20000+j*10000)],check=True,stdout=(f/f'n{b}.log').open('xb'),stderr=subprocess.STDOUT)
   subprocess.run(['timeout','90s',sys.executable,'-B',str(D/'verify_targeted.py'),'--root',str(root),'--out',str(f/'verified'),str(f/'n10000'),str(f/'n20000')],check=True,stdout=(f/'verify.log').open('xb'),stderr=subprocess.STDOUT)
   g=global_pack(f/'verified',f/'global-verified',db);total+=g['total'];w,rate=latest_general(root);s=dict(status='WAVE_COMPLETE',wave=i,total=total,added=g['total'],global_duplicates=g['dedup_rejected'],receipt=sha(f/'global-verified/global-verified.json'),general_last_wave=w,general_rate=rate,updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());atomic(status,s);print(json.dumps(s),flush=True)
   if rate<373821 or total>=50000:break
  atomic(status,dict(status='COMPLETE_BOUNDED_TRANCHE',total=total,updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope='QUARANTINE ONLY, no training or clear handoff'))
 except Exception as e:
  atomic(status,dict(status='STOPPED_GUARD_OR_ERROR',total=total,error=str(e),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()));raise
 finally:db.close()
if __name__=='__main__':main()
