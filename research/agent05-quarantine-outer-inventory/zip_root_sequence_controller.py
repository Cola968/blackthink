#!/usr/bin/env python3
"""Root-only fixed sequential ZIP controller. No task execution without exact root pregrant."""
import ctypes, argparse,datetime as dt,hashlib,json,os,pathlib,re,resource,selectors,signal,subprocess,sys,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='ZIP_REPORT_BACKED_GENERIC_SEQUENCE'
DREL='day25-expansion/agent05-quarantine-outer-inventory'
PRODUCER='63e0f5f86d3068a57d69335ac6d8398ff2e70b6a19daf228435f6e2a13097795'
VERIFIER='d2af609432244de67bd648ad6a882a0279b768bbd0e8a9aac8d6e393ceaf3654'
PREFLIGHT='e75cb5d4042d6067a318298294779c875b9db21aa9d91b08e13c70bf2b40bd7f'
INDEPENDENT='37a43efe2a28dfa57b70c7de0a1ea3542973ec612557e64e4c63dc3f90dae5b8'
REVIEW='fcf2e708501b27e8756b949d4ed6f07bc49c7d9fdc0abd623d55cfb2ce5d91bc'
STREAM='9d4d59ea6ba10daa333566f603761c60eead9de7e85f5bc4965e35f7a4919fc4'
HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f'
PRIOR='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09'
GROUPS='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01'
SCHEDULE='0a2dbd4a27fb6738a78e902b4d726e9eb096d455b087d8e67734c9dbc92ffd08'
LOG_CAP=8192;ANCILLARY_CAP=2**20;TOTAL_CAP=16*2**20
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc)
def read_json(raw):
 def unique(pairs):
  d={}
  for k,v in pairs:need(k not in d,'duplicate JSON field');d[k]=v
  return d
 def reject(k):raise ValueError('nonfinite JSON constant')
 return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
def issha(x):return type(x)is str and re.fullmatch('[0-9a-f]{64}',x)is not None
def pth(root,rel):
 need(type(rel)is str and not P(rel).is_absolute()and '..'not in P(rel).parts,'relative path')
 f=root/rel;need(f.resolve()==f and f.is_file()and not f.is_symlink(),'regular immutable path')
 return f
def write_new(f,b):
 need(not f.exists()and not f.is_symlink()and f.parent.resolve()==f.parent,'fresh exact controller artifact')
 with f.open('xb')as q:q.write(b);q.flush();os.fsync(q.fileno())
 need(f.read_bytes()==b,'controller artifact readback')
 return sha(b)
def verify_file(root,rel,h):
 f=pth(root,rel);b=f.read_bytes();need(sha(b)==h,'exact root control pin '+rel);return f,b
# Direct children stay in the dedicated outer timeout process group. Subreaper
# additionally adopts escaped/orphaned descendants; never signal a PID by number
# without checking its immutable starttime and obtaining a pidfd.
STOP_SIGNAL=None
CLEAN_ENV=dict(PATH='/usr/bin:/bin',LANG='C',LC_ALL='C',TZ='UTC',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
def stop_handler(signum,frame):
 global STOP_SIGNAL
 STOP_SIGNAL=signum
def process_stat(pid):
 try:
  t=(P('/proc')/str(pid)/'stat').read_text();r=t[t.rfind(')')+2:].split()
  return (r[0],int(r[1]),int(r[2]),int(r[19]))
 except (FileNotFoundError,ProcessLookupError):return None
def subreaper():
 libc=ctypes.CDLL(None,use_errno=True)
 need(libc.prctl(36,1,0,0,0)==0,'PR_SET_CHILD_SUBREAPER')
 need(hasattr(os,'pidfd_open')and hasattr(signal,'pidfd_send_signal'),'pidfd required')
def descendants():
 rows={}
 for d in P('/proc').iterdir():
  if d.name.isdigit():
   try:r=process_stat(int(d.name))
   except PermissionError:continue
   if r:rows[int(d.name)]=r
 mine={os.getpid()};changed=True
 while changed:
  n={p for p,r in rows.items()if r[1]in mine}-mine;changed=bool(n);mine.update(n)
 return {p:rows[p] for p in mine-{os.getpid()}}
def signal_identity(pid,start,sig):
 try:fd=os.pidfd_open(pid)
 except ProcessLookupError:return
 try:
  r=process_stat(pid)
  if r and r[3]==start:signal.pidfd_send_signal(fd,sig)
 except ProcessLookupError:pass
 finally:os.close(fd)
def reap_adopted(p):
 p.poll()
 # Wait only for adopted children, never unrelated processes.
 for pid,r in descendants().items():
  if pid!=p.pid and r[1]==os.getpid()and r[0]in ('Z','X'):
   try:os.waitpid(pid,os.WNOHANG)
   except ChildProcessError:pass
def cleanup(p):
 for sig,seconds in ((signal.SIGTERM,.4),(signal.SIGKILL,2)):
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   reap_adopted(p);rows=descendants()
   if not rows:return
   for pid,r in rows.items():signal_identity(pid,r[3],sig)
   time.sleep(.025)
 reap_adopted(p);need(not descendants(),'descendant cleanup failed')
def live_resources(root):
 mem=int(next(l.split()[1]for l in P('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')))
 need(mem>=1024*1024,'live available memory floor')
 sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'preserve source/storage floor')
def run_process(argv,expiry,mono_deadline,log_path,exit_path,guard=lambda:None):
 need(not log_path.exists()and not exit_path.exists(),'existing process witness')
 need(not descendants(),'unexpected preexisting descendant')
 subreaper();start=utc();t0=time.monotonic();deadline=min(mono_deadline,t0+(expiry-start).total_seconds());need(deadline>t0 and STOP_SIGNAL is None,'process deadline or signal')
 guard()
 p=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=False,env=CLEAN_ENV)
 sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ);os.set_blocking(p.stdout.fileno(),False);data=bytearray();reason=None
 try:
  eof=False
  while True:
   if STOP_SIGNAL is not None:reason='external stop signal';break
   if utc()>=expiry or time.monotonic()>=deadline:reason='absolute deadline';break
   guard()
   rows=descendants()
   if any(pid!=p.pid for pid in rows):reason='unexpected subprocess descendant';break
   if p.pid in rows and rows[p.pid][2]!=os.getpgrp():reason='child escaped outer process group';break
   for key,_ in sel.select(timeout=min(.1,max(0,deadline-time.monotonic()))):
    try:b=os.read(key.fd,4096)
    except BlockingIOError:continue
    if not b:
     sel.unregister(key.fileobj);eof=True
    else:
     room=LOG_CAP-len(data);data.extend(b[:max(0,room)])
     if len(b)>room:reason='stdout/stderr cap';break
   if reason:break
   if p.poll()is not None and eof:break
  if reason is not None:cleanup(p)
  rc=p.wait(timeout=2);reap_adopted(p)
  if descendants():reason=reason or 'descendant after exit';cleanup(p)
  if rc!=0:reason=reason or 'nonzero actual process exit'
  if STOP_SIGNAL is not None:reason=reason or 'external stop signal'
  if utc()>=expiry or time.monotonic()>=deadline:reason=reason or 'terminal deadline exhausted'
  guard()
 except BaseException as exc:
  reason=reason or ('controller subprocess exception: '+type(exc).__name__);cleanup(p);rc=p.wait(timeout=2)
 finally:
  sel.close();p.stdout.close()
  if p.poll()is None or descendants():cleanup(p)
 need(not descendants(),'no active or zombie descendants at terminal')
 log_sha=write_new(log_path,bytes(data));exit_sha=write_new(exit_path,(str(rc)+'\n').encode())
 return dict(actual_pid=p.pid,actual_process_group=os.getpgrp(),actual_exit=rc,no_active_process_group=True,zombie_members=[],started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-t0,log_sha256=log_sha,exit_sha256=exit_sha,terminal_block_reason=reason)
def authorization_template(runner,verifier,review,cpu,lo,hi):
 return dict(schema='RAM_ZIP_SEQUENCE_CONTROLLER_AUTHORIZATION_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,controller_sha256=runner,producer_sha256=PRODUCER,independent_verifier_sha256=verifier,independent_stream_helper_sha256=STREAM,independent_zip1_helper_sha256=HELPER,generic_static_review_sha256=REVIEW,central_preflight_receipt_sha256=PREFLIGHT,independent_central_receipt_sha256=INDEPENDENT,start_batch=3,end_batch=29,cpu=cpu,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),max_ancillary_bytes=ANCILLARY_CAP,max_total_archive_receipts_bytes=TOTAL_CAP,max_process_wall_seconds=300,stop_on_first_fault=True,strict_actual_process_exit_witness=True,exclusive_one_cpu=True,no_other_heavy_jobs=True,member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,no_public_upload=True,pc_off=True,budget_eur=0)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--authorization',required=True);ap.add_argument('--authorization-sha',required=True);ap.add_argument('--independent-verifier',required=True);ap.add_argument('--independent-review',required=True);a=ap.parse_args();root=P(a.root).resolve()
 folder=root/DREL;control=pth(root,a.authorization);raw=control.read_bytes();need(sha(raw)==a.authorization_sha and issha(a.authorization_sha),'actual external root authorization SHA')
 auth=read_json(raw);need(raw==canon(auth),'canonical exact root authorization');lo=dt.datetime.fromisoformat(auth['issued_utc']);hi=dt.datetime.fromisoformat(auth['expires_utc'])
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=5400 and type(auth['cpu'])is int and auth['cpu']in os.sched_getaffinity(0),'current root exclusive controller interval/cpu')
 verifier=pth(root,a.independent_verifier);vh=sha(verifier.read_bytes());review_path,_=verify_file(root,a.independent_review,REVIEW)
 need(issha(auth['independent_verifier_sha256'])and vh==VERIFIER==auth['independent_verifier_sha256']and canon(auth)==canon(authorization_template(sha(P(__file__).read_bytes()),vh,REVIEW,auth['cpu'],lo,hi)),'exact root fixed controller authorization')
 # Root launches under a dedicated GNU timeout (default process group, not --foreground).
 parent=process_stat(os.getppid());need(parent and parent[2]==os.getpgrp()==os.getppid() and P('/proc/'+str(os.getppid())+'/exe').resolve().name=='timeout','dedicated outer timeout mandatory')
 subreaper();signal.signal(signal.SIGTERM,stop_handler);signal.signal(signal.SIGINT,stop_handler)
 os.sched_setaffinity(0,{auth['cpu']});resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));outer_deadline=time.monotonic()+(hi-utc()).total_seconds()
 producer,_=verify_file(root,DREL+'/zip_generic_batch_member_proof.py',PRODUCER)
 pf,pr=verify_file(root,DREL+'/E116-CENTRAL-ACTUAL.json',PREFLIGHT);inf,ir=verify_file(root,DREL+'/E116-AG07-ACTUAL.json',INDEPENDENT)
 prior,_=verify_file(root,DREL+'/OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR);groups,_=verify_file(root,DREL+'/ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json',GROUPS);schedule,_=verify_file(root,DREL+'/ZIP-REMAINING-CANDIDATE-SEQUENCE-DRAFT.json',SCHEDULE)
 p=read_json(pr);i=read_json(ir);need(i['all_group_central_rows_exact']is True and i['preflight_receipt_sha256']==PREFLIGHT and p['batches_sha256']==i['batches_sha256']==sha(canon(p['batches']))and p['blocked_groups']==[] and p['member_payload_bytes_read']==0 and p['actual_member_decode']is False,'actual exact central scope receipts')
 batches={b['batch_index']:b for b in p['batches']};need(list(batches)==list(range(3,30)),'exact fixed sequence')
 for n in batches:need(not any(folder.glob(f'ZIP-SEQUENCE-BATCH-{n:03d}-*')),'sequence artifact already exists; no implicit restart')
 def remaining_guard(current,used,ancillary):
  need(utc()<hi and time.monotonic()<outer_deadline,'root controller absolute deadline');need(control.read_bytes()==raw,'root pregrant drift')
  live_resources(root);need(STOP_SIGNAL is None,'external stop signal')
  rem=sum(z['producer_receipt_upper_bytes']+z['independent_receipt_upper_bytes']for n,z in batches.items()if n>=current)
  need(ancillary<=ANCILLARY_CAP and len(pr)+len(ir)+p['previous_actual_archive_receipt_bytes']+used+rem+ANCILLARY_CAP<=TOTAL_CAP,'combined archive receipts + reserved controller metadata cap')
 def fresh():
  now=utc();end=min(hi,now+dt.timedelta(seconds=300));need((end-now).total_seconds()>=5,'insufficient remaining root interval');return now,end
 def rel(f):return str(f.relative_to(root))
 startfile=folder/'ZIP-SEQUENCE-ROOT-CONTROLLER-START.json'
 failure=folder/'ZIP-SEQUENCE-ROOT-CONTROLLER-FAILURE.json'
 need(not failure.exists()and not (folder/'ZIP-SEQUENCE-ROOT-CONTROLLER-TERMINAL.json').exists(),'existing terminal; no restart')
 startbytes=canon(dict(schema='RAM_ZIP_SEQUENCE_CONTROLLER_START_V1',controller_authorization_sha256=a.authorization_sha,controller_sha256=sha(P(__file__).read_bytes()),pid=os.getpid(),starttime=process_stat(os.getpid())[3],outer_pgid=os.getpgrp(),issued_utc=utc().isoformat(),start_batch=3,end_batch=29))
 write_new(startfile,startbytes)
 global FAILURE_CONTEXT
 FAILURE_CONTEXT=(failure,a.authorization_sha,sha(startbytes))
 chain=[];witness_chain=[];used=0;ancillary=len(startbytes)
 for n,b in batches.items():
  remaining_guard(n,used,ancillary)
  # Durable exact root terminal witnesses and actual exit files are revalidated before the next lease.
  for row,w in zip(chain,witness_chain):
   prev=f"ZIP-SEQUENCE-BATCH-{row['batch_index']:03d}"
   need((folder/(prev+'-PRODUCER-EXIT.txt')).read_bytes()==b'0\n'and (folder/(prev+'-AG07-EXIT.txt')).read_bytes()==b'0\n','prior actual exit witness drift')
   need(sha((folder/(prev+'-PRODUCER.json')).read_bytes())==row['producer_receipt_sha256']and sha((folder/(prev+'-AG07.json')).read_bytes())==row['independent_receipt_sha256'],'prior actual receipt drift')
   pw=(folder/(prev+'-PRODUCER-TERMINAL.json')).read_bytes();iw=(folder/(prev+'-AG07-TERMINAL.json')).read_bytes()
   need(sha(pw)==w['producer_witness_sha256']and sha(iw)==w['independent_witness_sha256'] and all(read_json(z)['actual_exit']==0 and read_json(z)['no_active_process_group']is True for z in (pw,iw)),'prior root actual terminal witness drift')
  bsha=sha(canon(b));csha=sha(canon(chain));st,expires=fresh()
  stem=f'ZIP-SEQUENCE-BATCH-{n:03d}';pp=folder/(stem+'-PRODUCER.json');ip=folder/(stem+'-AG07.json')
  pl=folder/(stem+'-PRODUCER-LEASE.json');il=folder/(stem+'-AG07-LEASE.json')
  log=folder/(stem+'-PRODUCER-LOG.txt');ex=folder/(stem+'-PRODUCER-EXIT.txt');wit=folder/(stem+'-PRODUCER-TERMINAL.json')
  binding=dict(runner_sha256=PRODUCER,static_review_sha256=REVIEW,central_preflight_receipt_sha256=PREFLIGHT,independent_central_receipt_sha256=INDEPENDENT,batch_sha256=bsha,previous_receipt_chain_sha256=csha)
  ld=dict(schema='AG05_ZIP_GENERIC_BATCH_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,batch_index=n,lease_id=f'DOT-ZIP-GENERIC-{n:03d}-PRODUCER-'+st.strftime('%Y%m%dT%H%M%SZ'),issued_utc=st.isoformat(),expires_utc=expires.isoformat(),bindings=binding,cpu=auth['cpu'],max_cpu_threads=1,max_receipt_bytes=b['producer_receipt_upper_bytes'],decoded_batch_cap=128*2**20,exclusive_member_hash_only=True,no_other_heavy_jobs=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
  lsha=write_new(pl,canon(ld))
  argv=[sys.executable,'-B',str(producer),'--root',str(root),'--preflight',rel(pf),'--preflight-sha',PREFLIGHT,'--independent-central',rel(inf),'--independent-central-sha',INDEPENDENT,'--batch-index',str(n),'--independent-review',rel(review_path),'--lease',rel(pl),'--out',rel(pp)]
  t=run_process(argv,expires,outer_deadline,log,ex,lambda:remaining_guard(n,used,ancillary));pbytes=pp.read_bytes()if pp.is_file()else b'';t.update(schema='RAM_ZIP_BATCH_PRODUCER_TERMINAL_WITNESS_V1',batch_index=n,producer_lease_sha256=lsha,producer_receipt_sha256=sha(pbytes)if pbytes else None,controller_authorization_sha256=a.authorization_sha,previous_receipt_chain_sha256=csha);wsha=write_new(wit,canon(t));ancillary+=sum(f.stat().st_size for f in (pl,log,ex,wit))
  need(t['actual_exit']==0 and t['no_active_process_group']is True and t['terminal_block_reason']is None and pbytes and len(pbytes)<=b['producer_receipt_upper_bytes'],'actual producer terminal fault; sequence stopped')
  prod=read_json(pbytes);need(prod['schema']=='AG05_ZIP_GENERIC_BATCH_MEMBER_PROOF_RECEIPT_V1'and prod['status']=='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING'and prod['bindings']==binding and prod['root_lease_sha256']==lsha and prod['unresolved_count']==0 and prod['all_members_exact_classified']is True and prod['actual_decoded_bytes']==b['actual_declared_decoded_bytes']and prod['groups_sha256']==sha(canon(prod['groups']))and prod['actual_raw_legal_history_replayed']is False and prod['no_global_dedupe_authorized']is True,'producer exact receipt failed, sequence stopped')
  used+=len(pbytes);remaining_guard(n+1,used+b['independent_receipt_upper_bytes'],ancillary)
  st,expires=fresh();ibind=dict(**binding,producer_receipt_sha256=sha(pbytes),producer_lease_sha256=lsha,verifier_sha256=vh,independent_stream_helper_sha256=STREAM,independent_zip1_helper_sha256=HELPER,producer_exit_sha256=t['exit_sha256'])
  ild=dict(schema='AG07_ZIP_GENERIC_BATCH_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,batch_index=n,lease_id=f'DOT-ZIP-GENERIC-{n:03d}-AG07-'+st.strftime('%Y%m%dT%H%M%SZ'),issued_utc=st.isoformat(),expires_utc=expires.isoformat(),bindings=ibind,producer_exit=0,no_active_producer_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=b['independent_receipt_upper_bytes'],decoded_batch_cap=128*2**20,exclusive_member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
  isha=write_new(il,canon(ild));ilog=folder/(stem+'-AG07-LOG.txt');iex=folder/(stem+'-AG07-EXIT.txt');iwit=folder/(stem+'-AG07-TERMINAL.json')
  argv=[sys.executable,'-B',str(verifier),'--root',str(root),'--preflight',rel(pf),'--independent-central',rel(inf),'--runner',rel(producer),'--review',rel(review_path),'--prior',rel(prior),'--groups',rel(groups),'--schedule',rel(schedule),'--producer-lease',rel(pl),'--producer-receipt',rel(pp),'--verification-lease',rel(il),'--batch-index',str(n),'--out',rel(ip)]
  it=run_process(argv,expires,outer_deadline,ilog,iex,lambda:remaining_guard(n+1,used+b['independent_receipt_upper_bytes'],ancillary));ibytes=ip.read_bytes()if ip.is_file()else b'';it.update(schema='RAM_ZIP_BATCH_AG07_TERMINAL_WITNESS_V1',batch_index=n,verification_lease_sha256=isha,producer_terminal_witness_sha256=wsha,independent_receipt_sha256=sha(ibytes)if ibytes else None,controller_authorization_sha256=a.authorization_sha,previous_receipt_chain_sha256=csha);iwsha=write_new(iwit,canon(it));ancillary+=sum(f.stat().st_size for f in (il,ilog,iex,iwit))
  need(it['actual_exit']==0 and it['no_active_process_group']is True and it['terminal_block_reason']is None and ibytes and len(ibytes)<=b['independent_receipt_upper_bytes'],'actual independent terminal fault; sequence stopped')
  ind=read_json(ibytes);need(ind['schema']=='AG07_ZIP_GENERIC_BATCH_MEMBER_INDEPENDENT_V1'and ind['batch_index']==n and ind['producer_receipt_sha256']==sha(pbytes)and ind['producer_exit_sha256']==t['exit_sha256'] and ind['producer_lease_sha256']==lsha and ind['verification_lease_sha256']==isha and ind['verifier_sha256']==vh and ind['group_count']==prod['group_count']and ind['actual_member_count']==prod['actual_member_count']and ind['actual_decoded_bytes']==prod['actual_decoded_bytes'] and ind['groups_sha256']==prod['groups_sha256']and ind['batch_sha256']==bsha and ind['central_preflight_receipt_sha256']==PREFLIGHT and ind['independent_central_receipt_sha256']==INDEPENDENT and ind['previous_receipt_chain_sha256']==csha and ind['exact_group_member_rows_equality']is True and type(ind['producer_exit'])is int and ind['producer_exit']==0 and ind['no_active_producer_process']is True and ind['all_members_exact_classified']is True and ind['actual_raw_legal_history_replayed']is False and ind['no_alias_dedupe_authorized']is True and ind['global_historical_clearance']is False,'actual independent exact receipt fault')
  used+=len(ibytes);chain.append(dict(batch_index=n,producer_receipt_sha256=sha(pbytes),independent_receipt_sha256=sha(ibytes),groups_sha256=prod['groups_sha256']));witness_chain.append(dict(batch_index=n,producer_witness_sha256=wsha,independent_witness_sha256=iwsha,producer_exit_sha256=t['exit_sha256'],independent_exit_sha256=it['exit_sha256']))
  remaining_guard(n+1,used,ancillary);print(json.dumps(dict(batch_index=n,producer_exit=0,independent_exit=0,group_count=b['group_count'],decoded_bytes=prod['actual_decoded_bytes'],chain_sha256=sha(canon(chain)),actual_receipt_bytes=used,ancillary_bytes=ancillary)),flush=True)
 need(len(chain)==len(witness_chain)==27 and ancillary<=ANCILLARY_CAP,'exact all27 batch pairs and ancillary cap')
 final=dict(schema='RAM_ZIP_SEQUENCE_CONTROLLER_TERMINAL_V1',source_run=RUN,scope_id=SCOPE,status='ALL_27_SCOPED_ARCHIVE_BATCH_TERMINALS_VERIFIED_NO_LEGAL_REPLAY',controller_authorization_sha256=a.authorization_sha,actual_batch_pairs=len(chain),chain=chain,chain_sha256=sha(canon(chain)),root_terminal_witness_chain=witness_chain,root_terminal_witness_chain_sha256=sha(canon(witness_chain)),actual_producer_independent_receipt_bytes=used,actual_ancillary_bytes=ancillary,no_extraction=True,no_alias_dedupe_authorized=True,actual_legal_replay=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False)
 fb=canon(final);need(ancillary+len(fb)<=ANCILLARY_CAP,'final controller ancillary cap');write_new(folder/'ZIP-SEQUENCE-ROOT-CONTROLLER-TERMINAL.json',fb);need(utc()<hi and time.monotonic()<outer_deadline,'controller terminal expiry');print(sha(fb),flush=True)
FAILURE_CONTEXT=None
if __name__=='__main__':
 try:main()
 except BaseException as exc:
  if FAILURE_CONTEXT:
   f,auth_sha,start_sha=FAILURE_CONTEXT
   # START remains durable even if the outer watchdog itself must force-kill us.
   write_new(f,canon(dict(schema='RAM_ZIP_SEQUENCE_CONTROLLER_FAILURE_V1',controller_authorization_sha256=auth_sha,start_sha256=start_sha,ended_utc=utc().isoformat(),signal=STOP_SIGNAL,exception_type=type(exc).__name__,reason=str(exc)[:512],no_descendants=not bool(descendants()),never_resume=True)))
  raise

