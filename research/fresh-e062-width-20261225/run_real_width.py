"""E062 fresh-only actual A3 width comparison. No V10/E045/normbig or protected holdout. CPU-only."""
from pathlib import Path
import sys,hashlib,json,subprocess,struct,torch,os,time,concurrent.futures,shutil
import numpy as np
P=Path(__file__).resolve().parent; V=P.parent; B=V.parents[1]; F=V.parent/'fresh-pilot'; T=V/'tools'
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
op=json.load((P/'WIDTH-OPENINGS-PLAN.json').open());assert op['node_pairs']==128 and op['time_pairs']==64 and op['known_overlap']==0 and op['all_suffix_unique']==576 and op['unknown_historical_overlap']==g['unknown_historical_overlap']
for k,h in op['opening_sha256'].items(): assert sha(P/(k+'-openings.jsonl'))==h
source=B/'gen17-recovery/n7a-mirror-seed1.bnn';assert sha(source)=='1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9'
q=ex.read_btnn(source);assert (q.arch,q.hidden,q.scheme)==(3,512,1)
state={k:torch.from_numpy(a.astype(np.float64)/s).float() for k,a,s in [('ft.weight',q.w0,ex.QA),('b0',q.b0,ex.QA),('w1',q.w1,ex.QB),('b1',q.b1,ex.QA*ex.QA*ex.QB)]}
roundq=ex.quantise(state,scheme=1,arch=3);roundq.provenance=q.provenance
roundtrip=P/'A3-INIT-EXACT.bnn';ex.write_btnn(roundq,roundtrip);assert sha(roundtrip)==sha(source), 'exact recovered A3 float grid roundtrip failed'
init=P/'A3-INIT.pt';torch.save({'model':state,'config':{'hidden':512,'arch':'BT-A3','qat':True,'residual':False,'bucket_scheme':1,'fresh_optimizer':True,'source_bnn_sha256':sha(source)}},init)
rows=[r for r in map(json.loads,(F/'MATCHED-ROWS.jsonl').open())if r['split']=='validation'];assert len(rows)==499
fens=P/'NEW-DEVVAL-Q3-FENS.txt';fens.write_text(''.join(r['true_fen']+'\n'for r in rows[:16]));fs=fens.read_text().splitlines();base=[ex.ref_cp_fen(q,f)for f in fs];assert all(ex.engine_eval(engine,source,f)==a for f,a in zip(fs,base))
neutral={}
for H in (512,768,1024):
 s=state if H==512 else nt.widen_a3_state(state,H)
 nq=ex.quantise(s,scheme=1,arch=3);nq.provenance=q.provenance
 nf=P/f'NEUTRAL-A3-H{H}.bnn';ex.write_btnn(nq,nf);nq=ex.read_btnn(nf)
 assert all(ex.ref_cp_fen(nq,f)==a==ex.engine_eval(engine,nf,f)for f,a in zip(fs,base))
 if H>512:
  assert np.all(nq.w1[:,512:H]==0) and np.all(nq.w1[:,H+512:]==0) and np.all(nq.w0[:,512:]==0) and np.all(nq.b0[512:]==128)
 neutral[str(H)]={'sha256':sha(nf),'exact_integer_and_engine_parity':16,'width':H}
js(P/'START-NEUTRAL-RECEIPT.json',dict(source=sha(source),source_not_avg3=True,init_pt=sha(init),neutral=neutral,engine=sha(engine),scope='Fresh research only; actual own recovered N7-A; no Champion'))
print('EXACT OWN A3 GRID + NEUTRAL 3 WIDTHS VERIFIED',neutral,flush=True)
plan=dict(scope='E062 FRESH ONLY A3 width variable; N7-A recovered exact own H512 start, not AVG3; no production',owner=[g['owner_authorization'],'#8073631174'],gate=sha(gf),pack=sha(pack/'manifest.json'),opening_plan=sha(P/'WIDTH-OPENINGS-PLAN.json'),neutral=neutral,source_commit=m['commit'],engine=sha(engine),batch=128,epochs=16,seeds=[79,83],widths=[512,768,1024],lr=5e-5,lr_final_ratio=.1,wdl_lambda=0,qat=True,milestones=[4,8,12,16],planned_steps=368,planned_visits=47104,common_stop='At milestone12 or16 stop only if all six arms val_loss >= value two milestones back (shared epoch); otherwise16. Select last exact common milestone; no match data used.',unknown_historical_overlap=g['unknown_historical_overlap'],production_gate_approved=False,champion_approved=False)
js(P/'WIDTH-PLAN.json',plan)
root=P/'RESEARCH-ONLY-E062-runs';root.mkdir(exist_ok=False)
arms=[(seed,H)for seed in (79,83)for H in (512,768,1024)]
def train(arm,ep):
 seed,H=arm;d=root/f'seed{seed}-H{H}';d.mkdir(exist_ok=True);out=d/'trainer'
 cmd=[sys.executable,str(T/'nnue_train.py'),'--pack',str(pack),'--out',str(out),'--arch','3','--bucket-scheme','1','--hidden',str(H),'--epochs','16','--batch','128','--lr','5e-5','--lr-final-ratio','.1','--wdl-lambda','0','--seed',str(seed),'--device','cpu','--threads','4','--qat','--init-checkpoint',str(init),'--checkpoint-every','23','--log-every','23','--stop-after-steps',str(ep*23)]
 if H>512:cmd+=['--widen-init']
 start=time.monotonic()
 with (d/f'TRAIN-epoch{ep}.log').open('wb')as f:
  proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT);js(d/'PID.json',{'pid':proc.pid,'epoch':ep,'cmd':cmd});print('ACTUAL CPU TRAIN START',seed,H,ep,proc.pid,flush=True);code=proc.wait()
 assert code==0,(seed,H,ep,code)
 cp=out/'checkpoint.pt';ck=torch.load(cp,map_location='cpu',weights_only=True);assert ck['step']==ep*23 and 'optimizer'in ck
 cfg=json.load((out/'config.json').open());assert cfg==ck['config'] and cfg['hidden']==H and cfg['arch']=='BT-A3' and cfg['seed']==seed and cfg['pack_manifest_sha256']==sha(pack/'manifest.json') and cfg['lambda']==0 and cfg['device_type']=='cpu'
 # Preserve each matched actual full checkpoint without duplicating live file; atomic rename by trainer never modifies prior file.
 snap=out/f'epoch-{ep}.pt';os.link(cp,snap);assert sha(snap)==sha(cp)
 val=[x['val_loss']for x in map(json.loads,(out/'metrics.jsonl').open())if x.get('step')==ep*23 and 'val_loss'in x];assert len(val)==1
 rec=dict(seed=seed,width=H,epoch=ep,step=ck['step'],visits=ck['step']*128,val_loss=val[0],checkpoint_sha256=sha(snap),wall_s=time.monotonic()-start,exit=code)
 js(d/f'RECEIPT-epoch{ep}.json',rec);print('ACTUAL CPU TRAIN DONE',seed,H,ep,val[0],flush=True);return rec
milestones={}
for ep in plan['milestones']:
 with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool: results=list(pool.map(lambda arm:train(arm,ep),arms))
 milestones[ep]=results;js(P/'MILESTONES.json',milestones)
 if ep>=12 and all(a['val_loss']>=b['val_loss'] for a,b in zip(results,milestones[ep-8])):break
print('MATCHED COMMON EPOCH',ep,flush=True)
r=[]
for rec in milestones[ep]:
 seed,H=rec['seed'],rec['width'];d=root/f'seed{seed}-H{H}';out=d/'trainer';bn=d/f'RESEARCH-ONLY-E062-A3-H{H}-seed{seed}-epoch{ep}.bnn';er=d/'EXPORT.json'
 with (d/'EXPORT.log').open('wb')as f:res=subprocess.run([sys.executable,str(T/'nnue_export.py'),'--run',str(out),'--pack',str(pack),'--out',str(bn),'--report',str(er),'--engine',str(engine),'--check-fens',str(fens),'--checkpoint',f'epoch-{ep}.pt'],stdout=f,stderr=subprocess.STDOUT)
 assert res.returncode==0,(seed,H,res.returncode)
 z=json.load(er.open());header=struct.unpack_from('<4sIIIIIIIiiiIQ',bn.read_bytes(),0);assert header[1:4]==((2,2,3)if H==512 else(3,3,3)) and header[5]==H and z['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and z['engine_cross_check']=={'positions':16,'mismatches':0}
 new=ex.read_btnn(bn);old=ex.read_btnn(P/f'NEUTRAL-A3-H{H}.bnn');changes={k:int(np.count_nonzero(getattr(new,k)!=getattr(old,k)))for k in ('w0','b0','w1','b1')}
 rec.update(bnn=str(bn.relative_to(root)),bnn_sha256=sha(bn),weight_changes=changes,extra_w1_nonzero=int(np.count_nonzero(new.w1[:,512:H])+np.count_nonzero(new.w1[:,H+512:]))if H>512 else 0,q3_max_cp=z['fidelity_export_grid']['max_abs_cp'],engine_parity=z['engine_cross_check'],header=list(header[1:4]))
 js(d/'MATCHED-RESULT.json',rec);r.append(rec);print('ACTUAL RESEARCH A3 WIDTH BNN',seed,H,ep,rec['bnn_sha256'],changes,flush=True)
js(P/'RESULT.json',dict(status='FRESH_ONLY_WIDTH_BNNS_EXPORTED',plan_sha256=sha(P/'WIDTH-PLAN.json'),matched_epoch=ep,results=r,milestones=milestones,production_gate_approved=False,champion_approved=False,official_rating_claim=False,unknown_historical_overlap=g['unknown_historical_overlap']))
