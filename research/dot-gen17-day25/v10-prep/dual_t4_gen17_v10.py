#!/usr/bin/env python3
"""Launch two independent matched GEN17 research arms on two actual Tesla T4s.
Refuses absent full available-path receipts; planning selftest runs no training."""
import argparse,hashlib,json,os,pathlib,subprocess,sys,time
import gen17_warmtrain_v10 as g
V10='009c002e7918687ff2950bcda741eab8c734fdc67fba2d6065c824b8cb9650c1'
STATIC_RESERVE='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50'
N13='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(f):return hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def arms(indices,seed,lrs=(3e-5,1e-5)):
 need(len(indices)==2 and len(set(indices))==2,'two distinct physical devices required')
 need(len(lrs)==2 and len(set(lrs))==2 and all(v in (1e-5,2e-5,3e-5,5e-5) for v in lrs),'matched distinct supported learning rates')
 return [{'id':f'lr{v:.0e}-s{seed}','gpu':i,'lr':str(v),'seed':seed} for i,v in zip(indices,lrs)]
def selftest():
 a,b=arms(['0','1'],79);assert a['gpu']!=b['gpu'] and a['seed']==b['seed'] and a['lr']!=b['lr']
 try:arms(['0','0'],79)
 except RuntimeError:pass
 else:raise AssertionError('duplicate GPU assignment')
 print('PASS: independent distinct device mapping and equal seed, no runtime or training launched')
def main():
 p=argparse.ArgumentParser();p.add_argument('--selftest',action='store_true');p.add_argument('--wrapper',type=pathlib.Path);p.add_argument('--tools',type=pathlib.Path);p.add_argument('--holdout',type=pathlib.Path);p.add_argument('--gate',type=pathlib.Path);p.add_argument('--gate-sha');p.add_argument('--engine',type=pathlib.Path);p.add_argument('--engine-sha');p.add_argument('--portable-parity',type=pathlib.Path);p.add_argument('--net',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path);p.add_argument('--epochs',type=int,choices=(1,2,4,8),default=1);p.add_argument('--lr-a',type=float,choices=(1e-5,2e-5,3e-5,5e-5),default=3e-5);p.add_argument('--lr-b',type=float,choices=(1e-5,2e-5,3e-5,5e-5),default=1e-5);p.add_argument('--warmup',action='store_true');p.add_argument('--ema',type=float,choices=(0.,.95,.99,.999),default=0.);p.add_argument('--early-stop-patience',type=int,choices=(0,2,3),default=0);p.add_argument('--batch',type=int,choices=(0,256,512,1024,2048,4096),default=0);p.add_argument('--seed',type=int,choices=(79,83,89,97),default=79);z=p.parse_args()
 if z.selftest:return selftest()
 need(all((z.wrapper,z.tools,z.holdout,z.gate,z.gate_sha,z.engine,z.engine_sha,z.net,z.out)),'explicit inputs required')
 need(pathlib.Path('/kaggle/input').is_dir() and pathlib.Path('/kaggle/working').is_dir() and z.out.resolve().is_relative_to(pathlib.Path('/kaggle/working').resolve()),'Kaggle-only launcher and working output')
 need(sha(z.wrapper)==V10 and sha(z.net)==N13 and sha(z.gate)==z.gate_sha,'exact identities required')
 r=json.loads(z.gate.read_text());m=json.loads((z.gate.parent/'manifest.json').read_text())
 need(r['status']=='RESEARCH_GATE_PASSED' and r['training_authorized'] is True and r['research_only'] and len(r['additional_receipts'])==2 and r.get('static_technical_reserve_sha256')==STATIC_RESERVE and m.get('static_technical_reserve_sha256')==STATIC_RESERVE and r['pack_manifest_sha256']==sha(z.gate.parent/'manifest.json') and m['teacher_sha256']==N13 and m['wdl_policy']=='prospective_claim_unknown_v2','strict available-path gate required')
 g.require_external_metadata(r,m)
 raw=subprocess.check_output(['nvidia-smi','--query-gpu=index,name,memory.total','--format=csv,noheader,nounits'],text=True,timeout=10)
 devices=[tuple(x.strip() for x in l.split(',')) for l in raw.splitlines() if l.strip()]
 need(len(devices)==2 and all('T4' in d[1] and int(d[2])>=14000 for d in devices),'exact dual T4 observation required')
 visible=os.environ.get('CUDA_VISIBLE_DEVICES')
 need(visible is None or visible.strip()==','.join(d[0] for d in devices),'unexpected CUDA visibility mapping')
 aa=arms([d[0] for d in devices],z.seed,(z.lr_a,z.lr_b));need(not z.out.exists(),'fresh output required');z.out.mkdir(parents=True)
 plan={'status':'T4_LAUNCH_PLAN','devices':devices,'matched_pack_sha256':r['pack_manifest_sha256'],'gate_sha256':z.gate_sha,'arms':aa,'epochs':z.epochs,'batch_request':z.batch,'warmup':z.warmup,'ema':z.ema,'early_stop_patience':z.early_stop_patience,'source_bnn_sha256':N13,'research_only':True,'champion_approved':False}
 (z.out/'DUAL_PLAN.json').write_text(json.dumps(plan,indent=2))
 procs=[];start=time.time()
 try:
  for a in aa:
   dest=z.out/a['id'];log=(z.out/(a['id']+'.log')).open('w');cmd=[sys.executable,str(z.wrapper),'train','--tools',str(z.tools),'--holdout',str(z.holdout),'--gate',str(z.gate),'--gate-sha',z.gate_sha,'--engine',str(z.engine),'--engine-sha',z.engine_sha,'--net',str(z.net),'--out',str(dest),'--arm','gen13-low','--lr',a['lr'],'--seed',str(z.seed),'--epochs',str(z.epochs),'--batch',str(z.batch),'--wdl-lambda','0']
   if z.portable_parity:cmd+=['--portable-parity',str(z.portable_parity)]
   if z.warmup:cmd+=['--warmup']
   if z.ema:cmd+=['--ema',str(z.ema)]
   if z.early_stop_patience:cmd+=['--early-stop-patience',str(z.early_stop_patience)]
   env=dict(os.environ,CUDA_VISIBLE_DEVICES=a['gpu'],CUBLAS_WORKSPACE_CONFIG=':4096:8')
   q=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env);procs.append((a,q,log,dest));print('GEN17_ARM_STARTED',a['id'],a['gpu'],q.pid,flush=True)
  result=[]
  for a,q,log,dest in procs:
   code=q.wait();log.close();rr=dest/'RESULT.json';v={'id':a['id'],'physical_device':a['gpu'],'exit_code':code,'verified_result':False}
   if code==0 and rr.is_file():
    t=json.loads(rr.read_text());need(t['status']=='RESEARCH_ONLY_Q3_PASSED' and not t['champion_approved'] and all(sha(dest/f)==h for f,h in t['files'].items()),'output hash or Q3 gate mismatch')
    v.update({'verified_result':True,'result_sha256':sha(rr),'steps':t['steps'],'full_batch_exposures':t['actual_full_batch_exposures']})
   result.append(v)
  outcome={'status':'COMPLETE' if all(x['verified_result'] for x in result) else 'PARTIAL_OR_FAILED','arms':result,'wall_seconds':time.time()-start,'research_only':True}
  (z.out/'DUAL_RESULT.json').write_text(json.dumps(outcome,indent=2));print(json.dumps(outcome),flush=True)
 finally:
  for a,q,log,dest in procs:
   if q.poll() is None:q.terminate();q.wait(timeout=20)
   if not log.closed:log.close()
if __name__=='__main__':main()
