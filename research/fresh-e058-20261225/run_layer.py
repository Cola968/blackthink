"""E058 isolated output-matrix LR2x on fresh E050 data ONLY, E051 identical uniform baseline.
No V10/E045/normbig or historical gate change. Actual synthetic default parity prerequisite.
"""
from pathlib import Path
import hashlib,json,subprocess,sys,torch,concurrent.futures,time,os
P=Path(__file__).resolve().parent;D=P.parent;B=P.parents[2]
orig=B/'gen17-pipeline-audit-20261225/tools';patched=P/'tools';init=D.parent/'true20k-pilot-preflight/warmstart-check/start.pt'
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'))+'\n'
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
receipt=json.load((P/'SYNTHETIC-RECEIPT.json').open());assert receipt['default_exact_model_optimizer_config_parity']and receipt['grouped_checkpoint_resume']and receipt['lr_ratio']==2 and receipt['no_project_data']
assert sha(patched/'nnue_train.py')==receipt['patched_train_sha256']=='2d16cbc3a229b9a417fc368611ccff47e073d422f7ba123f48998d18a1c82006'
assert sha(orig/'nnue_train.py')==receipt['original_train_sha256']=='9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505'
for f in orig.glob('*.py'):
 if f.name!='nnue_train.py':assert sha(f)==sha(patched/f.name)
gf=D/'FRESH-RESEARCH-GATE.json';assert sha(gf)=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4';g=json.load(gf.open())
assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS'and g['isolated_research_training_authorized']and g['fresh_only']and not g['v10_research_gate_passed']and not g['production_gate_approved'] and not g['champion_approved']
assert sha(init)=='864a4da005f1c06396519f22e6cbaa62f48cb6e0744cc6c6ab987c6ebc23893a'
pack=D/g['packs']['20000']['directory'];assert sha(pack/'manifest.json')==g['packs']['20000']['manifest_sha256']
R=D/'RESEARCH-ONLY-E051-runs';r=json.load((R/'RESULT.json').open());assert sha(R/'RESULT.json')=='d00b7b3dadadfb29b96f250b39d6964a43350a4f7b03c65a38c44aafab50a0d0'
base={x['seed']:x for x in r['results']if x['arm']==20000};assert all(x['matched_steps']==368 for x in base.values())
engine=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink';assert sha(engine)=='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b'
batch=128;epochs=16;steps=23;root=P/'RESEARCH-ONLY-E058-runs';root.mkdir(exist_ok=False)
plan=dict(scope='E058 isolated w1 output LR2x only; compare existing E051 uniform20k same exact seed/pack/init/schedule/steps/batch, matched common epoch if early-stop.',source_gate_sha256=sha(gf),synthetic_receipt_sha256=sha(P/'SYNTHETIC-RECEIPT.json'),baseline_result_sha256=sha(R/'RESULT.json'),output_lr_multiplier=2.0,base_lr=3e-5,batch=batch,epochs=epochs,steps_per_epoch=steps,planned_steps=368,seeds=[79,83],wdl_lambda=0,isolated_fresh_research_only=True,unknown_historical_overlap=g['unknown_historical_overlap'],production_gate_approved=False,champion_approved=False)
atomic(root/'PLAN.json',js(plan))
fens=R/'NEW-DEVVAL-Q3-FENS.txt';assert len(fens.read_text().splitlines())==16
def export(script,out,ck,dest,report,log):
 with log.open('wb')as f:rc=subprocess.run([sys.executable,str(script),'--run',str(out),'--pack',str(pack),'--out',str(dest),'--report',str(report),'--engine',str(engine),'--check-fens',str(fens),'--checkpoint',ck],stdout=f,stderr=subprocess.STDOUT).returncode
 assert rc==0
 q=json.load(report.open());assert q['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and q['engine_cross_check']=={'positions':16,'mismatches':0}
 return q
def run(seed):
 d=root/f'seed{seed}';d.mkdir();out=d/'trainer';cmd=[sys.executable,str(patched/'nnue_train.py'),'--pack',str(pack),'--out',str(out),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs','16','--batch','128','--lr','3e-5','--lr-final-ratio','.1','--wdl-lambda','0','--seed',str(seed),'--device','cpu','--threads','4','--qat','--init-checkpoint',str(init),'--save-best','--save-every-epoch','--checkpoint-every','23','--log-every','11','--early-stop-patience','2','--output-weight-lr-multiplier','2.0']
 t=time.monotonic()
 with (d/'TRAIN.log').open('wb')as f:p=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT);atomic(d/'RUN.json',js(dict(seed=seed,pid=p.pid,cmd=cmd,plan_sha256=sha(root/'PLAN.json'))));print('ACTUAL E058 CPU STEP RUN',seed,p.pid,flush=True);code=p.wait()
 assert code==0
 ck=torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True);groups=ck['optimizer']['param_groups'];assert ck['config']['output_weight_lr_multiplier']==2.0 and abs(groups[1]['lr']/groups[0]['lr']-2)<1e-10
 epochs_new={}
 for f in sorted(out.glob('epoch-*.pt')):
  ep=int(f.stem.split('-')[1]);z=torch.load(f,map_location='cpu',weights_only=True);assert z['step']==ep*steps;epochs_new[ep]=(f.name,sha(f))
 common=sorted(set(epochs_new)&{int(k)for k in base[seed]['epochs']});assert common;ep=common[-1]
 bn=d/f'RESEARCH-ONLY-E058-seed{seed}-output2x-epoch{ep}.bnn';er=d/'EXPORT-REPORT.json';q=export(patched/'nnue_export.py',out,epochs_new[ep][0],bn,er,d/'EXPORT.log')
 if ep==base[seed]['matched_epoch']:ctl=R/base[seed]['bnn'];assert sha(ctl)==base[seed]['bnn_sha256'];ctl_sha=sha(ctl);ctl_local=False
 else:
  ctl=d/f'RESEARCH-ONLY-E058-seed{seed}-uniform-control-epoch{ep}.bnn';bdir=R/f'seed{seed}-arm20000/trainer';bq=base[seed]['epochs'][str(ep)];assert sha(bdir/bq['file'])==bq['sha256']
  export(orig/'nnue_export.py',bdir,bq['file'],ctl,d/'CONTROL-EXPORT-REPORT.json',d/'CONTROL-EXPORT.log');ctl_sha=sha(ctl);ctl_local=True
 result=dict(seed=seed,actual_steps=ck['step'],matched_epoch=ep,matched_steps=ep*steps,matched_visits=ep*steps*batch,checkpoint_sha256=sha(out/'checkpoint.pt'),matched_checkpoint_sha256=epochs_new[ep][1],candidate_bnn=str(bn.relative_to(root)),candidate_bnn_sha256=sha(bn),control_bnn=str(ctl),control_bnn_sha256=ctl_sha,control_reexported=ctl_local,q3_max_cp=q['fidelity_export_grid']['max_abs_cp'],engine_parity=q['engine_cross_check'],train_wall_s=time.monotonic()-t)
 atomic(d/'RESULT.json',js(result));print('E058 ACTUAL BNN',seed,result['matched_steps'],result['candidate_bnn_sha256'],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2)as x:results=list(x.map(run,(79,83)))
atomic(root/'RESULT.json',js(dict(status='RESEARCH_ONLY_E058_BNNS_EXPORTED',source_gate_sha256=sha(gf),plan_sha256=sha(root/'PLAN.json'),results=results,production_gate_approved=False,champion_approved=False)));print('E058 complete',flush=True)
