"""Matched two-seed two-arm final-only optimizer checkpoint / export launch under separate actual lease."""
from pathlib import Path
import argparse,sys,os,json,shutil,hashlib
from matched_common import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'e077-data-scale'))
from bnn_adapter import load_tools,export_verified

def main():
 q=argparse.ArgumentParser();q.add_argument('--mode',required=True,choices=('train','export'))
 for n in ('bundle','original-plan','old-gate','label-gate','devref-gate','refdata','receipt','admission','lease','trainer','packer','exporter','gen13','init','engine','history','run-root','shared-lock'):
  q.add_argument('--'+n,type=Path,required=True)
 q.add_argument('--lease-sha',required=True);q.add_argument('--seed',type=int,choices=SEEDS,required=True);q.add_argument('--arm',type=int,choices=(20000,40000),required=True);a=q.parse_args();L=read(a.lease);check=lambda:check_live(L,a.lease,a.lease_sha);check()
 P,R,packs,pair,refs=verify_inputs(a.bundle,a.original_plan,a.old_gate,a.label_gate,a.devref_gate,a.refdata,a.receipt,a.admission);index=ARM_ORDER.index((a.seed,a.arm));out=a.run_root.resolve()/f'seed{a.seed}-teacher{a.arm}';pack=packs[a.arm];need(not a.run_root.is_symlink() and a.run_root.is_dir() and a.run_root.resolve()!=a.bundle.resolve(),'isolated run root')
 required=dict(schema='BT-E094-MATCHED-H512-LEASE-v1',agent_id='BT-AG01',coordinator='Ram Dotman',mode=a.mode,budget_eur=0,local_only=True,production_approved=False,champion_approved=False,seed=a.seed,arm=a.arm,threads=1,steps=P['steps'],admission_sha256=sha(a.admission),plan_sha256=R['control_plan_sha256'],pack_manifest_sha256=R['pack_manifest_sha256'][str(a.arm)],out=str(out),shared_lock=str(a.shared_lock.resolve()),launcher_sha256=sha(Path(__file__)),dataforge_active=False,checkpoint_cap_bytes=CHECKPOINT_CAP,export_cap_bytes=EXPORT_CAP,other_reserved_bytes=BASE_RESERVE,final_full_checkpoint_only=True)
 need(all(L.get(k)==v for k,v in required.items()) and L.get('run_id') and L.get('machine_lease_id') and L.get('research_'+a.mode+'_authorized')is True,'exact exclusive lease missing');need(sha(a.init)==INIT and sha(a.gen13)==GEN13 and sha(a.engine)==ENGINE and sha(a.trainer)==TRAINER,'pinned assets differ')
 # Enforce completed durable prior arms in fixed order; no stage-1 outcome choice.
 for seed,teacher in ARM_ORDER[:index]:
  old=a.run_root/f'seed{seed}-teacher{teacher}';x=read(old/'FINAL-EXPORT-RECEIPT.json');need(x['seed']==seed and x['arm']==teacher and x['plan_sha256']==R['control_plan_sha256'] and x['file_sha256']==sha(old/'final-research.bnn') and x['checkpoint_sha256']==sha(old/'checkpoint.pt'),'prior arm incomplete')
 need(sha(a.history)==R['pins']['old_history_sha256'],'original full state history differs');hist={r['id']:r for r in readj(a.history)};byid={r['id']:r for r in pair};fens=[]
 for id in P['validation'][:16]:
  h0=hist[id];r=byid[id];need(h0['split']=='validation' and h0['game_sha256']==r['game_id'] and h0['game_index']==r['game_index'] and h0['canonical_sha256']==r['canonical_id'] and h0['history_sha256']==r['state_id'],'FEN proof identity differs');fens.append({'id':id,'fen':h0['true_fen']})
 nt,ex,pk=load_tools(a.trainer,a.exporter,a.packer);need(all(pk.verify_pack(q)['rows']=={'train':P['train_count'],'validation':P['dev_count']}for q in packs.values()),'actual BTDATA1 pack verify failed')
 import torch
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'e077-storage-guard'))
 from checkpoint_store import Store
 from torch_adapter import save_full_state
 from run_night_train import check_live as ignored
 cfg=dict(hidden=512,seed=a.seed,batch=128,epochs=8,lr=3e-5,lr_final_ratio=.1,weight_decay=0.0,**{'lambda':0.0},qat=True,bucket_scheme=1,init_checkpoint_sha256=INIT,pack_manifest_sha256=sha(pack/'manifest.json'),train_shard_limit=0,arch='BT-A2',device_type='cpu',torch=str(torch.__version__))
 check()
 if a.mode=='train':
  need(not out.exists(),'existing arm STOP; no deletion/restart overwrite. Separate approved new root for exact retry only after actual failure receipt')
  need(shutil.disk_usage(a.run_root).free>=required_start(4-index),'full remaining-arm disk reservation not met (including floor/reserve/cushion)');out.mkdir(mode=0o700,exist_ok=False)
  st=Store(out,a.shared_lock,CHECKPOINT_CAP,(),dataforge_active=False,export_cap=EXPORT_CAP,other_reserved_bytes=BASE_RESERVE+(3-index)*(CHECKPOINT_CAP+EXPORT_CAP)+CUSHION)
  with st.locked():st.preflight()
  current=out/'checkpoint.pt';old_lr=nt.lr_scaled;done=False
  def guarded_lr(*args,**kw):check();return old_lr(*args,**kw)
  def guarded_save(obj,path):
   nonlocal done
   check();need(Path(path).resolve()==current.resolve(),'extra/model-only save prohibited');step=obj['step']
   if step!=P['steps'] or done:return
   need(not current.exists(),'final already present');result=save_full_state(st,obj,cfg,lambda n:n==P['steps']);done=True
   with (out/'FINAL-CHECKPOINT-STORAGE-RECEIPT.json').open('x')as f:json.dump(result,f);f.write('\n');f.flush();os.fsync(f.fileno())
  nt.lr_scaled=guarded_lr;nt.atomic_save=guarded_save
  sys.argv=[str(a.trainer),'--pack',str(pack),'--out',str(out),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs','8','--batch','128','--lr','3e-5','--lr-final-ratio','.1','--weight-decay','0','--wdl-lambda','0','--seed',str(a.seed),'--device','cpu','--threads','1','--qat','--init-checkpoint',str(a.init),'--log-every',str(P['steps']//4),'--stop-after-steps',str(P['steps'])];nt.main();check()
  s=torch.load(current,map_location='cpu',weights_only=True);need(done and s['step']==P['steps'] and s['config']==cfg and bool(s['optimizer']['state']) and all(int(v['step'])==P['steps']for v in s['optimizer']['state'].values()) and set(x.name for x in out.glob('*.pt'))=={'checkpoint.pt'},'actual final checkpoint/optimizer incomplete');print(json.dumps(dict(seed=a.seed,arm=a.arm,steps=s['step'],exposures=s['step']*128,checkpoint_sha256=sha(current),scope='final optimizer checkpoint only; separate export required')));return
 # Export only exact final. Full matched dev, original engine 16 positions; no intermediate selection.
 need(out.is_dir() and sha(out/'checkpoint.pt')==L.get('checkpoint_sha256') and read(out/'config.json')==cfg and set(x.name for x in out.glob('*.pt'))=={'checkpoint.pt'},'fixed final checkpoint mismatch');need(not (out/'FINAL-EXPORT-RECEIPT.json').exists(),'prior export receipt exists');val=nt.load_split(pack,'validation');need(len(val)==P['dev_count'],'full matched dev count differs');st=Store(out,a.shared_lock,CHECKPOINT_CAP,(),dataforge_active=False,export_cap=EXPORT_CAP,other_reserved_bytes=BASE_RESERVE+(3-index)*(CHECKPOINT_CAP+EXPORT_CAP)+CUSHION)
 result=export_verified(st,cfg,P['steps'],val,fens,a.engine,nt,ex,pk,False,P['validation'],check,L['checkpoint_sha256']);result.update(seed=a.seed,arm=a.arm,plan_sha256=R['control_plan_sha256'],pack_manifest_sha256=R['pack_manifest_sha256'][str(a.arm)],admission_sha256=sha(a.admission),scope='matched full fixed final research only; no Elo/Champion');
 with (out/'FINAL-EXPORT-RECEIPT.json').open('x')as f:json.dump(result,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()
