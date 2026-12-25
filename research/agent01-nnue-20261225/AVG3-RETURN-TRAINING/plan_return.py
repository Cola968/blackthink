"""Read-only local AVG3 training intake / recipe planner. No copying, network or launch."""
from pathlib import Path
import argparse,json,hashlib,math,sys
PINS=json.loads(Path(__file__).with_name('PINS.json').read_text()); CFG=PINS['recipe']; BNN='gen2-run/n7/h512-n7a-g14m-avg3.bnn'; AVG='gen2-run/h512-n7a-g14m/avg3.pt'; ORIGINAL='gen2-run/h512-n7a-g14m'; INIT='gen2-run/champions/h512-a13c0-best.pt'
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,msg):
 if not ok:raise ValueError(msg)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def exact(root,name,want):
 p=root/name
 if not p.is_file():return {'status':'MISSING','expected_sha256':want}
 need(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()),'unsafe file path')
 actual=sha(p);return {'status':'PASS' if actual==want else 'MISMATCH','sha256':actual,'expected_sha256':want,'size':p.stat().st_size}
def pack_integrity(pack,expected=None):
 pack=Path(pack).resolve();m=read(pack/'manifest.json');mh=sha(pack/'manifest.json');need(expected is None or mh==expected,'manifest SHA mismatch')
 need(m.get('format')=='BTDATA1' and m.get('record_bytes')==32,'unsupported manifest')
 total={'train':0,'validation':0};seen=set()
 for f in m['files']:
  name=f['file'];split=f['split'];n=f['rows'];need(Path(name).name==name and name.startswith(split+'-') and split in total and name not in seen and type(n)is int and n>0,'unsafe shard metadata');seen.add(name);p=pack/name
  need(not p.is_symlink() and p.resolve().is_relative_to(pack) and p.stat().st_size==32*n and sha(p)==f['sha256'],'shard size/hash mismatch '+name);total[split]+=n
 need(seen=={p.name for p in pack.glob('*.btd')} and total==m['rows'],'unexpected shard / rows')
 need(total['train']>=CFG['batch'] and total['validation']>0,'pack too small for original batch')
 return {'manifest_sha256':mh,'rows':total,'files_verified':len(seen),'label_source':m.get('label_source'),'historical_identity_only_not_new_data_release':expected is not None}
def lr(step,total):return CFG['lr']*(CFG['lr_final_ratio']+(1-CFG['lr_final_ratio'])*0.5*(1+math.cos(math.pi*min(step,total)/max(total,1))))
def schedule(pack):
 per=pack['rows']['train']//CFG['batch'];total=per*CFG['epochs'];return {'steps_per_epoch':per,'total_steps':total,'full_batch_rows_per_epoch':per*CFG['batch'],'tail_rows_per_epoch':pack['rows']['train']%CFG['batch'],'total_exposures':total*CFG['batch'],'lr_start':lr(0,total),'lr_half':lr(total//2,total),'lr_final_update':lr(total-1,total),'lr_after_last':lr(total,total),'warmup_steps':0,'schedule':'cosine, exact original total steps; no plateau or early stop'}
def checkpoint_info(p,expected_cfg,total,known_hash=None,full=False):
 import torch
 p=Path(p);need(not p.is_symlink()and p.is_file(),'unsafe checkpoint')
 if known_hash:need(sha(p)==known_hash,'checkpoint SHA differs')
 x=torch.load(p,map_location='cpu',weights_only=True);need(isinstance(x,dict) and x.get('config')==expected_cfg,'checkpoint recipe mismatch')
 step=x.get('step');need(type(step)is int and 0<=step<=total,'bad step');sd=x.get('model');need(isinstance(sd,dict)and set(sd)=={'ft.weight','b0','w1','b1'},'unexpected state')
 need(all(isinstance(v,torch.Tensor)and bool(torch.isfinite(v).all())for v in sd.values()),'nonfinite checkpoint')
 need(sd['ft.weight'].shape[-1]==512,'wrong hidden')
 opt=x.get('optimizer');ok=isinstance(opt,dict)and set(opt)=={'state','param_groups'} and len(opt['state'])==4 and len(opt['param_groups'])==1
 if ok:
  ok=all(isinstance(v,dict) and 'step' in v and int(v['step'])==step and 'exp_avg' in v and 'exp_avg_sq' in v and torch.isfinite(v['exp_avg']).all().item() and torch.isfinite(v['exp_avg_sq']).all().item() for v in opt['state'].values())
 if full:need(ok and step>0,'no exact optimizer-state continuation')
 return {'step':step,'full_optimizer':bool(ok),'averaged_epochs':x.get('averaged_epochs'),'tensor_shapes':{k:list(v.shape)for k,v in sd.items()},'file_sha256':sha(p),'trajectory_complete':step==total}
def command(pack,out,init,seed):
 return ['<verified-python.exe>','-u','<verified-source>/tools/nnue_train.py','--pack',str(pack),'--out',str(out),'--arch','3','--hidden','512','--bucket-scheme','1','--qat','--epochs','20','--batch','16384','--lr','0.0002','--lr-final-ratio','0.1','--weight-decay','0','--wdl-lambda','0','--seed',str(seed),'--device','cuda','--stream-chunk-rows','262144','--init-checkpoint',str(init),'--save-every-epoch','--save-best','<owner-approved-gpu only after verified protection and actual lease>']
def new_admission(receipt,pack,expected_parent):
 r=read(receipt);need(r.get('schema')=='BT-AVG3-NEW-DATA-ADMISSION-v1' and r.get('pack_manifest_sha256')==pack['manifest_sha256'] and r.get('rows')==pack['rows'] and r.get('parent_bnn_sha256')==expected_parent,'new approval identity mismatch')
 for k in ('full_game_history_verified','whole_game_historical_test_exclusions_verified','independent_train_dev_test_game_path_separation','exact_labels_nodes_wdl_verified','dedup_verified','source_and_label_gate_pass','research_training_authorized'):
  need(r.get(k)is True,'missing gate '+k)
 for k in ('source_manifest_sha256','full_state_sidecar_sha256','label_receipt_sha256','independent_review_sha256','new_test_metadata_sha256','new_dev_reference_sha256'):
  need(isinstance(r.get(k),str)and len(r[k])==64 and all(c in '0123456789abcdef' for c in r[k]),'missing receipt hash '+k)
 need(r.get('production_approved')is False and r.get('champion_approved')is False and r.get('old_E077_reused')is False,'forbidden release');return {'actual_admission_receipt_sha256':sha(receipt),'approval_requires_independent_source_review_not_self_declared':True}
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);p.add_argument('--source-root',type=Path);p.add_argument('--verify-original-pack',action='store_true');p.add_argument('--inspect-verified-pt',action='store_true');p.add_argument('--resume-pin',type=Path);p.add_argument('--new-pack',type=Path);p.add_argument('--new-admission',type=Path);p.add_argument('--out-plan',type=Path);q=p.parse_args();root=q.root.resolve(strict=True)
 files={n:exact(root,n,h)for n,h in PINS['files'].items()};allpack={n:exact(root,'gen2-run/'+n,h)for n,h in PINS['pack_manifests_relative_to_gen2_run'].items()};report={'scope':'READ-ONLY planning; no recovered weights claimed; no actual training','files':files,'pack_manifest_pins':allpack,'original_recipe_expected':CFG,'bnn_game_test_identity_pass':files[BNN]['status']=='PASS','optimizer_resume':'BLOCK: no handover-pinned full optimizer checkpoint','source_snapshot_matches':None,'commands_are_not_execution_or_authorization':True}
 if q.source_root:report['source_snapshot_matches']={n:exact(q.source_root.resolve(),n,v['sha256'])for n,v in PINS['sources_current_snapshot_not_original_commit_proven'].items()}
 if files[ORIGINAL+'/config.json']['status']=='PASS':need(read(root/(ORIGINAL+'/config.json'))==CFG,'actual config mismatch')
 if q.verify_original_pack:
  pack=pack_integrity(root/PINS['original_pack'],CFG['pack_manifest_sha256']);report['original_pack']=pack;report['original_schedule']=schedule(pack)
  if files[INIT]['status']=='PASS':report['reproduction_command']=command(root/PINS['original_pack'],root/'RESEARCH-ONLY-AVG3-reproduction-seed6',root/INIT,6)
  if q.inspect_verified_pt:
   for name in ('avg3.pt','epoch-18.pt','epoch-19.pt','epoch-20.pt'):
    rel=ORIGINAL+'/'+name
    if files[rel]['status']=='PASS':files[rel]['checkpoint_info']=checkpoint_info(root/rel,CFG,report['original_schedule']['total_steps'],PINS['files'][rel])
   if 'checkpoint_info'in files[AVG]:need(files[AVG]['checkpoint_info']['averaged_epochs']==[18,19,20] and not files[AVG]['checkpoint_info']['full_optimizer'],'AVG3 must be averaged weights only')
   if all('checkpoint_info'in files[ORIGINAL+'/'+n] for n in ('avg3.pt','epoch-18.pt','epoch-19.pt','epoch-20.pt')):
    import torch
    ep=[torch.load(root/ORIGINAL/f'epoch-{e:02d}.pt',map_location='cpu',weights_only=True) for e in (18,19,20)];avg=torch.load(root/AVG,map_location='cpu',weights_only=True)
    need(all(ep[i]['step']==report['original_schedule']['steps_per_epoch']*e for i,e in enumerate((18,19,20))),'epoch step mismatch')
    need(all(torch.equal((sum(x['model'][k].float() for x in ep)/3).to(ep[0]['model'][k].dtype),avg['model'][k]) for k in avg['model']),'AVG3 actual integer/float tensor average differs');report['verified_epoch18_20_tensor_mean_exact']=True

   if q.resume_pin:
    r=read(q.resume_pin);need(r.get('schema')=='BT-AVG3-ORIGINAL-INTAKE-RESUME-v1'and r.get('independently_verified_same_run') is True and r.get('config_sha256')==PINS['files'][ORIGINAL+'/config.json'] and r.get('pack_manifest_sha256')==CFG['pack_manifest_sha256'] and r.get('file') in ('checkpoint.pt','checkpoint.prev.pt'),'missing same-run intake proof')
    info=checkpoint_info(root/ORIGINAL/r['file'],CFG,report['original_schedule']['total_steps'],r['sha256'],True);report['resume_checkpoint']=info;report['optimizer_resume']='TERMINAL: original 20 epochs completed, no more steps under original schedule' if info['trajectory_complete'] else 'CANDIDATE exact continuation only after local engine/runtime/source and independent intake proofs, never mutate original'
 if q.new_pack or q.new_admission:
  need(q.new_pack and q.new_admission,'new data and independent receipt both required');need(files[BNN]['status']=='PASS' and files[AVG]['status']=='PASS','exact AVG3 BNN + float init required for weight fork')
  fresh=pack_integrity(q.new_pack);need(fresh['manifest_sha256']!=CFG['pack_manifest_sha256'],'original data is not new admission');report['new_data_admission']=new_admission(q.new_admission,fresh,PINS['files'][BNN]);report['new_schedule']=schedule(fresh);report['new_fork_commands']=[command(q.new_pack,root/f'RESEARCH-ONLY-AVG3-weightfork-seed{s}',root/AVG,s)for s in (6,83)];report['new_fork_scope']='fresh optimizer on exact averaged float weights; fixed 20 epoch recipe, no exact optimizer continuation; unchanged AVG3 baseline and two seed replicas on same pack'
 if q.out_plan:
  with q.out_plan.open('x',encoding='utf-8')as f:json.dump(report,f,indent=2);f.write('\n')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
