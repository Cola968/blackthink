"""External SEE timed watchdog. No work runs until root supplies verified real lease/QA.
Own V2 flock spans process preflight, runner and cleanup. No PSI/cgroup or dedicated CPU claim.
"""
import argparse,collections,ctypes,datetime as dt,fcntl,hashlib,json,math,os,pathlib,re,shutil,signal,subprocess,sys,time
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72')
P=B/'endgame/see-timed-frozen-20261230';N=B/'night/handover-g3';F=B/'calibration/failure-screen-20261230'
RUNNER=P/'timed_runner_v2.py';RUN_SHA='9af929a15b325fe96683dda8072fd6430ad7e2c45cad5a03a362a85c116454af'
AUDIT=P/'timed_audit_v3.py';AUDIT_SHA='6b001462da880246997b8dcec3ea545bd2381ee777cbd95422551cd4822070a5'
MF='e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4';SOURCE_KEYS='0410ce3c698e68b4be43a037fcca0e4157926e11e1392ae728f3eb04c0a0170d';SOURCE_GIDS='355b8f6c7770524956f6f6fbd341cbaae81ee3361d8526a68459c014f9f83844'
GATE='3a4ab6cc89be97cccaf7ff8475f232738926d20b0e3f2dd7aade0533a3bcb90f';SWITCH='d6260633e2a7a8fd51348162940bd78b61401e0572f2547b095e14d1531dcb0f'
BASE='51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f';CAND='2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a';NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
SIDECAR='d74055f66a1461757ee8df1c080841fecc653aa82b65cca209be9ae7c292b771';HOLD=B/'night/claimsafe-v1-post-see-timed-holdout-20261230'
STOP=dt.datetime.fromisoformat('2026-12-30T15:00:00+00:00')
INTERVAL=8;MEM_FLOOR=2*1024**3;DISK_MIN=3_250_000_000
def req(v,m):
 if not v:raise RuntimeError(m)
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb')as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def now():return time.monotonic_ns()
def utc():return dt.datetime.now(dt.timezone.utc)
def stamp(s):
 t=dt.datetime.fromisoformat(s);req(t.tzinfo is not None,'UTC timestamp missing timezone');return t
def read(p):return json.loads(p.read_text())
def dump(p,x):
 with p.open('x')as f:json.dump(x,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
def emit(f,x):
 f.write(json.dumps(x,separators=(',',':'),sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
def boundaries(a,wall):
 req(wall>=STOP,'not actual 15:00Z boundary')
 switch=B/'night/claimsafe-v1-to-v2-switch-20261230.json';req(sha(switch)==SWITCH,'switch pin')
 sw=read(switch);req(sw['first_v2_wave']==181 and sw['active_gate_sha256']==GATE and sw['status']=='PRE_SWITCH_V1_TERMINAL_VERIFIED','switch status')
 gate=N/sw['active_gate'];req(sha(gate)==GATE,'active gate pin')
 st=N/'night-status.json';state=read(st)
 req(state['status']=='DEADLINE_COMPLETE' and state['controller']=='CLAIMSAFE_V2'and state['gate_sha256']==GATE,'V2 not clean terminal')
 t=stamp(state['updated_utc']);req(STOP-dt.timedelta(seconds=90)<=t<=wall+dt.timedelta(seconds=5),'terminal UTC')
 log=N/'night-controller-v2.log';last=None
 for l in log.open():
  try:j=json.loads(l)
  except json.JSONDecodeError:continue
  if isinstance(j,dict)and j.get('status')=='WAVE_COMPLETE':last=j
 req(last and last['controller']=='CLAIMSAFE_V2'and last['gate_sha256']==GATE and stamp(last['stop_utc'])==STOP and last['next_wave']==state['next_wave'] and last['last_wave']==state['next_wave']-1 and last['totals']==state['totals'] and last['workers']==6,'V2 final log/terminal mismatch')
 vp=N/'runs'/f"wave-{last['last_wave']:03d}"/'verified/verified.json';req(sha(vp)==last['receipt_sha256'],'V2 last receipt pin');v=read(vp);req(v['schema']=='RAM72_CLAIMSAFE_VERIFIED_V2'and v['gate_sha256']==GATE and v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY','V2 last receipt scope')
 req(sha(a.qa)==a.qa_sha,'QA pin');q=read(a.qa)
 req(q['status']=='COMPLETE_FIXED_COHORT_QUARANTINE_ONLY' and q['scope']=='no clearance'and q['first_wave']==181 and q['target_complete']==10000,'QA exact cohort')
 req(set(q['primary_by_budget'])=={'10000','20000'}and sum(x['games']for x in q['primary_by_budget'].values())==10000,'QA primary count')
 cohort=q['cohort'];req(len(cohort)>=10000 and len({x['gid']for x in cohort})==len(cohort) and len({x['seed']for x in cohort})==len(cohort),'QA unique cohort')
 c=q['cutoff'];req(c['gid']==cohort[-1]['gid']and 181<=c['wave']<state['next_wave'],'QA cutoff')
 req(sum(x['status']in ('NATURAL_ELIGIBLE','HELD_AMBIGUOUS')for x in cohort)==10000,'QA eligible/held count')
 inventory={}
 for r in q['raw_inventory']:
  w=r['wave'];worker=r['worker'];req(181<=w<=c['wave'] and re.fullmatch(r'worker-[0-5]',worker),'QA inventory identity')
  if w not in inventory:
   v=read(N/'runs'/f'wave-{w:03d}'/'verified/verified.json');req(v['schema']=='RAM72_CLAIMSAFE_VERIFIED_V2'and v['gate_sha256']==GATE and v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY','QA wave gate')
   inventory[w]={x['path']:x['receipt_sha256']for x in v['workers']}
  req(inventory[w].get(worker)==r['receipt_sha256'],'QA worker verified ref')
  wrp=N/'runs'/f'wave-{w:03d}'/worker/'receipt.json';req(sha(wrp)==r['receipt_sha256'],'QA worker receipt');wr=read(wrp)
  req(wr['gate_sha256']==GATE and wr['attempts_sha256']==r['attempts_sha256']and wr['ledger_sha256']==r['ledger_sha256'],'QA raw receipt binding')
 req(set(inventory)==set(range(181,c['wave']+1)) and len(q['raw_inventory'])==6*len(inventory) and len({(x['wave'],x['worker'])for x in q['raw_inventory']})==len(q['raw_inventory']),'QA inventory complete')
 return dict(status_sha=sha(st),controller_log_sha=sha(log),last_wave=last['last_wave'],last_receipt_sha=sha(vp),gate_sha=GATE,switch_sha=SWITCH,qa_sha=a.qa_sha,qa_cutoff=c,qa_target=10000)
def lease(a,wall):
 req(sha(a.lease)==a.lease_sha,'lease artifact pin');l=read(a.lease)
 req(l['schema']=='SEE_TIMED_ROOT_LEASE_V1' and l['lease_id']==a.lease_id and l['cpus']==list(a.cpus)and l['monitor_cpu']==a.monitor_cpu and l['no_other_jobs_verified']is True and l['training_locked']is True,'external root lease attestations')
 req(l['qa_sha']==a.qa_sha and l['gate_sha']==GATE and l['manifest_sha']==MF and l['source_key_sha']==SOURCE_KEYS and l['source_gid_sha']==SOURCE_GIDS,'lease pins')
 issued=stamp(l['issued_utc']);expiry=stamp(l['expires_utc']);req(STOP<=issued<=wall+dt.timedelta(seconds=5) and 0<=(wall-issued).total_seconds()<=300 and (expiry-wall).total_seconds()>=a.lease_seconds,'lease freshness/expiry')
 req(l['gid_sidecar_sha']==SIDECAR and re.fullmatch(r'quarantine-gate-claimsafe-v2-[a-zA-Z0-9-]+\.json',l['prospective_gate_file']) and re.fullmatch(r'[0-9a-f]{64}',l['prospective_gate_sha']),'prospective gate/GID hold lease pins')
 return l
def hold_proof(l):
 import numpy as np
 gp=N/l['prospective_gate_file'];req(sha(gp)==l['prospective_gate_sha'],'latest prospective gate pin')
 g=read(gp);req(g['scope']=='QUARANTINE_ONLY' and g['quarantine_only']is True and g['own_only']is True,'prospective gate scope')
 di=g['known_all_digests'];d=(N/di['path']).resolve();req(d.is_relative_to(N)and sha(d)==di['sha256'] and d.stat().st_size%8==0,'prospective digest pin')
 src=P/'eval-only-source-paths.hex';gid=P/'eval-only-source-game-ids.txt';req(sha(src)==SOURCE_KEYS and sha(gid)==SOURCE_GIDS,'source key/GID pins')
 keys=[bytes.fromhex(x)for x in src.read_text().splitlines()];req(len(keys)==28132 and len(set(keys))==len(keys)and all(len(k)==25 for k in keys),'source path inventory')
 arr=np.memmap(d,dtype='<u8',mode='r');req(len(arr)>0 and np.all(arr[1:]>arr[:-1]),'prospective digest sorted')
 vals=np.array([int.from_bytes(hashlib.sha256(k).digest()[:8],'little')for k in keys],dtype='<u8');ix=np.searchsorted(arr,vals)
 req(np.all(ix<len(arr)) and np.all(arr[ix]==vals),'prospective source key coverage')
 ids={int(x)for x in gid.read_text().splitlines()};m=read(P/'manifest.json');req(len(ids)==200 and ids=={x['id']for x in m['starts']},'manifest whole-GID identity')
 sr=HOLD/'receipt.json';req(sha(sr)==SIDECAR,'immutable sidecar receipt');r=read(sr)
 req(r['status']=='PARTIAL_KNOWN_SCOPE_V1_COMPOSABLE_DERIVATIVE_AND_V2_SNAPSHOT_HOLDS_NO_TRAINING' and r['source_gid_sha']==SOURCE_GIDS and r['source_manifest_sha']==MF and r['all_source_gid_count']==200 and r['v1_held_source_gids_observed']==200,'whole GID sidecar scope')
 vr=HOLD/'v1-removals.jsonl';v2=HOLD/'v2-snapshot-removals.jsonl';req(sha(vr)==r['v1_removals_sha'] and sha(v2)==r['v2_snapshot_removals_sha'],'sidecar removal pins')
 observed=set();n=0
 for line in vr.open():
  row=json.loads(line)
  if row['mask']&1:observed.add(row['gid']);n+=1
 req(observed==ids and n==r['v1_held_source_gid_rows'],'all source GID hold coverage')
 return dict(prospective_gate_file=gp.name,prospective_gate_sha=sha(gp),digest_path=di['path'],digest_sha=di['sha256'],source_path_keys=len(keys),source_gid_count=len(ids),gid_sidecar_sha=sha(sr),v1_removals_sha=sha(vr),v2_snapshot_removals_sha=sha(v2))
def set_subreaper():
 libc=ctypes.CDLL(None,use_errno=True);flag=ctypes.c_int()
 req(libc.prctl(36,1,0,0,0)==0 and libc.prctl(37,ctypes.byref(flag),0,0,0)==0 and flag.value==1,'Linux child subreaper unavailable')
 return True
def snapshot(cpus,path):
 rows={}
 for l in pathlib.Path('/proc/stat').read_text().splitlines():
  x=l.split()
  if x and x[0].startswith('cpu')and x[0][3:].isdigit():
   i=int(x[0][3:])
   if i in cpus:rows[str(i)]=list(map(int,x[1:9]))
 req(set(rows)=={str(i)for i in cpus}and all(len(x)==8 for x in rows.values()),'CPU stats unreadable')
 mem={x.split(':',1)[0]:int(x.split()[1])*1024 for x in pathlib.Path('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:')}
 load=pathlib.Path('/proc/loadavg').read_text().split();runnable=int(load[3].split('/')[0])
 return dict(monotonic_ns=now(),utc=utc().isoformat(),cpu_ticks=rows,mem_available=mem['MemAvailable'],disk_free=shutil.disk_usage(path).free,loadavg=[float(x)for x in load[:3]],runnable=runnable,visible_cpu_count=sum(x.startswith('cpu')and x[3:4].isdigit()for x in pathlib.Path('/proc/stat').read_text().splitlines()))
def rates(previous,current):
 got={}
 for k,x in current['cpu_ticks'].items():
  d=[a-b for a,b in zip(x,previous['cpu_ticks'][k])];total=sum(d);req(all(v>=0 for v in d)and total>0,'nonmonotonic CPU stats')
  got[k]=dict(idle=d[3]/total,steal=d[7]/total,iowait=d[4]/total,busy=(d[0]+d[1]+d[2]+d[5]+d[6])/total,total_ticks=total)
 return got
def preflight(r):
 return all(x['idle']>=.80 and x['steal']<=.10 and x['iowait']<=.05 for x in r.values())
def pressure(s,r,streak,disk):
 if s['disk_free']<disk:return 'DISK_FLOOR'
 if s['mem_available']<MEM_FLOOR:return 'MEMORY_FLOOR'
 mx=lambda k:max(x[k]for x in r.values());mean=lambda k:sum(x[k]for x in r.values())/len(r)
 if mx('steal')>.50:return 'EXTREME_STEAL'
 bad={'STEAL':mx('steal')>.15 or mean('steal')>.10,'IOWAIT':mx('iowait')>.25 or mean('iowait')>.10,'RUNQUEUE':s['runnable']>s['visible_cpu_count']+2}
 for k,v in bad.items():streak[k]=streak.get(k,0)+1 if v else 0
 return next((k+'_SUSTAINED'for k,n in streak.items()if n>=3),None)
def parse_stat(text):
 p,tail=text.split(' (',1);name,_,suffix=tail.rpartition(') ');x=suffix.split()
 return dict(pid=int(p),name=name,state=x[0],ppid=int(x[1]),pgid=int(x[2]),sid=int(x[3]),start=int(x[19]))
def proc_table():
 out={}
 for p in pathlib.Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:t=parse_stat((p/'stat').read_text());out[t['pid']]=t
  except (FileNotFoundError,ProcessLookupError,PermissionError,ValueError,IndexError):continue
 return out
def identity(t):return (t['pid'],t['start'])
def descendants(table,anchor,known,groups,subreaper=None):
 # Establish identity only via live exact anchor/parent chain or exact known member
 # of an already authenticated group. Never authorize a reused PID solely by number.
 accepted={pid for pid,t in table.items()if identity(t)in known}
 if anchor[0]in table and identity(table[anchor[0]])==anchor:accepted.add(anchor[0])
 # A verified sole-child subreaper can adopt only runner descendants. No other
 # subprocess is spawned by watchdog; pre-Popen children inventory must be empty.
 if subreaper is not None:
  self_pid,self_start=subreaper;req(self_pid in table and identity(table[self_pid])==subreaper,'subreaper identity drift')
  accepted.update(pid for pid,t in table.items()if t['ppid']==self_pid and t['start']>=self_start)
 change=True
 while change:
  before=len(accepted)
  accepted.update(pid for pid,t in table.items()if t['ppid']in accepted)
  for pid in list(accepted):
   t=table[pid]
   if t['pid']==t['pgid']==t['sid']:groups.add((t['pgid'],t['start']))
  for pg,start in groups:
   lead=table.get(pg)
   anchored=bool(lead and identity(lead)==(pg,start)and pg in accepted)
   anchored|=any(table[pid]['pgid']==pg and table[pid]['sid']==pg and identity(table[pid])in known for pid in accepted)
   if anchored:accepted.update(pid for pid,t in table.items()if t['pgid']==pg and t['sid']==pg)
  change=len(accepted)>before
 known.update(identity(table[pid])for pid in accepted)
 return [table[pid]for pid in sorted(accepted)]
def signal_exact(t,sig):
 try:
  fd=os.pidfd_open(t['pid'])
  try:
   cur=parse_stat(pathlib.Path(f"/proc/{t['pid']}/stat").read_text())
   if identity(cur)!=identity(t):return 'PID_REUSED_NOT_SIGNALED'
   signal.pidfd_send_signal(fd,sig);return 'SIGNALED'
  finally:os.close(fd)
 except (FileNotFoundError,ProcessLookupError):return 'ALREADY_GONE'
def own_scan(anchor,known,groups,subreaper=None):
 table=proc_table();own=descendants(table,anchor,known,groups,subreaper)
 for t in own:
  try:t['affinity']=sorted(os.sched_getaffinity(t['pid']))
  except ProcessLookupError:t['affinity']=None
 return own,table
def cleanup(p,anchor,known,groups,log,subreaper):
 # First allow runner's own SIGTERM handler to reap its setsid workers.
 forced=[];own,_=own_scan(anchor,known,groups,subreaper)
 if p.poll()is None:
  t=next((x for x in own if identity(x)==anchor),None)
  if t:
   result=signal_exact(t,signal.SIGTERM);forced.append((identity(t),'TERM',result));emit(log,dict(event='signal',utc=utc().isoformat(),process=t,sig='TERM',result=result))
 for _ in range(10):
  own,_=own_scan(anchor,known,groups,subreaper)
  if not any(t['state']!='Z'for t in own):break
  time.sleep(.2)
 # Signal only exact authenticated remaining descendants, including setsid members;
 # terminate workers before their children and rescan for orphans/newly observed members.
 for _ in range(4):
  own,table=own_scan(anchor,known,groups,subreaper);live=[t for t in own if t['state']!='Z']
  if not live:break
  for t in sorted(live,key=lambda t:(t['pid']!=t['pgid'],t['pid'])):
   result=signal_exact(t,signal.SIGKILL);forced.append((identity(t),'KILL',result));emit(log,dict(event='signal',utc=utc().isoformat(),process=t,sig='KILL',result=result))
  time.sleep(.2)
 try:p.wait(timeout=2)
 except subprocess.TimeoutExpired:pass
 # Popen has now reaped direct runner. Reap any exact adopted zombie child;
 # never waitpid(-1), to avoid stealing Popen's runner exit status.
 reaped=[]
 for _ in range(3):
  own,table=own_scan(anchor,known,groups,subreaper)
  for t in own:
   if t['ppid']==subreaper[0]and t['state']=='Z'and t['pid']!=p.pid:
    try:
     cur=parse_stat(pathlib.Path(f"/proc/{t['pid']}/stat").read_text())
     if identity(cur)==identity(t)and cur['ppid']==subreaper[0]:
      pid,status=os.waitpid(t['pid'],os.WNOHANG)
      if pid:reaped.append((identity(t),status));emit(log,dict(event='reaped',process=t,status=status,utc=utc().isoformat()))
    except (FileNotFoundError,ProcessLookupError,ChildProcessError):pass
  time.sleep(.1)
 own,table=own_scan(anchor,known,groups,subreaper)
 # Residual unanchored group with unknown members is not killed (PID reuse risk),
 # but prevents clearance; root must check namespace independently.
 unknown=[t for t in table.values()if any(t['pgid']==pg and t['sid']==pg for pg,start in groups)and identity(t)not in known and t['state']!='Z']
 return [t for t in own if t['state']!='Z' or t['ppid']==subreaper[0]],unknown,forced,reaped
def main():
 ap=argparse.ArgumentParser()
 for k in ('qa','lease','run-out','watch-out'):ap.add_argument('--'+k,type=pathlib.Path,required=True)
 for k in ('qa-sha','lease-sha','lease-id'):ap.add_argument('--'+k,required=True)
 ap.add_argument('--cpus',type=lambda x:tuple(map(int,x.split(','))),required=True);ap.add_argument('--monitor-cpu',type=int,required=True)
 ap.add_argument('--seconds',type=int,required=True);ap.add_argument('--lease-seconds',type=int,required=True);ap.add_argument('--floor-bytes',type=int,required=True)
 a=ap.parse_args();wall=utc();start=now()
 for k in ('qa','lease','run_out','watch_out'):setattr(a,k,getattr(a,k).resolve())
 req(wall>=STOP and 4<=len(a.cpus)<=6 and len(set(a.cpus))==len(a.cpus) and a.monitor_cpu not in a.cpus and (set(a.cpus)|{a.monitor_cpu})<=os.sched_getaffinity(0),'boundary or CPU lease')
 req(a.floor_bytes>=DISK_MIN and 0<a.seconds<=4200 and a.seconds+20<=a.lease_seconds<=a.seconds+60 and hasattr(os,'pidfd_open')and hasattr(signal,'pidfd_send_signal'),'resource bounds/pidfd')
 req(not a.run_out.exists()and not a.watch_out.exists()and a.run_out.parent==a.watch_out.parent and a.run_out.parent.is_dir(),'fresh sibling output')
 for f,h in [(RUNNER,RUN_SHA),(AUDIT,AUDIT_SHA),(P/'manifest.json',MF),(P/'eval-only-source-paths.hex',SOURCE_KEYS),(P/'eval-only-source-game-ids.txt',SOURCE_GIDS),(F/'see-promotion-fix/blackthink-see-base',BASE),(F/'see-discovered-check-fix/blackthink-see-discovery',CAND),(N/'g3-e04.bnn',NET)]:req(sha(f)==h,'artifact pin '+str(f))
 l=lease(a,wall);deadline=start+a.lease_seconds*10**9
 # Read-only open of existing lock; never create, truncate or alter production state.
 lock=(N/'night-controller.lock').open('rb')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:lock.close();raise RuntimeError('V2 lock busy; no launch')
 a.watch_out.mkdir();log=(a.watch_out/'monitor.jsonl').open('x')
 p=None;anchor=None;known=set();groups=set();reason='PREFLIGHT_BLOCK';boundary=None;hold=None;subreaper=None;survivors=[];unknown=[];forced=[];reaped=[];streak={};last=None;sample_count=0;stop_requested=False
 def handle(sig,frame):
  nonlocal stop_requested
  stop_requested=True
 signal.signal(signal.SIGTERM,handle);signal.signal(signal.SIGINT,handle)
 try:
  boundary=boundaries(a,utc());hold=hold_proof(l)
  # Retain exact terminal evidence before producer can ever restart after lock release.
  for src,name,expected in [(N/'night-status.json','terminal-status.json',boundary['status_sha']),(N/'night-controller-v2.log','terminal-controller.log',boundary['controller_log_sha']),(N/'runs'/f"wave-{boundary['last_wave']:03d}"/'verified/verified.json','terminal-last-receipt.json',boundary['last_receipt_sha']),(N/hold['prospective_gate_file'],'prospective-gate.json',hold['prospective_gate_sha']),(HOLD/'receipt.json','gid-sidecar-receipt.json',SIDECAR)]:
   dest=a.watch_out/name;shutil.copyfile(src,dest);req(sha(dest)==expected,'retained proof pin')
  req(set_subreaper(),'subreaper setup');table=proc_table();subreaper=identity(table[os.getpid()]);req(not any(t['ppid']==subreaper[0]for t in table.values()),'preexisting child of watchdog')
  # Watchdog remains on the monitor CPU; runner inherits full original allowed
  # affinity until it pins its own monitor parent, so don't narrow wrapper before spawn.
  base=snapshot(a.cpus,a.watch_out);emit(log,dict(event='preflight_start',snapshot=base,boundary=boundary,hold=hold,subreaper_identity=subreaper))
  req(base['disk_free']>=a.floor_bytes and base['mem_available']>=MEM_FLOOR,'preflight disk/memory')
  time.sleep(5);s=snapshot(a.cpus,a.watch_out);r=rates(base,s)
  emit(log,dict(event='preflight_end',snapshot=s,rates=r,pass_idle=preflight(r)))
  req(preflight(r)and s['disk_free']>=a.floor_bytes and s['mem_available']>=MEM_FLOOR and not stop_requested,'preflight idle/steal/io/resources')
  req(now()+a.seconds*10**9+5_000_000_000<deadline,'remaining lease too short')
  cmd=[sys.executable,'-B',str(RUNNER),'--manifest',str(P/'manifest.json'),'--base',str(F/'see-promotion-fix/blackthink-see-base'),'--candidate',str(F/'see-discovered-check-fix/blackthink-see-discovery'),'--net',str(N/'g3-e04.bnn'),'--out',str(a.run_out),'--cpus',','.join(map(str,a.cpus)),'--monitor-cpu',str(a.monitor_cpu),'--seconds',str(a.seconds),'--floor-bytes',str(a.floor_bytes),'--lease-id',a.lease_id]
  setup=dict(schema='SEE_TIMED_WATCHDOG_V1',lease_id=a.lease_id,lease_sha=a.lease_sha,qa_sha=a.qa_sha,watchdog_sha=sha(__file__),runner_sha=RUN_SHA,audit_sha=AUDIT_SHA,manifest_sha=MF,source_key_sha=SOURCE_KEYS,source_gid_sha=SOURCE_GIDS,cpus=list(a.cpus),monitor_cpu=a.monitor_cpu,seconds=a.seconds,lease_seconds=a.lease_seconds,deadline_ns=deadline,floor_bytes=a.floor_bytes,mem_floor=MEM_FLOOR,interval_seconds=INTERVAL,command=cmd,boundary=boundary,hold=hold,subreaper_identity=subreaper,subreaper_enabled=True,start_utc=wall.isoformat(),metrics='proc/stat, loadavg, meminfo, disk; no PSI/cgroup/dedicated claim')
  dump(a.watch_out/'setup.json',setup)
  with (a.watch_out/'runner.log').open('xb')as output:
   p=subprocess.Popen(cmd,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
   anchor=(p.pid,-1)
   t=parse_stat(pathlib.Path(f'/proc/{p.pid}/stat').read_text());anchor=identity(t);known.add(anchor);groups.add(anchor)
   os.sched_setaffinity(0,{a.monitor_cpu})
   emit(log,dict(event='runner_start',utc=utc().isoformat(),monotonic_ns=now(),runner=t,watchdog_affinity=sorted(os.sched_getaffinity(0))))
   last=s;logged_groups=set(groups)
   reason='RUNNING'
   while p.poll()is None:
    if stop_requested:reason='EXTERNAL_STOP';break
    if now()>=deadline:reason='LEASE_DEADLINE';break
    # Poll child group membership more frequently than pressure samples.
    own,_=own_scan(anchor,known,groups,subreaper)
    if groups-logged_groups:
     emit(log,dict(event='group_discovery',monotonic_ns=now(),utc=utc().isoformat(),groups=sorted(groups-logged_groups),owned=own));logged_groups=set(groups)
    if now()-last['monotonic_ns']>=INTERVAL*10**9:
     s=snapshot(a.cpus,a.watch_out);r=rates(last,s);gap=(s['monotonic_ns']-last['monotonic_ns'])/1e9
     issue='MONITOR_GAP'if gap>15 else pressure(s,r,streak,a.floor_bytes)
     emit(log,dict(event='sample',snapshot=s,rates=r,gap_s=gap,streak=dict(streak),issue=issue,owned=own,known_groups=sorted(groups)));sample_count+=1;last=s
     if issue:reason=issue;break
    time.sleep(.5)
   if reason=='RUNNING':reason='RUNNER_EXIT'if p.returncode==0 and now()<deadline and not stop_requested else'RUNNER_FAILED_OR_LATE'
 except Exception as x:
  reason='PREFLIGHT_BLOCK'if p is None else'WATCHDOG_ERROR'
  emit(log,dict(event='error',reason=reason,error=repr(x),utc=utc().isoformat()))
 finally:
  if p is not None and anchor is not None:
   survivors,unknown,forced,reaped=cleanup(p,anchor,known,groups,log,subreaper)
   if reason=='RUNNER_EXIT' and (any(x[2]=='SIGNALED'for x in forced)or reaped):reason='RUNNER_LEFT_DESCENDANTS'
  elif p is not None:
   # Popen handle known but proc identity was not obtained; no group signal.
   # The live direct child is still owned by Popen.
   if p.poll()is None:p.terminate()
   try:p.wait(timeout=2)
   except subprocess.TimeoutExpired:p.kill();p.wait(timeout=2)
   reason='RUNNER_IDENTITY_FAILED'
  final=snapshot(a.cpus,a.watch_out);final_rates=None;final_gap=None;final_issue=None
  if last is not None and final['monotonic_ns']-last['monotonic_ns']>=1_000_000_000:
   final_rates=rates(last,final);final_gap=(final['monotonic_ns']-last['monotonic_ns'])/1e9
   final_issue='MONITOR_GAP'if final_gap>15 else pressure(final,final_rates,streak,a.floor_bytes)
   if final_issue and reason=='RUNNER_EXIT':reason=final_issue
  if now()>=deadline and reason=='RUNNER_EXIT':reason='LEASE_DEADLINE'
  unchanged=bool(boundary and sha(N/'night-status.json')==boundary['status_sha'] and sha(N/'night-controller-v2.log')==boundary['controller_log_sha']and sha(a.qa)==a.qa_sha and sha(a.lease)==a.lease_sha and hold and sha(N/hold['prospective_gate_file'])==hold['prospective_gate_sha'] and sha(HOLD/'receipt.json')==SIDECAR and sha(P/'eval-only-source-paths.hex')==SOURCE_KEYS and sha(P/'eval-only-source-game-ids.txt')==SOURCE_GIDS)
  if final['disk_free']<a.floor_bytes or final['mem_available']<MEM_FLOOR:reason='FINAL_RESOURCE_FLOOR'
  if survivors or unknown:reason='OWN_GROUP_UNRESOLVED'
  emit(log,dict(event='final',reason=reason,snapshot=final,rates=final_rates,gap_s=final_gap,issue=final_issue,streak=dict(streak),survivors=survivors,unknown_group_members=unknown,forced_signals=forced,reaped_adopted=reaped,boundary_unchanged=unchanged,runner_returncode=None if p is None else p.poll()))
  log.close()
  receipt=dict(status='WATCHDOG_CLEAN'if reason=='RUNNER_EXIT'and unchanged and sample_count>0 else'WATCHDOG_INVALID',reason=reason,runner_returncode=None if p is None else p.poll(),boundary_unchanged=unchanged,owned_survivors=survivors,unknown_group_members=unknown,forced_signals=forced,reaped_adopted=reaped,monitor_sha=sha(a.watch_out/'monitor.jsonl'),samples=sample_count,setup_sha=sha(a.watch_out/'setup.json')if(a.watch_out/'setup.json').exists()else None,runner_receipt_sha=sha(a.run_out/'receipt.json')if(a.run_out/'receipt.json').exists()else None,known_groups=sorted(groups),known_process_identities=sorted(known),stop_utc=utc().isoformat())
  dump(a.watch_out/'receipt.json',receipt)
  fcntl.flock(lock,fcntl.LOCK_UN);lock.close()
 req(receipt['status']=='WATCHDOG_CLEAN','external resource/lease gate invalid; no Elo')
if __name__=='__main__':main()

