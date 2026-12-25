#!/usr/bin/env python3
"""Scoped exact raw-history join. No real execution unless independently reviewed manifest + root lease.
The helper never creates raw data. This orchestrator returns a receipt only after every pinned file completes.
"""
import argparse, datetime, gzip, hashlib, io, json, os, pathlib, re, resource, signal, stat, subprocess, threading, time
P=pathlib.Path
RAW=re.compile(r'RAW-(\d{6})\.json\.gz\Z')
WORKER=re.compile(r'worker\d+\.jsonl\Z')
UCI=re.compile(r'[a-h][1-8][a-h][1-8][nbrq]?\Z')
HEX=re.compile(r'[0-9a-f]{64}\Z')
MAX_LINE=4*1024*1024
MAX_META=32*1024*1024
MAX_OLD_SHARD=2400
NATIVE_SCOPE=(432,3198,528440,184819) # published coordinator audit scope; mismatches block
PROD_SEED=2600950000
PROD_N=6000
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
CANDIDATE_DIR='day25-expansion/agent05-v3-diff-quarantine-raw'
SOURCE_BINARY='gen17-night/selfplay_equalgame_scout_realized_noteacher'
SOURCE_BINARY_SHA='d86341dc967c8f95a1456eff9b616e7911c482f93ba4f85925d90c6354404920'
SOURCE_NET='gen17-recovery/gen13-c0.bnn'
SOURCE_NET_SHA='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
LEASE_NAME=re.compile(r'LEASE-([0-9a-f]{64})\.json\Z')
FIXED_CANDIDATE={'CONTRACT.json','JOBS.jsonl','PRIOR-KNOWN-MANIFEST.json','RAW-REPORT.json'}
GAME_COUNT_KEYS={'opening_rejected','censored','known_path_overlap','complete_quarantined'}

def need(x,msg):
 if not x: raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(q):return json.dumps(q,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def ag05_canon(q):return json.dumps(q,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def pairs(xs):
 d={}
 for k,v in xs:
  need(k not in d,'duplicate JSON field '+k);d[k]=v
 return d
def fail_const(x):raise ValueError('invalid JSON constant '+x)
def decode(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=fail_const)
def intv(x):return type(x)is int
def rel(root,path):
 need(type(path)is str and path and '\\' not in path,'bad relative path')
 p=P(path);need(not p.is_absolute()and '..'not in p.parts and p.as_posix()==path,'noncanonical path')
 f=root
 for part in p.parts:
  f=f/part;need(not f.is_symlink(),'symlink '+path)
 need(f.is_file(),'missing file '+path)
 return f
def stamp(st):return (st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def spec(x):
 need(type(x)is dict and set(x)=={'path','sha256','bytes'}and intv(x['bytes'])and x['bytes']>=0 and type(x['sha256'])is str and HEX.fullmatch(x['sha256']),'bad file reference')
 return x
def open_checked(root,x):
 x=spec(x);p=rel(root,x['path']);fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 f=os.fdopen(fd,'rb');st=os.fstat(fd)
 if not stat.S_ISREG(st.st_mode)or st.st_size!=x['bytes']:
  f.close();raise ValueError('file size/type '+x['path'])
 return f,stamp(st)
def finish(root,x,f,st,h,n):
 need(st==stamp(os.fstat(f.fileno()))==stamp(rel(root,x['path']).stat())and n==x['bytes']and h==x['sha256'],'raw SHA/size/change mismatch '+x['path'])
def small(root,x,cap=MAX_META):
 need(x['bytes']<=cap,'metadata cap')
 f,st=open_checked(root,x)
 with f:
  b=f.read(cap+1);need(len(b)<=cap,'metadata read cap')
  finish(root,x,f,st,sha(b),len(b))
 return b
def maprefs(xs):
 out={}
 for i in xs:
  i=spec(i);k=i['path'];need(k not in out,'duplicate file ref '+k);out[k]=i
 return out
def jsonlines(b):
 if b:need(b.endswith(b'\n'),'unterminated JSONL')
 return [decode(l)for l in b.splitlines()]
def moves(q):
 need(type(q)is list and len(q)<=300 and all(type(x)is str and UCI.fullmatch(x)for x in q),'bad UCI list')
 return q
def check_worker(q):
 need(type(q)is dict and set(q)=={'engine','index','moves','over','samples','stats'}and intv(q['index'])and type(q['engine'])is str and type(q['over'])is str and type(q['samples'])is list and type(q['stats'])is dict,'bad worker row')
 return q['index'],moves(q['moves'])
def check_complete(q):
 need(type(q)is dict and set(q)=={'seed','result','moves','termination'}and intv(q['seed'])and q['result']in ('1-0','0-1','1/2-1/2')and type(q['termination'])is str,'bad complete row')
 return q['seed'],moves(q['moves'])
class Native:
 def __init__(self,binary,deadline):
  self.p=subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='ascii',start_new_session=True,bufsize=65536)
  self.deadline=deadline
  self.timer=threading.Timer(max(0.001,deadline-time.monotonic()),self.kill);self.timer.daemon=True;self.timer.start()
  self.file_no=0;self.blocked={};self.ledgers=[];self.candidate_lengths=[]
 def kill(self):
  if self.p.poll() is None:
   try:os.killpg(self.p.pid,signal.SIGKILL)
   except ProcessLookupError:pass
 def close(self):
  self.timer.cancel()
  if self.p.poll()is None:self.kill()
  self.p.wait(timeout=5)
  if self.p.stdin and not self.p.stdin.closed:
   try:self.p.stdin.close()
   except BrokenPipeError:pass
  if self.p.stdout:self.p.stdout.close()
 def send(self,s):
  need(time.monotonic()<self.deadline,'native lease wall timeout')
  self.p.stdin.write(s+'\n')
 def read(self,tag,count):
  r=self.p.stdout.readline().strip().split()
  need(len(r)==count and r[0]==tag,'native receipt missing/wrong '+tag)
  return r[1:]
 def candidate(self,id,ms):
  need(id==len(self.candidate_lengths),'candidate ordinal')
  self.candidate_lengths.append(len(ms));self.send(f'C {id} {len(ms)} '+ ' '.join(ms))
 def freeze(self,count,plies,paths):
  self.send(f'Z {count}');self.p.stdin.flush();r=list(map(int,self.read('Z',5)))
  need(r[:3]==[count,plies,paths]and 0<r[3]<=paths,'native candidate freeze count mismatch')
  return dict(candidate_games=r[0],candidate_plies=r[1],candidate_scope_path_records=r[2],candidate_unique_occ_projection=r[3])
 def begin(self):self.send(f'F {self.file_no}')
 def old(self,ms):self.send(f'H {len(ms)} '+ ' '.join(ms))
 def end(self,x,kind,ids,lens,rows,plies,scope,cseed,cnum):
  self.send(f'E {self.file_no}');self.p.stdin.flush()
  r=list(map(int,self.read('E',8)))
  need(r[:4]==[self.file_no,rows,plies,scope] and 0<=r[5]<=r[4]<=scope and 0<=r[6]<=cnum,'native scope counts')
  for _ in range(r[6]):
   w=self.read('W',6);i,row,hp,cp=map(int,w[:4]);k=bytes.fromhex(w[4])
   need(0<=i<cnum and i not in self.blocked and 1<=row<=rows and 10<=hp<=lens[row-1] and 10<=cp<=self.candidate_lengths[i] and len(k)==25,'bad first witness')
   self.blocked[i]=dict(candidate_ordinal=i,candidate_game_index=cseed+i,candidate_ply=cp,historical_file=x['path'],historical_row_1based=row,historical_game_index=ids[row-1],historical_ply=hp,canonical_key_25B_hex=k.hex(),canonical_sha256=sha(k))
  receipt=dict(x,kind=kind,rows=rows,plies=plies,scope_path_plies=scope,occupancy_possible=r[4],exact_matching_historical_plies=r[5],newly_blocked_games=r[6])
  self.ledgers.append(receipt);self.file_no+=1
 def done(self):
  self.send('D');self.p.stdin.flush()
  r=list(map(int,self.read('D',8)))
  expected=[self.file_no]+[sum(l[k]for l in self.ledgers)for k in ('rows','plies','scope_path_plies','occupancy_possible','exact_matching_historical_plies')]+[len(self.blocked)]
  need(r==expected,'native total mismatch')
  self.p.stdin.close();need(self.p.wait(timeout=5)==0,'native nonzero exit')
  need(not self.p.stdout.read(),'native trailing receipt')
  return dict(zip(('files','rows','plies','scope_path_plies','occupancy_possible','exact_matching_historical_plies','blocked_games'),r))
def check_candidate_manifest(m,production):
 keys={'schema','run','source_scope','seed_start','seed_end_exclusive','attempts','raw_batch_size','raw_batch_count','files','raw_paths_all_attempted_including_rejected_censored','no_selection','no_labels','source_gate_approved','global_historical_clearance','training_authorized','producer_terminal_receipt_sha256','independently_verified_terminal_receipt_sha256'}
 need(set(m)==keys,'candidate exact manifest schema')
 need(m['schema']=='AG05_DIFF_QUARANTINE_RAW_TERMINAL_MANIFEST_V1' and m['source_scope']=='RAW_QUARANTINE_ONLY' and m['no_selection']is True and m['no_labels']is True and m['raw_paths_all_attempted_including_rejected_censored']is True and all(m[k]is False for k in ('source_gate_approved','global_historical_clearance','training_authorized')),'candidate manifest not quarantine-only')
 seed,n,batch=m['seed_start'],m['attempts'],m['raw_batch_size']
 need(intv(seed)and intv(n)and 0<n<=6000 and intv(m['seed_end_exclusive'])and m['seed_end_exclusive']==seed+n and intv(batch)and batch==32,'candidate seed/count')
 if production:need(m['run']==RUN and seed==PROD_SEED and n==PROD_N,'production candidate prereg identity')
 for k in ('producer_terminal_receipt_sha256','independently_verified_terminal_receipt_sha256'):
  need(type(m[k])is str and HEX.fullmatch(m[k]),'missing terminal receipt pin')
 return seed,n,batch
def exact_candidate_dir(root,m,production):
 refs=maprefs(m['files']);seed,n,batch=check_candidate_manifest(m,production)
 for x in refs.values():rel(root,x['path'])
 need(intv(n)and 0<n<=6000 and batch==32,'candidate attempts/batch cap')
 dirs={str(P(p).parent)for p in refs}
 need(len(dirs)==1,'candidate manifest mixes artifact directories')
 drel=dirs.pop()
 if production:need(drel==CANDIDATE_DIR,'candidate raw output dir not dedicated Stage A')
 d=root/drel;need(d.is_dir()and not d.is_symlink(),'candidate raw dir missing/nonregular')
 actual={p.name for p in d.iterdir()}
 need(all(p.is_file()and not p.is_symlink()for p in d.iterdir()),'candidate nonregular/symlink artifact')
 expected_raw={f'RAW-{b:06d}.json.gz'for b in range(0,n,batch)}
 leases={P(p).name for p in refs if LEASE_NAME.fullmatch(P(p).name)}
 need(1<=len(leases)<=8 and m['raw_batch_count']==len(expected_raw) and sum(x['bytes']for x in refs.values())<=24*1024*1024,'candidate exact lease/raw batch count/storage cap')
 expected=expected_raw|FIXED_CANDIDATE|leases
 need(actual==expected=={P(p).name for p in refs},'candidate exact artifact set mismatch')
 byname={P(k).name:v for k,v in refs.items()}
 need(len(byname)==len(refs),'duplicate candidate basenames')
 # Every path remains a regular no-symlink root-relative artifact.
 for x in refs.values():rel(root,x['path'])
 return byname,leases
def source_cmd(root):
 return [str(root/SOURCE_BINARY),'--eval-file',str(root/SOURCE_NET),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5']
def old_source_lease(raw,name,contract,run):
 d=decode(raw);key=sha(raw);need(raw==ag05_canon(d)+b'\n' and name=='LEASE-'+key+'.json','generation lease canonical/filename')
 keys={'schema','run','stage','lease_id','issued_utc','expires_utc','coordinator','exclusive_heavy','no_other_heavy_jobs','bindings','raw_quarantine_only','labels_authorized','training_authorized','global_historical_clearance','pc_off','budget_eur'}
 need(set(d)==keys and d['schema']=='AG05_DIFF_QUARANTINE_ROOT_LEASE_V1' and d['run']==run and d['stage']=='raw_generate' and type(d['lease_id'])is str and d['lease_id'].startswith('DOT-') and d['coordinator']=='Ram Dotman' and d['exclusive_heavy']is True and d['no_other_heavy_jobs']is True and d['bindings']==contract['bindings'] and d['raw_quarantine_only']is True and d['labels_authorized']is False and d['training_authorized']is False and d['global_historical_clearance']is False and d['pc_off']is True and intv(d['budget_eur'])and d['budget_eur']==0,'historical generation lease mismatch')
 issued,expires=utc(d['issued_utc']),utc(d['expires_utc']);need(0<(expires-issued).total_seconds()<=5400,'historical generation lease duration')
 return key
def candidate_metadata(root,m,production):
 byname,leases=exact_candidate_dir(root,m,production);run=m['run'];seed=m['seed_start'];n=m['attempts']
 report_raw=small(root,byname['RAW-REPORT.json']);report=decode(report_raw)
 contract_raw=small(root,byname['CONTRACT.json']);contract=decode(contract_raw)
 prior_raw=small(root,byname['PRIOR-KNOWN-MANIFEST.json']);prior=decode(prior_raw)
 need(report_raw==ag05_canon(report)+b'\n' and contract_raw==ag05_canon(contract)+b'\n' and prior_raw==ag05_canon(prior)+b'\n','candidate canonical metadata bytes')
 report_keys={'schema','run','status','attempts','actual_nodes','actual_legal_plies','game_counts','contract_sha256','jobs_sha256','prior_known_manifest_sha256','raw_paths_all_attempted_including_rejected_censored','no_selection','no_labels','source_gate_approved','full_history_join_completed','global_historical_clearance','training_authorized'}
 need(set(report)==report_keys and report['schema']=='AG05_DIFF_QUARANTINE_RAW_REPORT_V1' and report['run']==run and report['status']=='QUARANTINE_RAW_REVIEW_PENDING' and intv(report['attempts'])and report['attempts']==n and report['raw_paths_all_attempted_including_rejected_censored']is True and report['no_selection']is True and report['no_labels']is True and all(report[x]is False for x in ('source_gate_approved','full_history_join_completed','global_historical_clearance','training_authorized')),'producer raw report gate')
 need(intv(report['actual_nodes'])and 0<=report['actual_nodes']<=n*770000 and intv(report['actual_legal_plies'])and 0<=report['actual_legal_plies']<=n*300 and type(report['game_counts'])is dict and set(report['game_counts'])<=GAME_COUNT_KEYS and all(intv(z)and z>=0 for z in report['game_counts'].values())and sum(report['game_counts'].values())==n,'raw report telemetry/counts')
 need(report['contract_sha256']==sha(contract_raw)and report['jobs_sha256']==byname['JOBS.jsonl']['sha256']and report['prior_known_manifest_sha256']==sha(prior_raw),'raw report artifact bindings')
 bindings=contract.get('bindings')
 need(type(bindings)is dict and bool(bindings)and all(type(k)is str and type(v)is str and HEX.fullmatch(v)for k,v in bindings.items()),'contract bindings')
 expected_contract=dict(schema='AG05_DIFF_QUARANTINE_RAW_CONTRACT_V1',run=run,scope='RAW_QUARANTINE_ONLY',bindings=bindings,seed_start=seed,seed_end_exclusive=seed+n,attempts=n,jobs_sha256=byname['JOBS.jsonl']['sha256'],prior_known_manifest_sha256=sha(prior_raw),unindexed_historic_membership_not_prechecked=True,no_selection=True,no_labels=True,source_gate_approved=False,global_historical_clearance=False,training_authorized=False)
 need(contract==expected_contract and all(intv(contract[x])for x in ('seed_start','seed_end_exclusive','attempts'))and all(contract[x]is True for x in ('unindexed_historic_membership_not_prechecked','no_selection','no_labels'))and all(contract[x]is False for x in ('source_gate_approved','global_historical_clearance','training_authorized')),'producer raw contract exact scope')
 need(prior.get('schema')=='AG05_DIFF_QUARANTINE_KNOWN_PLAN_V1'and prior.get('run')==run and prior.get('seed_start')==seed and prior.get('seed_end_exclusive')==seed+n and prior.get('attempts')==n and prior.get('unindexed_historic_membership_not_prechecked')is True and all(prior.get(x)is False for x in ('global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized')),'known prior plan scope')
 leasekeys={old_source_lease(small(root,byname[name]),name,contract,run)for name in leases}
 need(len(leasekeys)==len(leases),'source generation lease collision')
 if production:
  need(sha(filebytes(rel(root,SOURCE_BINARY)))==SOURCE_BINARY_SHA and sha(filebytes(rel(root,SOURCE_NET)))==SOURCE_NET_SHA,'actual source binary/net pin')
 return dict(report=report,contract=contract,byname=byname,leasekeys=leasekeys,cmd=source_cmd(root))
def validate_upstream(root,m,producer_bytes,independent_bytes,coordinator_bytes,production):
 """Actual producer report and AG07 terminal must be parsed, not merely opaque hash pins."""
 need(sha(producer_bytes)==m['producer_terminal_receipt_sha256']and sha(independent_bytes)==m['independently_verified_terminal_receipt_sha256'],'candidate actual terminal receipts mismatch')
 meta=candidate_metadata(root,m,production);report=meta['report'];contract=meta['contract'];run=m['run'];n=m['attempts']
 p=decode(producer_bytes);fs=p.get('files')
 need(type(fs)is list and fs==sorted(fs,key=lambda x:x['path']) and maprefs(fs)==maprefs(m['files']),'producer exact terminal artifact path/hash/bytes list')
 need(type(p.get('producer_reconstruction'))is bool and (not production or p['producer_reconstruction']is False)and p.get('independent_replay')is False and p==dict(report,files=fs,producer_reconstruction=p['producer_reconstruction'],independent_replay=False) and all(p[x]is True for x in ('raw_paths_all_attempted_including_rejected_censored','no_selection','no_labels')) and all(p[x]is False for x in ('source_gate_approved','full_history_join_completed','global_historical_clearance','training_authorized')) and all(intv(p[x])for x in ('attempts','actual_nodes','actual_legal_plies'))and all(intv(v)for v in p['game_counts'].values()),'parsed producer terminal report/schema/status mismatch')
 r=decode(independent_bytes);lease=r.get('exclusive_verification_lease');verifier=r.get('verifier_sha256')
 need(type(lease)is str and lease.startswith('DOT-') and type(verifier)is str and HEX.fullmatch(verifier),'independent raw verifier/lease identity')
 need(type(r.get('files'))is list and r['files']==sorted(r['files'],key=lambda x:x['path'])and maprefs(r['files'])==maprefs(m['files']),'AG07 exact terminal artifact path/hash/bytes list')
 expected=dict(schema='AG07_QUARANTINE_RAW_TERMINAL_V1',agent='AG07',source_run=run,status='QUARANTINE_RAW_REVIEW_PENDING',raw_contract_sha256=report['contract_sha256'],raw_report_sha256=meta['byname']['RAW-REPORT.json']['sha256'],jobs_sha256=report['jobs_sha256'],prior_known_manifest_sha256=report['prior_known_manifest_sha256'],files=r['files'],producer_terminal_receipt_sha256=sha(producer_bytes),coordinator_terminal_receipt_sha256=sha(coordinator_bytes),attempts=n,seed_start=m['seed_start'],seed_end_exclusive=m['seed_end_exclusive'],actual_nodes=report['actual_nodes'],actual_legal_plies=report['actual_legal_plies'],game_counts=report['game_counts'],independent_replay=True,full_legal_history_replay=True,known_prior_path_gate_replay=True,raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,full_history_join_completed=False,global_historical_clearance=False,training_authorized=False,verifier_sha256=verifier,exclusive_verification_lease=lease)
 need(r==expected and all(intv(r[x])for x in ('attempts','seed_start','seed_end_exclusive','actual_nodes','actual_legal_plies'))and all(r[x]is True for x in ('independent_replay','full_legal_history_replay','known_prior_path_gate_replay','raw_paths_all_attempted_including_rejected_censored','no_selection','no_labels'))and all(r[x]is False for x in ('source_gate_approved','full_history_join_completed','global_historical_clearance','training_authorized'))and all(intv(v)for v in r['game_counts'].values()),'parsed AG07 independent raw terminal schema/report mismatch')
 expected_coord=dict(schema='AG07_QUARANTINE_RAW_TERMINAL_VERIFICATION_LEASE_V1',source_run=run,raw_report_sha256=meta['byname']['RAW-REPORT.json']['sha256'],producer_terminal_receipt_sha256=sha(producer_bytes),producer_exit=0,no_active_source_process=True,exclusive_verify_lease=lease)
 c=decode(coordinator_bytes);need(c==expected_coord and intv(c['producer_exit'])and c['no_active_source_process']is True,'parsed coordinator actual source stop/terminal verification lease mismatch')
 return meta
def strict_batch(q,b,rawbytes,decoded,jobs,offset,meta):
 # Defense in depth: duplicate actual independent terminal verifier's raw envelope/lease/input binding.
 err=q['stderr_utf8'].encode();s=q['stdout_utf8'].encode()
 expected=dict(batch=offset,cmd=meta['cmd'],input_sha256=sha(b''.join((str(j['index'])+' '+' '.join(j['moves_uci'])+'\n').encode()for j in jobs)),raw_stdout_sha256=sha(s),stderr_sha256=sha(err),stdout_utf8=q['stdout_utf8'],stderr_utf8=q['stderr_utf8'],source_binary_sha256=SOURCE_BINARY_SHA,exit=0,lease_sha256=q.get('lease_sha256'))
 need(q==expected and intv(q['exit'])and intv(q['batch'])and q['lease_sha256']in meta['leasekeys']and len(s)<=2**20 and len(err)<=65536 and decoded==ag05_canon(q)+b'\n'and gzip.compress(decoded,compresslevel=1,mtime=0)==rawbytes,'exact raw input/binary/stdout/stderr/lease/canonical gzip envelope')
 return s
def source_nodes(g):
 s=g['stats'];need(g['samples']==[]and intv(s.get('nodes_sampled'))and s['nodes_sampled']==0 and intv(s.get('searches_sampled'))and s['searches_sampled']==0 and s.get('nodes_are_real')is True,'raw-only source telemetry')
 need(all(intv(s.get(k))for k in ('nodes_fast','nodes_scout','searches_fast'))and 0<=s['nodes_scout']<=20000 and 0<=s['searches_fast']<=300 and 0<=s['nodes_fast']<=2500*s['searches_fast'],'raw actual nodes')
 if g['over']=='opening_rejected':need(s.get('scout_accepted')is False and s['nodes_fast']==0,'opening reject telemetry')
 else:need(s.get('scout_accepted')is True and s['nodes_scout']==20000 and type(s.get('scout_cp'))in (int,float) and abs(s['scout_cp'])<=100 and g['over']not in ('threefold-next','50claim'),'quarantined game scout gate')
 return s['nodes_fast']+s['nodes_scout']
def candidate_refs(root,m,native,production,upstream=None):
 seed,n,batch=check_candidate_manifest(m,production)
 meta=None
 if production:
  need(upstream is not None,'parsed candidate terminal receipts required before join');meta=candidate_metadata(root,m,True);need(meta==upstream,'candidate metadata changed after terminal preflight')
 refs=maprefs(m['files']);raw=[x for p,x in refs.items()if RAW.fullmatch(P(p).name)]
 raw.sort(key=lambda x:int(RAW.fullmatch(P(x['path']).name)[1]))
 need(len(raw)==m['raw_batch_count']==(n+batch-1)//batch and [int(RAW.fullmatch(P(x['path']).name)[1])for x in raw]==list(range(0,n,batch)),'raw candidate exact batch set')
 dirs={str(P(r['path']).parent)for r in raw};need(len(dirs)==1,'candidate raw dirs mixed')
 d=rel(root,raw[0]['path']).parent
 need({str(p.relative_to(root))for p in d.glob('RAW-*')}=={r['path']for r in raw},'candidate extra/missing raw')
 need(not any(d.glob('FROZEN-*')) and not any(d.glob('LABEL-*')),'already selected/labeled source forbidden')
 js=[x for p,x in refs.items()if P(p).name=='JOBS.jsonl'];need(len(js)==1,'candidate jobs exact ref')
 jobrows=jsonlines(small(root,js[0]));need([j['index']for j in jobrows]==list(range(seed,seed+n)),'candidate job seed order')
 jobs=[moves(j['moves_uci'])for j in jobrows];need(all(len(q)==12 for q in jobs),'candidate job opening length')
 for x in refs.values():
  if x not in raw and x!=js[0]:small(root,x) # immutable candidate support artifacts
 count=plies=scope=nodes=0;receipt=[]
 for x in raw:
  rawbytes=small(root,x,4*1024*1024)
  with gzip.GzipFile(fileobj=io.BytesIO(rawbytes))as f:b=f.read(4*1024*1024+1)
  need(len(b)<=4*1024*1024,'candidate raw decompression cap')
  q=decode(b);s=q['stdout_utf8'].encode();need(q['exit']==0 and sha(s)==q['raw_stdout_sha256'],'candidate raw stdout digest')
  if production:strict_batch(q,x['path'],rawbytes,b,jobrows[count:count+batch],count,meta)
  rs=jsonlines(s);need(q['batch']==count and len(rs)==min(batch,n-count),'candidate raw batch offset/count')
  rp=rscope=0
  for g in rs:
   i,ms=check_worker(g);need(i==seed+count and ms[:12]==jobs[count],'candidate full openings mismatch')
   if production:nodes+=source_nodes(g)
   native.candidate(count,ms);count+=1;rp+=len(ms);rscope+=max(0,len(ms)-9)
  plies+=rp;scope+=rscope;receipt.append(dict(x,rows=len(rs),plies=rp,scope_path_plies=rscope))
 need(count==n,'candidate source missing attempt')
 if production:
  need(nodes==meta['report']['actual_nodes']and plies==meta['report']['actual_legal_plies'],'actual raw telemetry aggregate mismatch');exact_candidate_dir(root,m,True)
 return seed,n,native.freeze(n,plies,scope),receipt
def scope_refs(root,m,prod):
 need(m['schema']=='AG04_GEN17_WHOLEPATH_SCOPE_V1' and m['scope']=='gen17-night/shard-*' and m['historical_clearance']is False,'wrong historical scope')
 refs=maprefs(m['files']);reports=sorted(p for p in refs if P(p).name=='REPORT.json')
 actual=sorted(str(p.relative_to(root))for p in (root/'gen17-night').glob('shard-*/REPORT.json'))
 discovered={str(p.relative_to(root))for d in (root/'gen17-night').glob('shard-*')if d.is_dir()for p in d.iterdir()if p.name=='games-complete.jsonl' or p.name.startswith('worker')and p.name.endswith('.jsonl')}
 declared={p for p in refs if P(p).name=='games-complete.jsonl'or WORKER.fullmatch(P(p).name)}
 need(discovered==declared,'untracked/missing scoped raw path or reportless shard')
 need(reports==actual and len(reports)>0,'historic scope report inventory mismatch')
 expected=m['counts'];need(set(expected)=={'shards','worker_files','attempts','complete'} and all(intv(v)and v>=0 for v in expected.values()),'historic scope counts')
 if prod:need(tuple(expected[k]for k in ('shards','worker_files','attempts','complete'))==NATIVE_SCOPE,'historic actual frozen counts not expected scope')
 need(len(reports)==expected['shards'],'historical report count mismatch')
 return refs,reports,expected
def scope_preflight(root,m,cseed,cnum,production):
 """Pinned metadata only before any native process or raw history replay."""
 refs,reports,expected=scope_refs(root,m,production);used=set();ranges=[];attempts=complete=workers=0
 for rp in reports:
  q=decode(small(root,refs[rp]));used.add(rp);d=P(rp).parent
  need(type(q.get('seeds'))is list and len(q['seeds'])==2,'historical report seed pair')
  lo,hi=q['seeds'];need(intv(lo)and intv(hi)and 0<=lo<=hi and intv(q['games_attempted'])and hi-lo+1==q['games_attempted'] and 0<hi-lo+1<=MAX_OLD_SHARD and intv(q['valid_complete_games'])and 0<=q['valid_complete_games']<=hi-lo+1,'historical preflight seed/count/cap')
  need(not(lo<cseed+cnum and hi>=cseed),'candidate/historical seed overlap before replay')
  ranges.append((lo,hi));cfg=q['config'];need(type(cfg)is list and cfg.count('--max-plies')==1,'historical preflight max plies provenance')
  cap=int(cfg[cfg.index('--max-plies')+1]);need(0<cap<=300,'historic preflight max plies unsupported')
  fs=q['files'];need(type(fs)is dict and all(type(k)is str and type(v)is str and HEX.fullmatch(v)for k,v in fs.items()),'historic report file digest schema')
  names={name for name in fs if WORKER.fullmatch(name)}
  need(names=={p.name for p in (root/d).glob('worker*.jsonl')} and intv(q['workers'])and len(names)==q['workers']and bool(names),'historical preflight exact worker inventory')
  for name in names|{'jobs.json','games-complete.jsonl'}:
   p=str(d/name);need(p in refs and name in fs and refs[p]['sha256']==fs[name]and rel(root,p).stat().st_size==refs[p]['bytes'],'historical preflight exact report/raw reference '+p)
   used.add(p)
  attempts+=q['games_attempted'];complete+=q['valid_complete_games'];workers+=len(names)
 ranges.sort();need(all(a[1]<b[0]for a,b in zip(ranges,ranges[1:])),'historic inter-shard seed overlap before replay')
 need(used==refs.keys()and dict(shards=len(reports),worker_files=workers,attempts=attempts,complete=complete)==expected,'historic preflight full exact manifest/count coverage')
 return dict(expected)
def stream_history(root,x,native,kind,accept,cseed,cnum):
 f,st=open_checked(root,x);h=hashlib.sha256();n=rows=plies=scope=0;ids=[];lens=[]
 native.begin()
 with f:
  while True:
   b=f.readline(MAX_LINE+1)
   if not b:break
   need(len(b)<=MAX_LINE and b.endswith(b'\n'),'old JSONL truncated/oversize '+x['path'])
   n+=len(b);h.update(b);q=decode(b)
   i,ms=(check_worker(q)if kind=='worker'else check_complete(q))
   accept(i,ms,q);ids.append(i);lens.append(len(ms));rows+=1;plies+=len(ms);scope+=max(0,len(ms)-9)
   need(rows<=MAX_OLD_SHARD,'historical file row cap')
   native.old(ms)
  finish(root,x,f,st,h.hexdigest(),n)
 native.end(x,kind,ids,lens,rows,plies,scope,cseed,cnum)
 return rows
def history(root,m,native,cseed,cnum,production):
 refs,reports,expected=scope_refs(root,m,production);used=set();allranges=[];attempts=complete=workers=0
 for rp in reports:
  q=decode(small(root,refs[rp]));used.add(rp);d=P(rp).parent
  lo,hi=q['seeds'];need(intv(lo)and intv(hi)and 0<=lo<=hi and hi-lo+1==q['games_attempted'] and 0<=q['valid_complete_games']<=hi-lo+1,'historic shard seed counts')
  need(hi-lo+1<=MAX_OLD_SHARD and not (lo<cseed+cnum and hi>=cseed),'candidate/historical seed overlap or shard cap')
  allranges.append((lo,hi))
  cfg=q['config'];need(type(cfg)is list and cfg.count('--max-plies')==1,'historic max plies provenance')
  cap=int(cfg[cfg.index('--max-plies')+1]);need(0<cap<=300,'historic max plies unsupported; no dropped history')
  expected_names={name for name in q['files']if WORKER.fullmatch(name)}
  actual_names={p.name for p in (root/d).glob('worker*.jsonl')}
  need(actual_names==expected_names and len(expected_names)==q['workers']and len(expected_names)>0,'historical worker inventory mismatch')
  # Bind source jobs standard start (no FEN field; exact known UCI prefixes).
  def by_name(name):
   p=str(d/name);need(p in refs and refs[p]['sha256']==q['files'][name],'report hash/ref mismatch '+p)
   used.add(p);return refs[p]
  jobs=decode(small(root,by_name('jobs.json')));seen={}
  for i,ms in jobs:
   need(intv(i)and lo<=i<=hi and i not in seen,'old job id')
   seen[i]=moves(ms)
  need(sorted(seen)==list(range(lo,hi+1)),'old job seed completeness')
  raw={};terminal=set()
  def accept_worker(i,ms,g):
   need(i in seen and i not in raw and ms[:len(seen[i])]==seen[i] and len(ms)<=cap,'old worker seed/prefix/cap mismatch')
   raw[i]=(' '.join(ms).encode(),g['over'])
   if g['over']not in ('opening_rejected','ply-limit'):terminal.add(i)
  for name in sorted(expected_names):
   stream_history(root,by_name(name),native,'worker',accept_worker,cseed,cnum);workers+=1
  need(raw.keys()==seen.keys(),'old worker missing/duplicate seed')
  dup=set()
  def accept_complete(i,ms,g):
   need(i in raw and i not in dup and raw[i]==(' '.join(ms).encode(),g['termination']) and i in terminal,'old complete not exact worker terminal subset')
   dup.add(i)
  got=stream_history(root,by_name('games-complete.jsonl'),native,'complete',accept_complete,cseed,cnum)
  need(dup==terminal and got==q['valid_complete_games'],'historical terminal complete set/count mismatch')
  attempts+=len(raw);complete+=got
 need(used==refs.keys(),'historic manifest has unmatched file references')
 allranges.sort();need(all(a[1]<b[0]for a,b in zip(allranges,allranges[1:])),'historic shard seed overlap')
 need(dict(shards=len(reports),worker_files=workers,attempts=attempts,complete=complete)==expected,'historic total count mismatch')
 # Discovery again prevents a file-set race during the replay.
 scope_refs(root,m,production)
 return dict(expected)
def _run_impl(root,binary,candidate_manifest,historical_manifest,deadline,production=False,upstream=None):
 root=P(root).resolve();binary=P(binary).resolve()
 preflight=scope_preflight(root,historical_manifest,candidate_manifest['seed_start'],candidate_manifest['attempts'],production)
 historical_stamps={x['path']:stamp(rel(root,x['path']).stat())for x in historical_manifest['files']}
 need(time.monotonic()<deadline,'deadline before native')
 native=Native(binary,deadline)
 try:
  seed,n,cinfo,cledger=candidate_refs(root,candidate_manifest,native,production,upstream)
  hinfo=history(root,historical_manifest,native,seed,n,production)
  total=native.done()
  need(time.monotonic()<deadline and hinfo==preflight==scope_preflight(root,historical_manifest,seed,n,production),'deadline or metadata drift after native')
  need(all(stamp(rel(root,p).stat())==st for p,st in historical_stamps.items()),'historical files changed after individual verified replay')
  if production:
   exact_candidate_dir(root,candidate_manifest,True)
   for x in candidate_manifest['files']:small(root,x) # compact raw-only source <=24MiB, detect drift during historical join
  need(total['rows']==hinfo['attempts']+hinfo['complete']and total['files']==hinfo['worker_files']+hinfo['shards'],'total replay coverage mismatch')
  blocked=sorted(native.blocked.values(),key=lambda w:w['candidate_game_index'])
  return dict(schema='AG04_EXACT_PATH_JOIN_V1',scope=historical_manifest['scope'],status='SCOPED_EXACT_JOIN_REVIEW_PENDING',candidate_manifest_canonical_sha256=sha(canon(candidate_manifest)),historic_manifest_canonical_sha256=sha(canon(historical_manifest)),candidate_seed_start=seed,candidate_attempts=n,candidate_terminal_receipt_sha256=candidate_manifest['producer_terminal_receipt_sha256'],candidate_independent_terminal_receipt_sha256=candidate_manifest['independently_verified_terminal_receipt_sha256'],candidate_paths=cinfo,candidate_raw_files=cledger,history_counts=hinfo,historical_raw_files=native.ledgers,historical_metadata_files=[x for x in historical_manifest['files']if P(x['path']).name in ('REPORT.json','jobs.json')],historical_replay_totals=total,blocked_game_indices=[w['candidate_game_index']for w in blocked],blocked_candidate_ordinals=[w['candidate_ordinal']for w in blocked],first_exact_witnesses=blocked,all_scoped_historical_paths_replayed=True,scoped_historical_metadata_preflight_pass=True,scoped_historical_files_poststat_unchanged=True,parsed_candidate_terminal_receipts_verified=production,candidate_directory_exact=production,global_historical_clearance=False,all_prior_coverage_complete=False,labels_authorized=False,training_authorized=False,source_gate_approved=False,actual_production_scope=production)
 finally:native.close()
def run(root,binary,candidate_manifest,historical_manifest,deadline,production=False):
 need(not production,'production requires reviewed CLI and independent exclusive lease')
 root=P(root).resolve()
 need(root.is_relative_to(P('/tmp'))and candidate_manifest['run']=='SYNTHETIC' and candidate_manifest['attempts']<=64 and historical_manifest['counts']['shards']<=4 and historical_manifest['counts']['attempts']<=100,'synthetic-only direct call; no real corpus replay')
 return _run_impl(root,binary,candidate_manifest,historical_manifest,deadline)
PINS={'movegen.cpp':'fade8c8b212bf2106f31cfbfcaa4dc0db2cb4328b751043bb2473f34540a4add','position.cpp':'8cd2dd4a6061acce4c95849b496830962c57eefdc62194ab5b47dabfd0e633aa','position.hpp':'e62d9e524dc8dd959aa49689c6f74fa707fddb19a7639506c07e548e6e2cd5bd','movegen.hpp':'374e5e60d205d3b43a7882e2f74d134b9fa1775ebd8fc5d39f3610c40b908bf2','types.hpp':'0667a98b09760ed574628df8c18f7fc9697f1f2808538f20ba456c8abb39d6a3'}
KEY_PIN='367b0951f4a51b54b1028bb0c28da6ae2a82f35ad8b22ecf34a74984c6f829b2'
def filebytes(p,cap=MAX_META):
 p=P(p);need(p.is_file()and not p.is_symlink()and p.stat().st_size<=cap,'reviewed input file cap/type')
 with p.open('rb')as f:b=f.read(cap+1)
 need(len(b)<=cap,'metadata cap');return b
def utc(v):
 d=datetime.datetime.fromisoformat(v.replace('Z','+00:00'));need(d.utcoffset()==datetime.timedelta(0),'nonUTC lease');return d
def reviewed_gate(a):
 root=P(a.root).resolve()
 cb=filebytes(a.candidate_manifest);hb=filebytes(a.historical_manifest)
 cm,hm=decode(cb),decode(hb)
 producer=filebytes(a.producer_terminal);independent=filebytes(a.independent_terminal);coordinator=filebytes(a.coordinator_terminal)
 need(sha(producer)==cm['producer_terminal_receipt_sha256'] and sha(independent)==cm['independently_verified_terminal_receipt_sha256'],'candidate actual terminal receipts mismatch')
 buildroot=P(a.base_src);need(all(sha(filebytes(buildroot/f))==h for f,h in PINS.items()),'pinned native build source')
 need(sha(filebytes(a.opening_keys))==KEY_PIN,'canonical key source mismatch')
 here=P(__file__).parent
 hashes=dict(candidate_manifest_sha256=sha(cb),historical_manifest_sha256=sha(hb),producer_terminal_sha256=sha(producer),independent_terminal_sha256=sha(independent),coordinator_terminal_sha256=sha(coordinator),native_binary_sha256=sha(filebytes(a.native)),native_cpp_sha256=sha(filebytes(here/'pathjoin.cpp')),stream_py_sha256=sha(filebytes(__file__)),canonical_key_source_sha256=KEY_PIN,pinned_native_sources=PINS)
 rb=filebytes(a.review);r=decode(rb)
 expected=dict(schema='AG07_EXACT_GEN17_JOIN_REVIEW_V1',reviewed_by='AG07',run=RUN,scope='gen17-night/shard-*',canonical_exact_reviewed=True,raw_manifest_coverage_reviewed=True,candidate_terminal_independently_verified=True,per_file_ledger_reviewed=True,prospective_quarantine_contract_reviewed=True,scope_join_authorized=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,**hashes)
 need(r==expected and all(r[x]is True for x in ('canonical_exact_reviewed','raw_manifest_coverage_reviewed','candidate_terminal_independently_verified','per_file_ledger_reviewed','prospective_quarantine_contract_reviewed','scope_join_authorized'))and all(r[x]is False for x in ('labels_authorized','training_authorized','global_historical_clearance')),'independent substantive exact review required')
 lb=filebytes(a.lease);l=decode(lb)
 need(set(l)=={'schema','run','scope','review_sha256','issued_utc','expires_utc','cpu_core','exclusive','max_combined_address_space_bytes','root_approved','labels_authorized','training_authorized'} and l['schema']=='RAM_GEN17_JOIN_EXCLUSIVE_LEASE_V1' and l['run']==RUN and l['scope']=='gen17-night/shard-*' and l['review_sha256']==sha(rb) and l['exclusive']is True and l['root_approved']is True and l['max_combined_address_space_bytes']==256*1024*1024 and l['labels_authorized']is False and l['training_authorized']is False,'separate exact root lease required')
 now=datetime.datetime.now(datetime.timezone.utc);issued=utc(l['issued_utc']);expires=utc(l['expires_utc']);need(issued<=now<expires and expires-issued<=datetime.timedelta(hours=2),'lease expired/too long')
 core=l['cpu_core'];need(intv(core)and core in os.sched_getaffinity(0),'pinned core unavailable')
 upstream=validate_upstream(root,cm,producer,independent,coordinator,True)
 scope_preflight(root,hm,cm['seed_start'],cm['attempts'],True) # metadata-only before native process
 now2=datetime.datetime.now(datetime.timezone.utc);need(now2<expires,'lease expired during preflight')
 return root,cm,hm,hashes,sha(rb),sha(lb),core,time.monotonic()+(expires-now2).total_seconds(),expires,upstream
def final_lease_current(deadline,expires):
 need(time.monotonic()<deadline and datetime.datetime.now(datetime.timezone.utc)<expires,'exclusive join lease expired before receipt publication')
def main():
 ap=argparse.ArgumentParser()
 for x in ('root','native','base-src','opening-keys','candidate-manifest','historical-manifest','producer-terminal','independent-terminal','coordinator-terminal','review','lease','receipt'):
  ap.add_argument('--'+x,required=True,type=P)
 a=ap.parse_args();root,cm,hm,hashes,rh,lh,core,deadline,expires,upstream=reviewed_gate(a)
 need(not a.receipt.exists()and not a.receipt.is_symlink()and a.receipt.parent.resolve().is_relative_to(root),'new scoped receipt path required')
 os.sched_setaffinity(0,{core}) # child inherits; orchestrator+helper share one core
 cap=128*1024*1024
 soft,hard=resource.getrlimit(resource.RLIMIT_AS)
 need(hard==resource.RLIM_INFINITY or hard>=cap,'address-space cap unavailable')
 resource.setrlimit(resource.RLIMIT_AS,(cap,cap)) # each of two processes; <=256MiB combined address space
 result=_run_impl(root,a.native,cm,hm,deadline,True,upstream)
 result.update(hashes,independent_review_sha256=rh,root_exclusive_lease_sha256=lh)
 b=canon(result)+b'\n';need(len(b)<=16*1024*1024,'receipt output cap')
 final_lease_current(deadline,expires)
 fd=os.open(a.receipt,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 final_lease_current(deadline,expires) # expired write must not become an exit0 terminal receipt
 print('SCOPED_EXACT_JOIN_REVIEW_PENDING',sha(b),len(result['blocked_game_indices']))
if __name__=='__main__':main()
