#!/usr/bin/env python3
"""AG05 V3: independent normal and special source streams. No labels or training.
Pinned R2 full-path proof; separate immutable artifact, review, lease, and resume gates.
"""
import argparse,collections,hashlib,importlib.util,json,math,os,signal,subprocess,time,threading,concurrent.futures
from pathlib import Path
BASE_SHA='550f71713dc8d22be004478dece06dceddb399277c684e52d7061e011e483280'
BASE_REL='day25-expansion/agent05-source-driver/rare_fresh_source_v2_r2_verifyfix.py'
TECH_REL='day25-expansion/agent05-v3/TECHNICAL-PATH-EXCLUSION.json'
TECH_SHA='cb7652a9187bfce87b46ec751a77803b7ac36d7b285e8bef87f953fcfdc08679'
CFG={'normal':(2600450000,18000,12000,3000,48*1024**2),'special':(2600550000,6000,4000,1000,24*1024**2)}
def load(root):
 p=root/BASE_REL; assert not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==BASE_SHA,'R2 pinned base mismatch'; spec=importlib.util.spec_from_file_location('r2_pinned',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.need(m.sha(p)==BASE_SHA,'R2 source mismatch');return m
def configure(m,stream):
 m.SEED,m.ATTEMPTS,m.TRAIN,m.DEV,m.CAP=CFG[stream];m.RUN='AG05-FRESH-V3-'+stream.upper()+'-20261225T2050Z';m.FULL_CAP=(m.TRAIN+m.DEV+2*4096)*8192+16*1024**2
 if stream=='normal':
  def select(pool):
   out=[];used=set();plies=collections.defaultdict(list);counts=collections.Counter();details={}
   for sp,goal in [('train',m.TRAIN),('validation',m.DEV)]:
    cells={(sp,ph,stm):goal//(4 if ph=='middlegame' else 8)for ph in ('opening','middlegame','endgame')for stm in ('white','black')}
    for r in sorted((r for c in cells for r in pool.get(c,[])),key=lambda r:m.h(m.canon([m.RUN,r['id']]))):
     c=(sp,r['phase'],r['stm']);k=r['canonical_sha256'];i=r['index'];v=r['ply']
     if counts[c]>=cells[c] or k in used or len(plies[i])>=4 or any(abs(v-x)<12 for x in plies[i]):continue
     out.append(r);counts[c]+=1;used.add(k);plies[i].append(v)
    details[sp]={'targeted':0,'representative':sum(counts[c]for c in cells),'short_cells':{'|'.join(c):n-counts[c]for c,n in cells.items()if counts[c]!=n}}
   return out,{'|'.join(k):v for k,v in counts.items()},details
  old_quality=m.quality
  def quality(rows):
   r=old_quality(rows);r['rare_observations_only']=r.pop('failed_quotas');r['quota_minima']=None;r['status']='SOURCE_GATE_REVIEW_PENDING'if r['source_count_pass'] else 'SOURCE_GATE_BLOCK';return r
  m.select=select;m.quality=quality

def parallel_wave(cmd, inputs, timeout=90):
 """Independent subprocesses; failure terminates every process group; returns ordered bytes only."""
 need=lambda ok,msg: None if ok else (_ for _ in ()).throw(ValueError(msg))
 need(1<=len(inputs)<=4,'bounded wave');lock=threading.Lock();active={};failed=threading.Event()
 def abort():
  failed.set()
  with lock:
   for p in list(active.values()):
    try:os.killpg(p.pid,signal.SIGKILL)
    except ProcessLookupError:pass
 def one(i,inp):
  with lock:
   need(not failed.is_set(),'wave cancelled')
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,'OMP_NUM_THREADS':'1'},start_new_session=True);active[i]=p
  try:
   raw,err=p.communicate(inp,timeout=timeout)
   need(p.returncode==0 and len(raw)<=2**20 and len(err)<=65536,'wave source failure');return raw,err
  except BaseException:
   abort();p.communicate();raise
  finally:
   with lock:active.pop(i,None)
 try:
  with concurrent.futures.ThreadPoolExecutor(max_workers=4)as ex:
   fs=[ex.submit(one,i,inp)for i,inp in enumerate(inputs)]
   try:return [f.result()for f in fs]
   except BaseException:
    abort()
    for f in fs:f.cancel()
    raise
 finally:abort()

def run(root,stream,mode,lease,review,proof,indep,v3review,normal_receipt):
 m=load(root);freeze=m.refreeze(root,review,indep);digest,known,test,path_hit,actual=m.load_exclusions(root,freeze)
 m.need(m.h(m.canon(actual))==freeze['expected_proof_sha256'],'R2 full proof mismatch');m.need(json.loads(proof.read_text())['exclusion_proof_sha256']==freeze['expected_proof_sha256'],'R2 proof file mismatch')
 tech=root/TECH_REL;m.need(not tech.is_symlink() and m.sha(tech)==TECH_SHA,'technical full-path exact pin');tj=json.loads(tech.read_text());m.need(tj['schema']=='V3_TECHNICAL_ONLY_EXCLUSION_V1' and tj['reserved_seeds']==[2600999000,2600999015] and tj['source_training_test_eligible'] is False and [x['seed']for x in tj['paths']]==list(range(2600999000,2600999008)) and sum(len(x['path_keys'])for x in tj['paths'])==607,'technical fixture manifest schema/count');technical_keys={k for x in tj['paths']for k in x['path_keys']};m.need(all(isinstance(k,str)and len(k)==64 and all(t in '0123456789abcdef'for t in k)for k in technical_keys),'technical canonical path key');base_known=known;known=lambda k:k in technical_keys or base_known(k);test=set(test)|technical_keys
 configure(m,stream);out=root/'day25-expansion'/('agent05-v3-'+stream)
 expected={'schema':'AG05_AG07_V3_STATIC_REVIEW_V1','stream':stream,'source_run':m.RUN,'driver_sha256':m.sha(Path(__file__)),'base_sha256':BASE_SHA,'r2_exclusion_proof_sha256':freeze['expected_proof_sha256'],'substantive_independent_review_pass':True,'normal_receipt_sha256':m.sha(normal_receipt)if normal_receipt else None}
 m.need(json.loads(v3review.read_text())==expected,'separate exact V3 review required')
 # Special must follow independently verified complete normal run, and excludes its whole paths, holdout and canonical rows.
 normal_refs={};normal_keys=set()
 if stream=='special':
  import chess
  n=root/'day25-expansion/agent05-v3-normal';r=json.loads(normal_receipt.read_text());m.need(r.get('independent_replay')is True and r.get('source_run')=='AG05-FRESH-V3-NORMAL-20261225T2050Z' and r.get('status')=='SOURCE_GATE_REVIEW_PENDING','normal independent complete source receipt required')
  for f in [n/'CONTRACT.json',n/'HOLDOUT.jsonl',n/'JOBS.jsonl',n/'FROZEN-SOURCE-ROWS.jsonl',n/'SOURCE-REPORT.json',*sorted(n.glob('RAW-*.json'))]:normal_refs[f.name]=m.sha(f)
  m.need(r.get('source_artifact_hashes')==normal_refs,'normal receipt exact artifact set mismatch')
  for q in m.readj(n/'HOLDOUT.jsonl'):normal_keys.update(q['suffix_keys'])
  for f in sorted(n.glob('RAW-*.json')):
   q=json.loads(f.read_text());raw=q['stdout_utf8'].encode();m.need(m.h(raw)==q['raw_stdout_sha256'],'normal raw digest')
   for g in map(json.loads,raw.splitlines()):
    b=chess.Board()
    for ply,u in enumerate(g['moves'],1):
     b.push_uci(u)
     if ply>=10:normal_keys.add(digest(b))
 old_known=known;known=lambda k:k in normal_keys or old_known(k);test=set(test)|normal_keys
 m.need(mode=='verify' or (bool(lease) and m.preflight(out.parent,initial=True)['ok']),'fresh lease/storage gate')
 fam=m.book(root);seen=set();hold=[]
 for arm,num in [('node',128),('time',256)]:
  for j in range(num):hold.append(dict(m.opening(m.SEED-10000+len(hold),fam[j%len(fam)],digest,known,seen,True),arm=arm,index=j))
 holdout=m.PathExclusions(seen|test,path_hit);jobs=[];seen=set()
 for i in range(m.SEED,m.SEED+m.ATTEMPTS):
  op=m.opening(i,fam[(i-m.SEED)%len(fam)],digest,lambda k:known(k)or k in holdout,seen,True);jobs.append(dict(index=i,moves_uci=op['moves_uci'],opening_key=op['opening_key'],suffix_keys=op['suffix_keys']))
 contract=dict(technical_exclusion_sha256=TECH_SHA,technical_exclusion_unique_keys=len(technical_keys),technical_reserved_seeds=tj['reserved_seeds'],parallel_workers=4,parallel_batch_pending_cap=8*1024**2,schema='AG05_V3_SOURCE_ONLY_V1',run=m.RUN,stream=stream,seed=m.SEED,attempts=m.ATTEMPTS,train=m.TRAIN,dev=m.DEV,source_only=True,training_authorized=False,labels_authorized=False,historical_clearance=False,exclusions=actual,normal_refs=normal_refs,normal_paths_sha256=m.h(m.canon(sorted(normal_keys))),self_sha256=m.sha(Path(__file__)),review_sha256=m.sha(v3review),independent_refreeze_receipt_sha256=freeze['independent_receipt_sha256'],holdout_sha256=m.h(m.jl(hold)),jobs_sha256=m.h(m.jl(jobs)))
 if mode=='execute' and not out.exists():out.mkdir(mode=0o700)
 m.need(out.is_dir()and not out.is_symlink() and not any(p.name.startswith('.pending-')for p in out.iterdir()),'isolated/no partial path')
 def immutable(name,buf):
  f=out/name
  if f.exists():m.need(not f.is_symlink() and f.read_bytes()==buf,'immutable mismatch '+name)
  else:
   m.need(mode=='execute','missing immutable '+name);m.write_new(out,name,buf)
 immutable('HOLDOUT.jsonl',m.jl(hold));immutable('JOBS.jsonl',m.jl(jobs));immutable('CONTRACT.json',m.canon(contract)+b'\n')
 cmd=[str(root/'gen17-night/selfplay_equalgame_scout_realized_noteacher'),'--eval-file',str(root/'gen17-recovery/gen13-c0.bnn'),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5']
 pool=collections.defaultdict(list);counts=collections.Counter();nodes=0;t=time.monotonic();expected_files={f'RAW-{b:06d}.json'for b in range(0,len(jobs),m.BATCH)}
 m.need(all(p.name in expected_files for p in out.glob('RAW-*.json')),'unexpected batch')
 missing=False;wave={}
 for b in range(0,len(jobs),m.BATCH):
  name=f'RAW-{b:06d}.json';f=out/name;subset=jobs[b:b+m.BATCH];inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in subset).encode()
  if f.exists():
   m.need(not missing and not f.is_symlink(),'non-contiguous raw batches');rec=json.loads(f.read_text());raw=rec['stdout_utf8'].encode();stderr=rec['stderr_utf8'].encode()
   m.need(rec['batch']==b and rec['cmd']==cmd and rec['exit']==0 and rec['input_sha256']==m.h(inp) and rec['raw_stdout_sha256']==m.h(raw) and rec['stderr_sha256']==m.h(stderr) and rec['source_binary_sha256']==m.PINS['gen17-night/selfplay_equalgame_scout_realized_noteacher'],'raw receipt mismatch')
  else:
   missing=True;m.need(mode=='execute' and lease and time.monotonic()-t<3600,'lease/wall hard stop');used=sum(p.stat().st_size for p in out.iterdir()if p.is_file())
   if b not in wave:
    starts=list(range(b,min(len(jobs),b+4*m.BATCH),m.BATCH));m.need(all(not (out/f'RAW-{k:06d}.json').exists()for k in starts),'noncontiguous raw batch before wave')
    m.need(m.preflight(out,used,len(starts)*2**20)['ok'],'4x pending disk hard stop')
    m.need(nodes+sum(len(jobs[k:k+m.BATCH])for k in starts)*(300*2500+20000)<=m.ATTEMPTS*(300*2500+20000),'4x node reserve')
    remaining=3600-(time.monotonic()-t);m.need(remaining>1,'wall reserve');inputs=[''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in jobs[k:k+m.BATCH]).encode()for k in starts]
    wave=dict(zip(starts,parallel_wave(cmd,inputs,timeout=min(90,remaining))))
   raw,stderr=wave.pop(b);rec=dict(batch=b,cmd=cmd,input_sha256=m.h(inp),raw_stdout_sha256=m.h(raw),stderr_sha256=m.h(stderr),stdout_utf8=raw.decode(),stderr_utf8=stderr.decode(),source_binary_sha256=m.PINS['gen17-night/selfplay_equalgame_scout_realized_noteacher'],exit=0)
  rs=list(map(json.loads,raw.splitlines()));m.need([q['index']for q in rs]==[j['index']for j in subset],'raw ordering')
  for q,j in zip(rs,subset):
   st,rr=m.replay(q,j['moves_uci'],digest,known,holdout);counts[st]+=1;nodes+=q['stats']['nodes_fast']+q['stats']['nodes_scout'];m.need(nodes<=m.ATTEMPTS*(300*2500+20000),'node hard stop')
   for row in rr:pool[row['split'],row['phase'],row['stm']].append(row)
  immutable(name,m.canon(rec)+b'\n')
  if b%320==0:print('attempts',b+len(subset),'counts',dict(counts),flush=True)
 owned,supply=m.source_supply(pool);rows,cells,selection=m.select(owned);immutable('PRESELECTION-SUPPLY.json',m.canon(supply)+b'\n');immutable('FROZEN-SOURCE-ROWS.jsonl',m.jl(rows));report=dict(m.quality(rows),run=m.RUN,cells=cells,selection=selection,supply_sha256=m.sha(out/'PRESELECTION-SUPPLY.json'),game_counts=dict(counts),actual_nodes=nodes,source_rows_sha256=m.sha(out/'FROZEN-SOURCE-ROWS.jsonl'),contract_sha256=m.sha(out/'CONTRACT.json'))
 immutable('SOURCE-REPORT.json',m.canon(report)+b'\n');print(json.dumps(dict(report,independent_replay=mode=='verify',source_run=m.RUN,source_artifact_hashes={p.name:m.sha(p)for p in out.iterdir()if p.is_file()and p.name in expected_files|{'CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json'}}),sort_keys=True))

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--stream',choices=CFG,required=True);p.add_argument('--mode',choices=('execute','verify','preflight'),default='preflight');p.add_argument('--lease');p.add_argument('--review',type=Path);p.add_argument('--proof',type=Path);p.add_argument('--independent-refreeze',type=Path);p.add_argument('--v3-review',type=Path);p.add_argument('--normal-receipt',type=Path);a=p.parse_args();root=a.root.resolve(strict=True)
 if a.mode=='preflight':m=load(root);configure(m,a.stream);print(json.dumps(m.preflight(root,initial=True)));return
 run(root,a.stream,a.mode,a.lease,a.review,a.proof,a.independent_refreeze,a.v3_review,a.normal_receipt)
if __name__=='__main__':
 def stop(signum,frame):raise KeyboardInterrupt('source stop')
 signal.signal(signal.SIGTERM,stop);main()
