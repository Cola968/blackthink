"""E065: owner #8074294227 active *different* inputs and zero-output neutral A3 start.
Exactly matched E062 controls. Fresh isolated E050 pack only. No protected tests,
no old production data, no GPU, no Champion. No matches until export effect gate.
"""
from pathlib import Path
import sys,hashlib,json,subprocess,struct,torch,os,time,concurrent.futures,shutil
import numpy as np
P=Path(__file__).resolve().parent; V=P.parent; B=V.parents[1]; F=V.parent/'fresh-pilot'; T=V/'tools'; C=V/'real-pilot'
sys.path.insert(0,str(T));import nnue_train as nt,nnue_export as ex,nnue_pack as pk
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
def js(p,x):
 t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n');os.replace(t,p)
torch.set_num_threads(2)
gf=F/'FRESH-RESEARCH-GATE.json';assert sha(gf)=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4'
g=json.load(gf.open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS' and g['isolated_research_training_authorized'] and g['owner_authorization']=='#8073358449' and len(g['unknown_historical_overlap'])==4
assert not any(g[k] for k in ('v10_research_gate_passed','production_gate_approved','champion_approved','global_historical_clearance'))
assert g['known_exclusion_hits']==g['prior_exclusion_hits']==g['train_dev_game_and_canonical_overlap']==g['fresh_test_suffix_overlap']==0
for f,k in [('FRESH-CONTRACT.json','source_contract_sha256'),('DATA-REPORT.json','data_report_sha256'),('MATCHED-ROWS.jsonl','matched_sha256'),('OPENINGS-PLAN.json','opening_plan_sha256')]:assert sha(F/f)==g[k]
pack=F/g['packs']['20000']['directory'];assert sha(pack/'manifest.json')=='c83e5df96b5418b421e5dfb499f5238ba859e5ec4ee328459f595d072e583234'
assert pk.verify_pack(pack)['rows']==g['matched_rows']=={'train':3012,'validation':499}
m=json.load((V/'SOURCE-MANIFEST.json').open());assert m['commit']=='bd20510898f79f3e14fa7063b28bc2f1e5420fd4'
for p,v in m['files'].items():
 if not v.get('error'):assert sha(V/p)==v['sha256']
engine=V/'blackthink-wide-v3';assert sha(engine)=='ff341b49ecd0dc217660427c080728639f8fb0492476b67ce81de584886eb838'
ctrl=json.load((C/'RESULT.json').open());assert sha(C/'RESULT.json')=='c9f5baebc10e1c12b5b1b120ceff53c7329936f7c233de27be7efb0f8c4f95a4' and ctrl['matched_epoch']==16
control={}
for r in ctrl['results']:
 f=C/'RESEARCH-ONLY-E062-runs'/r['bnn'];assert sha(f)==r['bnn_sha256'] and r['step']==368;control[r['seed'],r['width']]=r
original=C/'A3-INIT-EXACT.bnn';assert sha(original)=='1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9'
q=ex.read_btnn(original);assert (q.arch,q.hidden,q.scheme)==(3,512,1)
train=torch.from_numpy(nt.load_split(pack,'train'));val=torch.from_numpy(nt.load_split(pack,'validation'));vd=nt.decode(val,3,1)
fens=C/'NEW-DEVVAL-Q3-FENS.txt';fs=fens.read_text().splitlines();assert len(fs)==16
def state(q):
 return {k:torch.from_numpy(a.astype(np.float64)/s).float() for k,a,s in [('ft.weight',q.w0,ex.QA),('b0',q.b0,ex.QA),('w1',q.w1,ex.QB),('b1',q.b1,ex.QA*ex.QA*ex.QB)]}
def model_from(s,H):
 net=nt.BTNet(H,79,qat=True,arch=3,scheme=1);net.load_state_dict(s);return net
def extra_mask(H):
 mask=torch.zeros((8,2*H),dtype=torch.bool);mask[:,512:H]=True;mask[:,H+512:]=True;return mask
def stats(v):
 v=v.detach().double().flatten();return dict(nonzero=int((v!=0).sum()),count=v.numel(),max_abs=float(v.abs().max()),rms=float(v.square().mean().sqrt()),median_abs=float(v.abs().median()))
def diagnose(s,initial,H,seed):
 net=model_from(s,H);w0,b0,w1,b1=net.grid_params();mask=extra_mask(H)
 with torch.no_grad():
  a=torch.clamp(torch.nn.functional.embedding_bag(vd['f_stm'],w0,None,mode='sum',padding_idx=net.pad)+b0,0,1).square()[:,512:]
  b=torch.clamp(torch.nn.functional.embedding_bag(vd['f_nstm'],w0,None,mode='sum',padding_idx=net.pad)+b0,0,1).square()[:,512:]
  act=torch.cat((a,b),dim=0);act_stats=dict(channels=H-512,positions=499,positive_fraction=float((act>0).float().mean()),saturated_fraction=float((act==1).float().mean()),mean_channel_position_std=float(act.std(dim=0).mean()),min_channel_position_std=float(act.std(dim=0).min()),distinct_activation_columns=int(torch.unique(act.T,dim=0).shape[0]))
  dft=s['ft.weight'][:,512:]-initial['ft.weight'][:,512:];db=s['b0'][512:]-initial['b0'][512:];dw=s['w1'][mask]-initial['w1'][mask]
  qn=ex.quantise(s,scheme=1,arch=3);full=ex.quantised_cp_batch(qn,vd);zw=qn.w1.copy();zw[:,512:H]=0;zw[:,H+512:]=0
  z=ex.QNet(qn.w0[:qn.nf],qn.b0,zw,qn.b1,scheme=1,arch=3);without=ex.quantised_cp_batch(z,vd)
  contribution=full-without;floatpart=(a*net.w1[vd['bucket'],512:H]).sum(1)+(b*net.w1[vd['bucket'],H+512:]).sum(1) # grid activation + float w1, not full plain float output
  integer_w=qn.w1[mask.numpy()];out_stats=dict(nonzero=int(np.count_nonzero(integer_w)),max_abs=int(np.abs(integer_w).max()),cp_effect_changed=int((contribution!=0).sum()),cp_effect_abs_ge_1=int((contribution.abs()>=1).sum()),cp_effect_abs_ge_5=int((contribution.abs()>=5).sum()),cp_effect_mae=float(contribution.double().abs().mean()),cp_effect_max=int(contribution.abs().max()),off_grid_output_cp_estimate=stats(floatpart*ex.SCALE),full_val_loss=float(nt.loss_of(net,vd,0)))
  initialq=ex.quantise(initial,scheme=1,arch=3)
  intftchange=int(np.count_nonzero(qn.w0[:,512:]!=initialq.w0[:,512:]));intbchange=int(np.count_nonzero(qn.b0[512:]!=initialq.b0[512:]))
 gen=torch.Generator().manual_seed(seed*1000003);ix=torch.randperm(len(train),generator=gen)[:128];batch=nt.decode(train[ix],3,1)
 net.zero_grad(set_to_none=True);loss=nt.loss_of(net,batch,0);loss.backward()
 grad=dict(w1_new=stats(net.w1.grad[mask]),ft_new=stats(net.ft.weight.grad[:,512:]),bias_new=stats(net.b0.grad[512:]),first_frozen_batch_loss=float(loss))
 return dict(activation=act_stats,gradient=grad,float_delta=dict(w1_new=stats(dw),ft_new=stats(dft),bias_new=stats(db)),quantisation=dict(w1=out_stats,ft_changed=intftchange,bias_changed=intbchange))
initial={};plans={}
for H in (768,1024):
 # Independent deterministic channel-specific input columns & biases. Nested widths share first 256 channels.
 rng=np.random.default_rng(202612251917)
 pair_ft=rng.integers(-4,5,(512,q.nf),dtype=np.int16).T[:,:H-512]
 pair_bias=rng.integers(80,177,(512,),dtype=np.int16)[:H-512]
 ft=np.zeros((q.nf,H),np.int64);ft[:,:512]=q.w0[:q.nf];ft[:,512:]=pair_ft
 b0=np.zeros(H,np.int64);b0[:512]=q.b0;b0[512:]=pair_bias
 w1=np.zeros((8,2*H),np.int64);w1[:,:512]=q.w1[:,:512];w1[:,H:H+512]=q.w1[:,512:]
 nq=ex.QNet(ft,b0,w1,q.b1.copy(),q.provenance,scheme=1,arch=3);nq.check_bounds()
 assert np.array_equal(nq.w0[:,:512],q.w0) and np.array_equal(nq.b0[:512],q.b0) and np.all(nq.w1[:,512:H]==0) and np.all(nq.w1[:,H+512:]==0) and np.array_equal(nq.w1[:,H:H+512],q.w1[:,512:])
 assert np.unique(ft[:,512:].T,axis=0).shape[0]==H-512
 full=ex.quantised_cp_batch(nq,vd);base=ex.quantised_cp_batch(q,vd);assert torch.equal(full,base) # exact function all positions by zero weights; demonstrate full devval and engines
 f=P/f'ACTIVE-NEUTRAL-H{H}.bnn';ex.write_btnn(nq,f);nq=ex.read_btnn(f);assert all(ex.ref_cp_fen(nq,x)==ex.ref_cp_fen(q,x)==ex.engine_eval(engine,f,x)for x in fs)
 s=state(nq);rt=ex.quantise(s,scheme=1,arch=3);rt.provenance=q.provenance;roundp=P/f'ROUNDTRIP-H{H}.bnn';ex.write_btnn(rt,roundp);assert sha(roundp)==sha(f)
 cp=P/f'ACTIVE-NEUTRAL-H{H}.pt';torch.save({'model':s,'config':{'hidden':H,'arch':'BT-A3','qat':True,'residual':False,'bucket_scheme':1,'fresh_optimizer':True,'source_bnn_sha256':sha(original),'research_only_active_neutral':True}},cp)
 initial[H]=s
 d={str(seed):diagnose(s,s,H,seed)for seed in (79,83)}
 for z in d.values():
  assert z['activation']['distinct_activation_columns']==H-512 and z['activation']['positive_fraction']>.95 and z['gradient']['w1_new']['nonzero']>0 and z['gradient']['ft_new']['nonzero']==0 and z['gradient']['bias_new']['nonzero']==0 and z['quantisation']['w1']['nonzero']==0
 plans[str(H)]=dict(neutral_bnn_sha256=sha(f),neutral_checkpoint_sha256=sha(cp),exact_all_position_function_by_zero_output=True,full_devval_integer_parity=499,engine_parity=16,initial_diagnostics=d)
 print('ACTUAL NEUTRAL ACTIVE DISTINCT',H,d['79']['activation'],d['79']['gradient']['w1_new'],flush=True)
plan=dict(scope='E065 isolated fresh research: active diverse input init only vs E062 uniform-zero inputs, H768/H1024, plus existing H512 per seed as secondary. No old data or official claim.',owner='#8074294227',owner_fresh_gate=g['owner_authorization'],gate_sha=sha(gf),pack_sha=sha(pack/'manifest.json'),source_commit=m['commit'],engine=sha(engine),control_sha=sha(C/'RESULT.json'),widths=[768,1024],seeds=[79,83],batch=128,epochs=16,lr=5e-5,lr_final_ratio=.1,wdl_lambda=0,qat=True,expected_step=368,exposures=47104,milestones=[4,8,12,16],initial=plans,export_effect_gate='Both seeds at same H: Q3+16/16 engine parity, nonzero new integer w1, >=50/499 held-out fresh dev positions with changed integer eval when zeroing only new output weights, mean absolute contribution >=1cp. No match until gate; first separately pre-register independent panel if passed.',unknown_historical_overlap=g['unknown_historical_overlap'],production_gate_approved=False,champion_approved=False)
js(P/'PLAN.json',plan)
root=P/'RESEARCH-ONLY-E065-runs';root.mkdir(exist_ok=False)
arms=[(seed,H)for seed in (79,83)for H in (768,1024)]
def train_one(arm,ep):
 seed,H=arm;d=root/f'seed{seed}-H{H}';d.mkdir(exist_ok=True);out=d/'trainer'
 cmd=[sys.executable,str(T/'nnue_train.py'),'--pack',str(pack),'--out',str(out),'--arch','3','--bucket-scheme','1','--hidden',str(H),'--epochs','16','--batch','128','--lr','5e-5','--lr-final-ratio','.1','--wdl-lambda','0','--seed',str(seed),'--device','cpu','--threads','4','--qat','--init-checkpoint',str(P/f'ACTIVE-NEUTRAL-H{H}.pt'),'--checkpoint-every','23','--log-every','23','--stop-after-steps',str(ep*23)]
 start=time.monotonic()
 with (d/f'TRAIN-epoch{ep}.log').open('wb')as f:
  proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT);js(d/'PID.json',{'pid':proc.pid,'epoch':ep,'cmd':cmd});print('ACTUAL CPU TRAIN START',seed,H,ep,proc.pid,flush=True);code=proc.wait()
 assert code==0,(seed,H,ep,code)
 cp=out/'checkpoint.pt';ck=torch.load(cp,map_location='cpu',weights_only=True);assert ck['step']==ep*23 and 'optimizer'in ck
 cfg=json.load((out/'config.json').open());assert cfg==ck['config'] and cfg['hidden']==H and cfg['arch']=='BT-A3' and cfg['seed']==seed and cfg['pack_manifest_sha256']==sha(pack/'manifest.json') and cfg['lambda']==0 and cfg['device_type']=='cpu'
 # Apart from initialization hash/widen_init, require same actual recipe config from E062 control.
 cc=json.load((C/'RESEARCH-ONLY-E062-runs'/f'seed{seed}-H{H}'/'trainer/config.json').open())
 assert {k:v for k,v in cfg.items()if k not in ('init_checkpoint_sha256','widen_init')}=={k:v for k,v in cc.items()if k not in ('init_checkpoint_sha256','widen_init')}
 snap=out/f'epoch-{ep}.pt';os.link(cp,snap);assert sha(snap)==sha(cp)
 valx=[x['val_loss']for x in map(json.loads,(out/'metrics.jsonl').open())if x.get('step')==ep*23 and 'val_loss'in x];assert len(valx)==1
 rec=dict(seed=seed,width=H,epoch=ep,step=ck['step'],visits=ck['step']*128,val_loss=valx[0],checkpoint_sha256=sha(snap),wall_s=time.monotonic()-start,exit=code)
 js(d/f'RECEIPT-epoch{ep}.json',rec);print('ACTUAL CPU TRAIN DONE',seed,H,ep,valx[0],flush=True);return rec
milestones={}
for ep in plan['milestones']:
 with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool: results=list(pool.map(lambda arm:train_one(arm,ep),arms))
 # Diagnostic only after both child trainers stopped to cap CPU and memory. Compare old E062 control exact same epoch checkpoint.
 for rec in results:
  seed,H=rec['seed'],rec['width'];d=root/f'seed{seed}-H{H}';out=d/'trainer'
  ck=torch.load(out/f'epoch-{ep}.pt',map_location='cpu',weights_only=True);rec['active_diagnostic']=diagnose(ck['model'],initial[H],H,seed)
  ccpath=C/'RESEARCH-ONLY-E062-runs'/f'seed{seed}-H{H}'/'trainer'/f'epoch-{ep}.pt';cc=torch.load(ccpath,map_location='cpu',weights_only=True);assert cc['step']==ck['step']
  ci=nt.widen_a3_state(state(q),H);rec['uniform_control_diagnostic']=diagnose(cc['model'],ci,H,seed);rec['control_checkpoint_sha256']=sha(ccpath)
  js(d/f'DIAGNOSTIC-epoch{ep}.json',rec)
  print('CHANNEL DIAG',seed,H,ep,'active integer new w1',rec['active_diagnostic']['quantisation']['w1']['nonzero'],'active cp affected',rec['active_diagnostic']['quantisation']['w1']['cp_effect_changed'],'uniform',rec['uniform_control_diagnostic']['quantisation']['w1']['nonzero'],flush=True)
 milestones[ep]=results;js(P/'MILESTONES.json',milestones)
# 16 epochs fixed, no posthoc selection
r=[]
for rec in milestones[16]:
 seed,H=rec['seed'],rec['width'];d=root/f'seed{seed}-H{H}';out=d/'trainer';bn=d/f'RESEARCH-ONLY-E065-A3-H{H}-seed{seed}-epoch16.bnn';er=d/'EXPORT.json'
 with (d/'EXPORT.log').open('wb')as f:res=subprocess.run([sys.executable,str(T/'nnue_export.py'),'--run',str(out),'--pack',str(pack),'--out',str(bn),'--report',str(er),'--engine',str(engine),'--check-fens',str(fens),'--checkpoint','epoch-16.pt'],stdout=f,stderr=subprocess.STDOUT)
 assert res.returncode==0,(seed,H,res.returncode)
 z=json.load(er.open());header=struct.unpack_from('<4sIIIIIIIiiiIQ',bn.read_bytes(),0);assert header[1:4]==(3,3,3) and header[5]==H and z['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and z['engine_cross_check']=={'positions':16,'mismatches':0}
 new=ex.read_btnn(bn);controlnet=ex.read_btnn(C/'RESEARCH-ONLY-E062-runs'/control[seed,H]['bnn']);basenet=ex.read_btnn(C/'RESEARCH-ONLY-E062-runs'/control[seed,512]['bnn'])
 a=ex.quantised_cp_batch(new,vd);c=ex.quantised_cp_batch(controlnet,vd);b=ex.quantised_cp_batch(basenet,vd)
 w=rec['active_diagnostic']['quantisation']['w1'];gate=w['nonzero']>0 and w['cp_effect_changed']>=50 and w['cp_effect_mae']>=1
 rec.update(bnn=str(bn.relative_to(root)),bnn_sha256=sha(bn),q3_max_cp=z['fidelity_export_grid']['max_abs_cp'],engine_parity=z['engine_cross_check'],integer_val_mse=z['integer_val_score_mse'],plain_float_val_mse=z['plain_float_val_score_mse'],control_integer_val_mse=json.load((C/'RESEARCH-ONLY-E062-runs'/f'seed{seed}-H{H}'/'EXPORT.json').open())['integer_val_score_mse'],active_vs_uniform_cp=stats(a-c),active_vs_H512_cp=stats(a-b),individual_effect_gate=gate)
 js(d/'MATCHED-RESULT.json',rec);r.append(rec);print('ACTUAL E065 EXPORT',seed,H,rec['bnn_sha256'],'effect',w,'gate',gate,flush=True)
width_gate={str(H):all(x['individual_effect_gate']for x in r if x['width']==H)for H in (768,1024)}
js(P/'RESULT.json',dict(status='FRESH_ONLY_ACTIVE_INPUTS_TRAINED_EXPORTED',plan_sha256=sha(P/'PLAN.json'),matched_epoch=16,results=r,width_effect_gate=width_gate,match_allowed_widths=[int(H)for H,v in width_gate.items()if v],production_gate_approved=False,champion_approved=False,official_rating_claim=False,unknown_historical_overlap=g['unknown_historical_overlap']))
