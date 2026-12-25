"""E051 budget-only follow-up on owner-authorized fresh E050 gate; no old data. Never accepts V10/E045/normbig.
No production or Champion approval. Local artifacts only, exact matched checkpoint exposure.
"""
from pathlib import Path
import hashlib,json,sys,os,time,subprocess,concurrent.futures,shutil,torch
P=Path(__file__).resolve().parent;B=P.parents[1];TOOLS=B/'gen17-pipeline-audit-20261225/tools'
sys.path[:0]=[str(TOOLS),str(B/'gen17-v10-prep-20261225'),str(B/'gen17-gpu-prep')]
import gen17_warmtrain_v10 as v10,nnue_pack as pk
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'))+'\n'
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
assert len(sys.argv)==2 and len(sys.argv[1])==64,'actual fresh gate pin required'
gf=P/'FRESH-RESEARCH-GATE.json';assert sha(gf)==sys.argv[1]
g=json.load(gf.open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS' and g['fresh_only']is True and g['isolated_research_training_authorized']is True and g['owner_authorization']=='#8073358449'and g['run_id']=='DOT-E050-FRESH-20261225T1824Z'
assert g['v10_research_gate_passed']is False and g['production_gate_approved']is False and g['champion_approved']is False and g['global_historical_clearance']is False and len(g['unknown_historical_overlap'])==4
assert sha(P/'FRESH-CONTRACT.json')==g['source_contract_sha256'] and sha(P/'DATA-REPORT.json')==g['data_report_sha256'] and sha(P/'MATCHED-ROWS.jsonl')==g['matched_sha256']and sha(P/'OPENINGS-PLAN.json')==g['opening_plan_sha256']
assert g['known_exclusion_hits']==g['prior_exclusion_hits']==g['train_dev_game_and_canonical_overlap']==g['fresh_test_suffix_overlap']==0
for f,h in v10.SOURCE.items():assert sha(TOOLS/f)==h
for arm in ('2500','20000'):
 q=g['packs'][arm];d=P/q['directory'];assert d.name==f'RESEARCH-ONLY-E050-pack-{arm}' and sha(d/'manifest.json')==q['manifest_sha256']
 m=json.load((d/'manifest.json').open());assert m['isolated_fresh_E050']is True and m['research_only']is True and m['teacher_nodes']==int(arm) and not m['production_gate_approved'] and not m['champion_approved'] and m['ordered_ids']==q['ordered_ids']and m['wdl_lambda']==0
 assert pk.verify_pack(d)['rows']==g['matched_rows']
assert g['packs']['2500']['ordered_ids']==g['packs']['20000']['ordered_ids']
# Exact own Gen13 byte-grid warmstart, fresh AdamW both arms. Never import project optimizer state.
net=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert sha(net)==v10.N13
init=P.parent/'true20k-pilot-preflight/warmstart-check/start.pt';assert sha(init)=='864a4da005f1c06396519f22e6cbaa62f48cb6e0744cc6c6ab987c6ebc23893a'
assert sha(init.parent/'start-roundtrip.bnn')==sha(net)
initial=torch.load(init,map_location='cpu',weights_only=True);assert 'optimizer'not in initial and initial['config']['arch']=='BT-A2'and initial['config']['source_bnn_sha256']==v10.N13 and initial['config']['fresh_optimizer'] is True
engine=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink';assert sha(engine)=='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b'
# Predeclared identical schedule for both arms, two seeds. Pair common exact epoch if early-stop differs.
previous=json.load((P/'WEIGHT-DIFF.json').open());assert previous['integer_weight_change_confirmed'] and all(all(x['changed_int_weights'][k]['changed']==0 for k in ('w0','b0','w1'))for x in previous['models']);batch=128;epochs=16;lr=3e-5;steps=g['matched_rows']['train']//batch;assert steps>=16
root=P/'RESEARCH-ONLY-E051-runs';assert not root.exists();root.mkdir()
plan=dict(status='FRESH_RESEARCH_ONLY_BUDGET_FOLLOWUP_PLAN',prior_weight_audit_sha256=sha(P/'WEIGHT-DIFF.json'),gate_sha256=sha(gf),run_id='DOT-E051-GRID-20261225',initial_gen13_bnn_sha256=sha(net),initial_pt_sha256=sha(init),batch=batch,epochs=epochs,steps_per_epoch=steps,planned_steps=steps*epochs,planned_visits=steps*epochs*batch,lr=lr,lr_final_ratio=.1,wdl_lambda=0,threads_per_process=4,seeds=[79,83],arms=[2500,20000],matched_rule='Common latest exact epoch checkpoint per seed, never compare unequal exposures; early stop2 applies same recipe, use only common epoch; no selecting by external matches.',owner_authorization=g['owner_authorization'],isolated_fresh_only=True,production_gate_approved=False,champion_approved=False)
atomic(root/'PLAN.json',js(plan))
# Only fresh synthetic-independent test contract; Q3 validation is on own new devval. Engine parity uses 16 own *new* devval positions, not protected tests.
rows=[q for q in map(json.loads,(P/'MATCHED-ROWS.jsonl').open())if q['split']=='validation']
assert len(rows)==g['matched_rows']['validation'] and len(rows)>=256
check=rows[:16];fens=root/'NEW-DEVVAL-Q3-FENS.txt';atomic(fens,''.join(q['true_fen']+'\n'for q in check))
def run(seed,arm):
 d=root/f'seed{seed}-arm{arm}';d.mkdir();out=d/'trainer';pack=P/g['packs'][str(arm)]['directory']
 cmd=[sys.executable,str(TOOLS/'nnue_train.py'),'--pack',str(pack),'--out',str(out),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs',str(epochs),'--batch',str(batch),'--lr',str(lr),'--lr-final-ratio','.1','--wdl-lambda','0','--seed',str(seed),'--device','cpu','--threads','4','--qat','--init-checkpoint',str(init),'--save-best','--save-every-epoch','--checkpoint-every',str(steps),'--log-every',str(max(1,steps//2)),'--early-stop-patience','2']
 t=time.monotonic();atomic(d/'RUN.json',js(dict(run_id=f'E051-seed{seed}-{arm}',gate_sha256=sha(gf),cmd=cmd,status='running',research_only=True)))
 with (d/'TRAIN.log').open('wb')as f:
  proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT);atomic(d/'PID.json',js({'pid':proc.pid,'run_id':f'E051-seed{seed}-{arm}'}));print('ACTUAL CPU TRAIN START',seed,arm,proc.pid,flush=True);code=proc.wait()
 assert code==0,(seed,arm,code)
 ck=torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True);assert int(ck['step'])>0 and 'optimizer'in ck
 config=json.load((out/'config.json').open());assert ck['config']==config and config['pack_manifest_sha256']==sha(pack/'manifest.json')and config['device_type']=='cpu'and config['lambda']==0 and config['hidden']==512
 es={}
 for f in sorted(out.glob('epoch-*.pt')):
  z=torch.load(f,map_location='cpu',weights_only=True);ep=int(f.stem.split('-')[1]);assert z['step']==ep*steps;es[ep]=dict(file=f.name,step=z['step'],sha256=sha(f))
 assert es
 r=dict(seed=seed,arm=arm,actual_last_step=ck['step'],checkpoint_sha256=sha(out/'checkpoint.pt'),epochs=es,wall_s=time.monotonic()-t,exit=code,config_sha256=sha(out/'config.json'))
 atomic(d/'TRAIN-RECEIPT.json',js(r));print('ACTUAL CPU TRAIN DONE',seed,arm,r['actual_last_step'],r['wall_s'],flush=True);return r
results=[]
for seed in (79,83):
 # Both matched arms on same machine, 4 threads each, not wall-clock Elo. Actual durations recorded.
 with concurrent.futures.ThreadPoolExecutor(max_workers=2)as ex:arms=list(ex.map(lambda arm:run(seed,arm),(2500,20000)))
 common=sorted(set(arms[0]['epochs'])&set(arms[1]['epochs']));assert common
 ep=common[-1]
 for rec in arms:
  arm=rec['arm'];d=root/f'seed{seed}-arm{arm}';out=d/'trainer';pack=P/g['packs'][str(arm)]['directory'];bn=d/f'RESEARCH-ONLY-E051-seed{seed}-arm{arm}-epoch{ep}.bnn';er=d/'EXPORT-REPORT.json'
  with (d/'EXPORT.log').open('wb')as f:r=subprocess.run([sys.executable,str(TOOLS/'nnue_export.py'),'--run',str(out),'--pack',str(pack),'--out',str(bn),'--report',str(er),'--engine',str(engine),'--check-fens',str(fens),'--checkpoint',rec['epochs'][ep]['file']],stdout=f,stderr=subprocess.STDOUT)
  assert r.returncode==0
  z=json.load(er.open());assert z['trained_steps']==ep*steps and z['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and z['engine_cross_check']=={'positions':16,'mismatches':0}
  rec.update(matched_epoch=ep,matched_steps=ep*steps,matched_visits=ep*steps*batch,matched_checkpoint_sha256=rec['epochs'][ep]['sha256'],bnn=str(bn.relative_to(root)),bnn_sha256=sha(bn),bnn_differs_from_gen13=sha(bn)!=sha(net),q3_max_cp=z['fidelity_export_grid']['max_abs_cp'],engine_parity=z['engine_cross_check'])
  atomic(d/'MATCHED-RESULT.json',js(rec));results.append(rec);print('REAL RESEARCH BNN',seed,arm,rec['matched_steps'],rec['bnn_sha256'],rec['bnn_differs_from_gen13'],flush=True)
r=dict(status='RESEARCH_ONLY_FRESH_E051_BNNS_EXPORTED',source_run_id=g['run_id'],run_id='DOT-E051-GRID-20261225',owner_authorization=g['owner_authorization'],gate_sha256=sha(gf),plan_sha256=sha(root/'PLAN.json'),fresh_only=True,production_gate_approved=False,champion_approved=False,official_rating_claim=False,unknown_historical_overlap=g['unknown_historical_overlap'],results=results)
atomic(root/'RESULT.json',js(r));print('E051 TRAIN COMPLETE',len(results),flush=True)
