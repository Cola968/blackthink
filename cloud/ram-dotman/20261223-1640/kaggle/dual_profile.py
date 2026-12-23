#!/usr/bin/env python3
"""Private performance-only BT-A3 H512 QAT microbenchmark; no weights saved."""
import argparse, hashlib,json,os,resource,statistics as st,subprocess,sys,tempfile,time,threading,traceback
from pathlib import Path
C='723c1744992f3df3c0a618033aadab7ba8546b12'
SOURCE='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855'
COUNTS={'train':11644,'validation':1515}
PILOT_PACK='309a21fa3168efd10a637d0a9f589c2045312e13b46c2a2ca6d24e846413a56a'
PILOT_CHECKPOINT='fffc65793106387d54861b0ede6415c8141669280afc8e9d24646a349635b472'
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,x):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(x,indent=2,sort_keys=True));t.replace(p)
def mean(xs):return st.mean(xs) if xs else None
def child(args):
 os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
 os.environ['OMP_NUM_THREADS']=str(args.threads);os.environ['MKL_NUM_THREADS']=str(args.threads);os.environ['OPENBLAS_NUM_THREADS']=str(args.threads)
 if args.cores:os.sched_setaffinity(0,{int(x) for x in args.cores.split(',')})
 import torch
 torch.set_num_threads(args.threads);torch.set_num_interop_threads(1)
 torch.cuda.set_device(args.gpu);dev=torch.device('cuda:'+str(args.gpu))
 torch.backends.cuda.matmul.allow_tf32=False;torch.use_deterministic_algorithms(True)
 need('T4' in torch.cuda.get_device_name(dev),'expected Tesla T4')
 sys.path.insert(0,str(args.source/'tools'))
 from nnue_train import BTNet,load_split,decode,loss_of
 t0=time.monotonic();raw=torch.from_numpy(load_split(args.pack,'train'));load_s=time.monotonic()-t0
 need(raw.shape==(COUNTS['train'],32),'not pilot data')
 t0=time.monotonic();raw=raw.to(dev);torch.cuda.synchronize(dev);copy_s=time.monotonic()-t0
 net=BTNet(512,6,qat=True,arch=3,scheme=1).to(dev)
 opt=torch.optim.AdamW(net.parameters(),lr=0.0002,weight_decay=0)
 n=raw.shape[0];batch=args.batch
 # Identical indices/seed within all cases for a given batch. No validation data used.
 def ids(step):
  epoch,k=divmod(step,n//batch)
  if k==0 or ids.perm is None:
   g=torch.Generator().manual_seed(6*1000003+epoch);ids.perm=torch.randperm(n,generator=g)
  return ids.perm[k*batch:(k+1)*batch].to(dev)
 ids.perm=None;t0=time.monotonic();cache=decode(raw,3,1,need_classical=False) if args.cache else None
 torch.cuda.synchronize(dev);cache_s=time.monotonic()-t0
 def step(i,profile=False):
  ev=[torch.cuda.Event(enable_timing=True) for _ in range(5)] if profile else None
  if ev:ev[0].record()
  ix=ids(i);rec=None
  if cache is None:rec=raw[ix]
  if ev:ev[1].record()
  d=decode(rec,3,1,need_classical=False) if cache is None else {k:v[ix] for k,v in cache.items()}
  if ev:ev[2].record()
  opt.zero_grad(set_to_none=True);l=loss_of(net,d,0.0);l.backward()
  if ev:ev[3].record()
  opt.step();net.clip_()
  if ev:ev[4].record()
  return ev,l
 warm=8;t=time.monotonic()
 for i in range(warm):_,l=step(i)
 torch.cuda.synchronize(dev);warm_s=time.monotonic()-t;need(torch.isfinite(l).item(),'nonfinite warmup')
 torch.cuda.reset_peak_memory_stats(dev)
 write(args.run/f'ready{args.gpu}.json',{'warmup_s':warm_s,'cpu_affinity':sorted(os.sched_getaffinity(0))})
 while not (args.run/'start.json').exists():
  need(time.monotonic()-t<90,'start barrier timeout');time.sleep(.02)
 go=read(args.run/'start.json')['at'];time.sleep(max(0,go-time.monotonic()))
 evs=[];cpu0=time.process_time();t0=time.monotonic()
 for i in range(warm,warm+args.steps):
  ev,l=step(i,True);evs.append(ev)
 torch.cuda.synchronize(dev);end=time.monotonic();cpu_s=time.process_time()-cpu0
 need(torch.isfinite(l).item(),'nonfinite measured step')
 phases={}
 for j,k in enumerate(('index_copy','decode_or_cached_gather','forward_backward_qat','optimizer_clip')):
  vals=[e[j].elapsed_time(e[j+1]) for e in evs]
  phases[k]={'total_ms':sum(vals),'mean_ms':mean(vals),'median_ms':st.median(vals)}
 result={'gpu':args.gpu,'torch_cpu_threads':args.threads,'batch':batch,'cache':args.cache,'steps':args.steps,'samples':args.steps*batch,'t0':t0,'end':end,'wall_s':end-t0,'samples_per_s':args.steps*batch/(end-t0),'process_cpu_s':cpu_s,'phase_cuda_event_intervals':phases,'warmup_steps':warm,'warmup_s':warm_s,'pack_load_s':load_s,'raw_h2d_s':copy_s,'decode_cache_build_s':cache_s,'peak_allocated_bytes':torch.cuda.max_memory_allocated(dev),'peak_reserved_bytes':torch.cuda.max_memory_reserved(dev),'torch':torch.__version__,'device_name':torch.cuda.get_device_name(dev),'cpu_affinity':sorted(os.sched_getaffinity(0)),'finite_loss':True}
 write(args.run/f'result{args.gpu}.json',result)
def nvsmi():
 p=subprocess.run(['nvidia-smi','--query-gpu=index,name,utilization.gpu,utilization.memory,memory.used,memory.total,power.draw,clocks.sm','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5)
 if p.returncode:return []
 result=[]
 for line in p.stdout.splitlines():
  f=[x.strip() for x in line.split(',')]
  if len(f)!=8:continue
  def num(x):
   try:return float(x)
   except ValueError:return None
  result.append({'gpu':int(f[0]),'name':f[1],**dict(zip(('gpu_pct','memory_pct','used_mib','total_mib','watts','clock_mhz'),map(num,f[2:])))})
 return result
def monitor(stop,records):
 while not stop.is_set():
  try:records.append((time.monotonic(),nvsmi()))
  except (OSError,subprocess.TimeoutExpired):pass
  stop.wait(1)
def combine(results,records):
 if not results:return None
 t0=min(r['t0'] for r in results);end=max(r['end'] for r in results)
 overlap=max(0,min(r['end'] for r in results)-max(r['t0'] for r in results))
 gpu={}
 for r in results:
  rows=[q for t,qs in records if r['t0']<=t<=r['end'] for q in qs if q['gpu']==r['gpu']]
  gpu[str(r['gpu'])]={'samples':len(rows),**{k:mean([q[k] for q in rows if q[k] is not None]) for k in ('gpu_pct','memory_pct','used_mib','watts','clock_mhz')}}
 samples=sum(r['samples'] for r in results);wall=end-t0
 return {'aggregate_samples':samples,'joint_wall_s':wall,'aggregate_samples_per_s':samples/wall,'simultaneous_overlap_s':overlap,'aggregate_cpu_core_equivalents':sum(r['process_cpu_s'] for r in results)/wall,'gpu_monitor':gpu,'workers':results}
def parent():
 start=time.monotonic();deadline=start+360
 root=Path('/kaggle/input')
 pr=list(root.rglob('PILOT_REPORT.json'));need(len(pr)==1,'attach only approved 600-game pilot output')
 pilot=pr[0].parent;report=read(pr[0]);pack=pilot/'pack';ck=pilot/'train-h512-cold-smoke'/'checkpoint.pt'
 need(report['source_commit']==C and report['pack_rows']==COUNTS and report['checkpoint_step']==100 and report['production_promotion'] is False,'pilot receipt mismatch')
 need(sha(pack/'manifest.json')==report['pack_manifest_sha256'] and sha(ck)==report['checkpoint_sha256'],'pilot bytes mismatch')
 if PILOT_PACK:need(report['pack_manifest_sha256']==PILOT_PACK,'pilot manifest pin mismatch')
 if PILOT_CHECKPOINT:need(report['checkpoint_sha256']==PILOT_CHECKPOINT,'pilot checkpoint pin mismatch')
 sources=sorted({p.parent for p in root.rglob('SOURCE_MANIFEST.json') if sha(p)==SOURCE},key=str)
 src=None
 for p in sources:
  m=read(p/'SOURCE_MANIFEST.json');need(m['ref']==C,'source commit mismatch')
  if all((p/f).is_file() and sha(p/f)==h for f,h in m['sha256'].items()):src=p;break
 need(src is not None,'attach exact verified source dataset')
 m=read(pack/'manifest.json');need(m['rows']==COUNTS and m['format']=='BTDATA1' and m['record_bytes']==32,'pack format mismatch')
 for f in m['files']:need(sha(pack/f['file'])==f['sha256'] and (pack/f['file']).stat().st_size==32*f['rows'],'pilot shard mismatch')
 # No model weights loaded; checkpoint checksum above proves receipt identity only.
 info=nvsmi();need(len(info)==2 and all('T4' in g['name'] for g in info),'only T4 x2 session allowed')
 cores=sorted(os.sched_getaffinity(0));need(len(cores)>=2,'need at least two CPU cores')
 out=Path('/kaggle/working/BT-DUAL-PROFILE.json');need(not out.exists(),'refusing overwrite')
 report_out={'status':'PARTIAL','source_commit':C,'source_manifest_sha256':SOURCE,'pilot_manifest_sha256':sha(pack/'manifest.json'),'pilot_checkpoint_sha256_verified_not_loaded':sha(ck),'pilot_report_sha256':sha(pr[0]),'pilot_pack_rows':COUNTS,'seed':6,'arch':'BT-A3 H512 QAT scheme1','training_authorization':False,'no_evaluation_or_elo':True,'no_weights_exported':True,'gpu_inventory':info,'cpu_affinity':cores,'cpu_cgroup_max':Path('/sys/fs/cgroup/cpu.max').read_text().strip() if Path('/sys/fs/cgroup/cpu.max').exists() else None,'cases':[],'note':'Steady-state microkernel benchmark uses the actual trainer model, loss, optimizer, decode and clipping; all source files untouched, no epoch validation/checkpoint overhead. Event intervals include dispatch gaps, not pure GPU kernel time.'}
 write(out,report_out)
 cases=[(1024,[0],False,False,1),(1024,[1],False,False,1),(1024,[0,1],False,False,1),(1024,[0,1],False,False,4),(4096,[0],False,False,1),(4096,[0,1],False,False,1),(8192,[0],False,False,1),(8192,[0,1],False,False,1),(4096,[0,1],True,False,1),(4096,[0,1],False,True,1)]
 for batch,gpus,cache,pin,threads in cases:
  if time.monotonic()>deadline-35:break
  steps=max(24,131072//batch)
  with tempfile.TemporaryDirectory(prefix='BT-GPU-profile-',dir='/kaggle/temp') as tmp:
   run=Path(tmp);ps=[];fs=[];records=[];stop=threading.Event();mon=threading.Thread(target=monitor,args=(stop,records),daemon=True);mon.start()
   case={'batch':batch,'gpus':gpus,'decoded_cache':cache,'split_affinity':pin,'torch_cpu_threads':threads,'status':'FAILED'}
   try:
    for j,gpu in enumerate(gpus):
     f=(run/f'log{gpu}').open('w');fs.append(f)
     cmd=[sys.executable,'-u',__file__,'--child','--source',str(src),'--pack',str(pack),'--run',str(run),'--gpu',str(gpu),'--batch',str(batch),'--steps',str(steps),'--threads',str(threads)]
     if cache:cmd+=['--cache']
     if pin:cmd+=['--cores',','.join(map(str,cores[j::len(gpus)]))]
     ps.append(subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT))
    case_deadline=min(deadline,time.monotonic()+65)
    while not all((run/f'ready{g}.json').is_file() for g in gpus):
     need(time.monotonic()<case_deadline and all(p.poll() is None for p in ps),'worker failed/timeout before ready');time.sleep(.05)
    write(run/'start.json',{'at':time.monotonic()+.2})
    for p in ps:need(p.wait(timeout=max(1,case_deadline-time.monotonic()))==0,'worker failed')
    a=[read(run/f'result{g}.json') for g in gpus];case.update(combine(a,records));case['status']='OK'
   except Exception as e:
    case['failure']=type(e).__name__+': '+str(e)
    for f in fs:f.flush()
    case['worker_log_tail']=[(run/f'log{g}').read_text()[-1200:] for g in gpus if (run/f'log{g}').exists()]
   finally:
    for p in ps:
     if p.poll() is None:p.terminate()
    for p in ps:
     try:p.wait(timeout=5)
     except subprocess.TimeoutExpired:p.kill();p.wait()
    for f in fs:f.close()
    stop.set();mon.join(timeout=6)
   report_out['cases'].append(case);write(out,report_out);print('CASE',json.dumps(case),flush=True)
 report_out['elapsed_s']=time.monotonic()-start
 report_out['status']='COMPLETE' if len(report_out['cases'])==len(cases) and all(c['status']=='OK' for c in report_out['cases']) else 'PARTIAL'
 write(out,report_out);print('PROFILE_DONE',report_out['status'],report_out['elapsed_s'],flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--child',action='store_true');p.add_argument('--source',type=Path);p.add_argument('--pack',type=Path);p.add_argument('--run',type=Path);p.add_argument('--gpu',type=int);p.add_argument('--batch',type=int);p.add_argument('--steps',type=int);p.add_argument('--cache',action='store_true');p.add_argument('--cores');p.add_argument('--threads',type=int,default=1)
 a=p.parse_args();child(a) if a.child else parent()
