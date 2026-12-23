#!/usr/bin/env python3
"""Private full-epoch T4 pilot performance only, no production weights."""
import argparse,hashlib,json,math,os,shutil,statistics as st,subprocess,sys,tempfile,threading,time
from pathlib import Path
C='723c1744992f3df3c0a618033aadab7ba8546b12'
SOURCE='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855'
PILOT='309a21fa3168efd10a637d0a9f589c2045312e13b46c2a2ca6d24e846413a56a'
CK='fffc65793106387d54861b0ede6415c8141669280afc8e9d24646a349635b472'
UNIQUE=11644;VAL=1515;EXPOSURES=524288;EPOCHS=2
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,x):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(x,indent=2,sort_keys=True));t.replace(p)
def repeated_bytes(data,n,record_bytes=32):
 need(len(data)>0 and len(data)%record_bytes==0 and n>=len(data)//record_bytes,'bad repetition input')
 q,r=divmod(n,len(data)//record_bytes)
 return data*q+data[:r*record_bytes],q,r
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
def combine(results,records,launch,end):
 t0=min(r['start'] for r in results);t1=max(r['end'] for r in results)
 overlap=max(0,min(r['end'] for r in results)-max(r['start'] for r in results))
 gpu={}
 for r in results:
  rows=[q for t,qs in records if r['start']<=t<=r['end'] for q in qs if q['gpu']==r['physical_gpu']]
  gpu[str(r['physical_gpu'])]={'samples':len(rows)}
  for k in ('gpu_pct','memory_pct','used_mib','watts','clock_mhz'):
   vals=[q[k] for q in rows if q[k] is not None];gpu[str(r['physical_gpu'])][k]=st.mean(vals) if vals else None
 exposures=sum(r['train_exposures'] for r in results)
 return {'aggregate_train_exposures':exposures,'joint_train_and_verification_wall_s':t1-t0,'joint_train_and_verification_exposures_per_s':exposures/(t1-t0),'full_case_wall_s':end-launch,'full_case_exposures_per_s':exposures/(end-launch),'simultaneous_overlap_s':overlap,'aggregate_cpu_core_equivalents':sum(r['process_cpu_s'] for r in results)/(t1-t0),'gpu_monitor':gpu,'workers':results}
def child(a):
 import torch
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 need(torch.cuda.device_count()==1 and 'T4' in torch.cuda.get_device_name(0),'expected one visible T4')
 sys.path.insert(0,str(a.source/'tools'));import nnue_train as nt
 root=a.run;run=root/f'gpu{a.gpu}';run.mkdir()
 timing={'load_split':[],'validation':[],'checkpoint_writes':[]};phase='training'
 orig_load,orig_eval,orig_save=nt.load_split,nt.evaluate_split,nt.atomic_save
 def load(*args,**kwargs):
  t=time.monotonic();x=orig_load(*args,**kwargs)
  timing['load_split'].append({'phase':phase,'split':args[1] if len(args)>1 else kwargs.get('split'),'rows':int(x.shape[0]),'bytes':int(x.nbytes),'wall_s':time.monotonic()-t});return x
 def evaluate(*args,**kwargs):
  torch.cuda.synchronize();t=time.monotonic();x=orig_eval(*args,**kwargs);torch.cuda.synchronize()
  timing['validation'].append({'phase':phase,'rows':int(args[1].shape[0]),'wall_s':time.monotonic()-t,'loss':float(x)});return x
 def save(obj,path):
  torch.cuda.synchronize();t=time.monotonic();orig_save(obj,path);torch.cuda.synchronize()
  timing['checkpoint_writes'].append({'file':Path(path).name,'step':obj.get('step'),'bytes':Path(path).stat().st_size,'wall_s':time.monotonic()-t})
 nt.load_split=load;nt.evaluate_split=evaluate;nt.atomic_save=save
 write(root/f'ready{a.gpu}.json',{'torch':torch.__version__})
 wait=time.monotonic()
 while not (root/'start.json').exists():
  need(time.monotonic()-wait<90,'start barrier timeout');time.sleep(.02)
 go=read(root/'start.json')['at'];time.sleep(max(0,go-time.monotonic()))
 t0=time.monotonic();cpu0=time.process_time();torch.cuda.reset_peak_memory_stats()
 expected=(EXPOSURES//a.batch)*EPOCHS;need(EXPOSURES%a.batch==0,'incomplete batch')
 sys.argv=[str(a.source/'tools'/'nnue_train.py'),'--pack',str(a.pack),'--out',str(run),'--hidden','512','--arch','3','--bucket-scheme','1','--qat','--epochs',str(EPOCHS),'--batch',str(a.batch),'--lr','0.0002','--lr-final-ratio','0.1','--weight-decay','0','--wdl-lambda','0','--seed','6','--device','cuda','--owner-approved-gpu','--checkpoint-every','0','--log-every',str(EXPOSURES//a.batch),'--early-stop-patience','0','--lr-plateau-patience','0']
 nt.main();torch.cuda.synchronize();train_end=time.monotonic()
 logs=[json.loads(line) for line in (run/'metrics.jsonl').read_text().splitlines()]
 val_logs=[x for x in logs if 'val_loss' in x];train_logs=[x for x in logs if 'train_loss' in x]
 need([x['step'] for x in val_logs]==[(i+1)*EXPOSURES//a.batch for i in range(EPOCHS)] and [x['step'] for x in train_logs]==[x['step'] for x in val_logs],'epoch coverage mismatch')
 need(all(math.isfinite(x[k]) for k,ls in [('val_loss',val_logs),('train_loss',train_logs)] for x in ls),'nonfinite loss')
 # Actual checkpoint reload, including all AdamW state/step, and deterministic
 # validation from the saved model. No checkpoint is shared/exported.
 phase='verification';ck=run/'checkpoint.pt';t=time.monotonic();state=torch.load(ck,map_location='cpu',weights_only=True);read_s=time.monotonic()-t
 cfg=state['config'];need(state['step']==expected and cfg['hidden']==512 and cfg['arch']=='BT-A3' and cfg['qat'] is True and cfg['batch']==a.batch and cfg['seed']==6 and cfg['pack_manifest_sha256']==sha(a.pack/'manifest.json'),'checkpoint config/step mismatch')
 need('optimizer' in state and len(state['optimizer']['state'])==4,'optimizer state incomplete')
 for param in state['optimizer']['state'].values():
  need(int(param['step'].item())==expected and all(torch.isfinite(v).all().item() for v in param.values() if isinstance(v,torch.Tensor)),'optimizer step/nonfinite state')
 need(all(torch.isfinite(v).all().item() for v in state['model'].values()),'nonfinite checkpoint model')
 prev=run/'checkpoint.prev.pt';need(prev.is_file(),'previous transient checkpoint missing')
 prev_state=torch.load(prev,map_location='cpu',weights_only=True);need(prev_state['step']<=expected and prev_state['config']==cfg,'previous checkpoint invalid');del prev_state
 dev=torch.device('cuda:0');net=nt.BTNet(512,6,qat=True,arch=3,scheme=1).to(dev);net.load_state_dict(state['model'],strict=True)
 val=torch.from_numpy(nt.load_split(a.pack,'validation')).to(dev)
 check_loss=nt.evaluate_split(net,val,0.0,dev)
 need(abs(check_loss-val_logs[-1]['val_loss'])<=1e-7,'checkpoint validation differs')
 end=time.monotonic()
 result={'physical_gpu':a.gpu,'batch':a.batch,'epochs':EPOCHS,'optimizer_steps':expected,'unique_train_rows':UNIQUE,'train_exposures_per_epoch':EXPOSURES,'train_exposures':EXPOSURES*EPOCHS,'unique_validation_rows':VAL,'start':t0,'train_end':train_end,'end':end,'trainer_wall_s':train_end-t0,'checkpoint_verify_wall_s':end-train_end,'trainer_exposures_per_s':EXPOSURES*EPOCHS/(train_end-t0),'checkpoint_verified_exposures_per_s':EXPOSURES*EPOCHS/(end-t0),'process_cpu_s':time.process_time()-cpu0,'loader_validation_checkpoint_timing':timing,'epoch_logs':val_logs,'training_logs':train_logs,'checkpoint_read_s':read_s,'checkpoint_sha256':sha(ck),'checkpoint_bytes':ck.stat().st_size,'previous_checkpoint_sha256':sha(prev),'reloaded_validation_loss':check_loss,'peak_allocated_bytes':torch.cuda.max_memory_allocated(),'peak_reserved_bytes':torch.cuda.max_memory_reserved(),'torch_version':torch.__version__,'checkpoint_verified':True}
 write(root/f'result{a.gpu}.json',result)
def parent():
 t0=time.monotonic();deadline=t0+540
 root=Path('/kaggle/input');prs=list(root.rglob('PILOT_REPORT.json'));need(len(prs)==1,'attach only approved pilot output');pilot=prs[0].parent;r=read(prs[0]);pack=pilot/'pack'
 need(r['source_commit']==C and r['pack_rows']=={'train':UNIQUE,'validation':VAL} and r['checkpoint_step']==100 and r['production_promotion'] is False,'pilot receipt mismatch')
 need(sha(pack/'manifest.json')==PILOT==r['pack_manifest_sha256'] and sha(pilot/'train-h512-cold-smoke'/'checkpoint.pt')==CK==r['checkpoint_sha256'],'pilot exact identity mismatch')
 sources=sorted({x.parent for x in root.rglob('SOURCE_MANIFEST.json') if sha(x)==SOURCE},key=str)
 src=None
 for x in sources:
  m=read(x/'SOURCE_MANIFEST.json')
  if m['ref']==C and all((x/f).is_file() and sha(x/f)==h for f,h in m['sha256'].items()):src=x;break
 need(src is not None,'source integrity mismatch')
 sys.path.insert(0,str(src/'tools'));import nnue_pack as pk
 need(pk.verify_pack(pack)['rows']=={'train':UNIQUE,'validation':VAL},'pilot pack verify')
 m=read(pack/'manifest.json');data=b''.join((pack/f['file']).read_bytes() for f in m['files'] if f['split']=='train')
 need(len(data)==UNIQUE*32 and len({pk.network_key(data[i:i+32]) for i in range(0,len(data),32)})==UNIQUE,'pilot unique identity mismatch')
 repeated,reps,rem=repeated_bytes(data,EXPOSURES);info=nvsmi();need(len(info)==2 and all('T4' in g['name'] for g in info),'only T4 x2 session permitted')
 output=Path('/kaggle/working/BT-DUAL-E2E.json');need(not output.exists(),'no overwrite')
 report={'status':'PARTIAL','source_commit':C,'source_manifest_sha256':SOURCE,'pilot_manifest_sha256':PILOT,'pilot_checkpoint_verified_not_loaded':CK,'unique_train_rows':UNIQUE,'validation_rows':VAL,'exposures_per_epoch':EXPOSURES,'repeat_count_per_unique_row':{'base':reps,'one_extra':rem},'epochs':EPOCHS,'gpu_inventory':info,'cpu_affinity':sorted(os.sched_getaffinity(0)),'cases':[],'notes':['Repeated pilot bytes for throughput only, not additional data/unique positions or strength. All cases process same full exposures, batch changes optimizer update count.','Original trainer exact loader, QAT forward/backward AdamW, validation, durable checkpoint, reload validation verification. Synchronization timing wrappers only around loader/validation/atomic save boundaries.','No champion weights loaded/exported; transient benchmark checkpoints are disposable. No DDP support in pinned trainer; not comparable to independent jobs.'],'train_authorization':False,'production_promotion':False}
 write(output,report)
 with tempfile.TemporaryDirectory(prefix='BT-E2E-',dir='/kaggle/temp') as tmp:
  tmp=Path(tmp);rp=tmp/'repeated-pack';rp.mkdir();train=rp/'train-0000.btd';train.write_bytes(repeated)
  files=[{'file':train.name,'split':'train','rows':EXPOSURES,'source_rows':UNIQUE,'sha256':sha(train)}]
  for f in m['files']:
   if f['split']=='validation':shutil.copyfile(pack/f['file'],rp/f['file']);files.append(f)
  rm={**m,'files':files,'rows':{'train':EXPOSURES,'validation':VAL},'dedup':'none','label_source':'pilot_repeated_performance_only','source_manifest_sha256':PILOT,'performance_only':True,'unique_rows':UNIQUE,'repetition_count':reps,'partial_cycle_rows':rem}
  write(rp/'manifest.json',rm);need(pk.verify_pack(rp)['rows']==rm['rows'],'repeated pack verify')
  report['repeated_pack_manifest_sha256']=sha(rp/'manifest.json');report['repeated_train_sha256']=sha(train)
  cases=[(b,g) for b in (4096,8192,16384,32768) for g in ([0],[0,1])]
  for batch,gpus in cases:
   if time.monotonic()>deadline-25:break
   case={'batch':batch,'gpus':gpus,'status':'FAILED'};launch=time.monotonic()
   with tempfile.TemporaryDirectory(prefix='case-',dir=tmp) as path:
    path=Path(path);ps=[];fs=[];records=[];stop=threading.Event();mon=threading.Thread(target=monitor,args=(stop,records),daemon=True);mon.start()
    try:
     for gpu in gpus:
      f=(path/f'log{gpu}').open('w');fs.append(f)
      env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu),OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',CUBLAS_WORKSPACE_CONFIG=':4096:8')
      args=[sys.executable,'-u',__file__,'--child','--source',str(src),'--pack',str(rp),'--run',str(path),'--gpu',str(gpu),'--batch',str(batch)]
      ps.append(subprocess.Popen(args,env=env,stdout=f,stderr=subprocess.STDOUT))
     cutoff=min(deadline,launch+110)
     while not all((path/f'ready{g}.json').is_file() for g in gpus):
      need(time.monotonic()<cutoff and all(p.poll() is None for p in ps),'before-ready failure/timeout');time.sleep(.05)
     write(path/'start.json',{'at':time.monotonic()+.2})
     while any(p.poll() is None for p in ps):
      need(time.monotonic()<cutoff and all(p.poll() in (None,0) for p in ps),'worker failure/timeout');time.sleep(.1)
     need(all(p.returncode==0 for p in ps),'worker failed')
     a=[read(path/f'result{g}.json') for g in gpus]
     need(all(v['checkpoint_verified'] and v['train_exposures']==EXPOSURES*EPOCHS for v in a),'coverage gate')
     if len(a)==2:need(abs(a[0]['reloaded_validation_loss']-a[1]['reloaded_validation_loss'])<=1e-7,'solo/dual replica mismatch')
     case.update(combine(a,records,launch,time.monotonic()));case['status']='OK'
    except Exception as e:
     case['failure']=str(e)
     for f in fs:f.flush()
     case['worker_log_tail']=[(path/f'log{g}').read_text()[-1200:] for g in gpus if (path/f'log{g}').exists()]
    finally:
     for p in ps:
      if p.poll() is None:p.terminate()
     for p in ps:
      try:p.wait(timeout=5)
      except subprocess.TimeoutExpired:p.kill();p.wait()
     for f in fs:f.close()
     stop.set();mon.join(timeout=6)
    # Receipt before temporary checkpoint removal; only benchmark files in temporary directory.
    report['cases'].append(case);write(output,report);print('CASE',json.dumps(case),flush=True)
 report['elapsed_s']=time.monotonic()-t0;report['status']='COMPLETE' if len(report['cases'])==len(cases) and all(c['status']=='OK' for c in report['cases']) else 'PARTIAL'
 write(output,report);print('E2E_DONE',report['status'],report['elapsed_s'],flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--child',action='store_true');p.add_argument('--source',type=Path);p.add_argument('--pack',type=Path);p.add_argument('--run',type=Path);p.add_argument('--gpu',type=int);p.add_argument('--batch',type=int);a=p.parse_args();child(a) if a.child else parent()
