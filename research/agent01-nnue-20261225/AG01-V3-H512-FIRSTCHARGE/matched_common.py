"""E094 training preconditions; consumes actual independent matched-pack receipt, no approvals generated."""
from pathlib import Path
import hashlib,json,os,math
from night_plan import sha,need,GEN13,INIT,TRAINER,ENGINE,SEEDS
from run_night_train import check_live
PACKER='26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553';EXPORTER='67a866f29b597d46b31ee6644d28d1d4f9406b7d2a793845b2fd868f9927dde0'
ARM_ORDER=((79,20000),(79,40000),(83,20000),(83,40000));CHECKPOINT_CAP=40*2**20;EXPORT_CAP=7*2**20;BASE_RESERVE=1207959552;IDLE_FLOOR=3*2**30//2;CUSHION=16*2**20
RUN='AG05-V3-FULL-MATCHED-20K40K-20261225'
RECIPE={'hidden':512,'arch':2,'bucket_scheme':1,'qat':True,'wdl_lambda':0,'lr':3e-5,'lr_final_ratio':.1,'weight_decay':0,'optimizer':'AdamW fresh moments in both seeds','warmup_steps':0,'lr_plateau_patience':0,'early_stop_patience':0,'trainer_sha256':TRAINER,'init_checkpoint_sha256':INIT,'engine_sha256':ENGINE}
def read(p):return json.loads(Path(p).read_text())
def readj(p):return [json.loads(x)for x in Path(p).open()]
def h(b):return hashlib.sha256(b).hexdigest()
def required_start(remaining):
 need(type(remaining)is int and 1<=remaining<=4,'remaining arm count')
 return IDLE_FLOOR+BASE_RESERVE+(remaining-1)*(CHECKPOINT_CAP+EXPORT_CAP)+3*CHECKPOINT_CAP+EXPORT_CAP+65536+CUSHION

def verify_pair_bytes(packs,manifests,pair,P):
 seen=set();games={};result={}
 for split in ('train','validation'):
  rows=[r for r in pair if r['split']==split];need([r['id']for r in rows]==P[split],'paired row order mismatch');a=[]
  for arm in (20000,40000):
   m=manifests[arm];need(m['rows'][split]==len(rows),'paired row count');f=[z for z in m['files']if z['split']==split];need(len(f)==1 and f[0]['file']==split+'-000.btd' and f[0]['rows']==len(rows),'exact single shard');q=Path(packs[arm])/f[0]['file'];need(q.is_file()and not q.is_symlink() and sha(q)==f[0]['sha256'],'paired shard hash mismatch');b=q.read_bytes();need(len(b)==32*len(rows),'paired shard byte count');a.append(b)
  for i,r in enumerate(rows):
   x,y=(b[32*i:32*i+32] for b in a);need(h(x)==r['record20_sha256'] and h(y)==r['record40_sha256'] and x[:24]==y[:24] and x[26:]==y[26:] and x[26]==255,'non-label bytes or WDL changed');need(r['game_index']==int.from_bytes(x[28:32],'little'),'game index mismatch');need(r['id'] not in seen and games.setdefault(r['game_id'],split)==split,'duplicate ID or game leak');seen.add(r['id'])
  result[split]=len(rows)
 need(len(seen)==len(pair)and set(result)=={'train','validation'},'extra pair rows');return result

def verify_inputs(bundle,original_plan,old_gate,label_gate,devref_gate,refdata,receipt,admission):
 b=Path(bundle);p=b/'MATCHED-CONTROL-PLAN.json';r=b/'REPORT.json';pairp=b/'PAIRED-ORDER.jsonl';P=read(p);R=read(r);V=read(receipt);A=read(admission);O=read(original_plan);G=read(old_gate);L=read(label_gate);D=read(devref_gate)
 need(R['run']==RUN and R['status']=='FULL40K_MATCHED_PACK_REVIEW_PENDING' and R['training_authorized']is False and R['champion_approved']is False and R['production_approved']is False and R['global_historical_clearance']is False,'matched label gate blocked')
 need(V.get('independent_replay')is True and all(V.get(k)==v for k,v in R.items()),'actual independent matched verification receipt differs')
 for rel in ('REPORT.json','MATCHED-CONTROL-PLAN.json','PAIRED-ORDER.jsonl','LABELS40.jsonl','pack20000/manifest.json','pack40000/manifest.json','pack20000/train-000.btd','pack20000/validation-000.btd','pack40000/train-000.btd','pack40000/validation-000.btd'):
  need(sha(b/rel)==V['full40k_artifact_hashes'][rel],'independent actual artifact hash mismatch '+rel)
 need(P['schema']=='AG05_FULL40K_MATCHED_CONTROL_PLAN_V1' and P['training_authorized']is False and P['old_control_reuse_authorized']is False and R['old_control_reuse_authorized']is False and P['comparison_gate_count_pass']is True and P['recipe']==RECIPE,'recipe/gate mismatch')
 need(sha(p)==R['control_plan_sha256'] and sha(pairp)==P['ordered_pair_sha256']==R['paired_order_sha256'] and sha(original_plan)==P['old_plan_sha256']==R['pins']['original_plan_sha256'],'matched plan hash mismatch')
 need(sha(old_gate)==R['pins']['admitted_gate_sha256'] and O['gate_sha256']==sha(old_gate) and G['research_training_authorized']is True and sha(label_gate)==G['label_gate_sha256']==R['pins']['label_verify_sha256'] and sha(devref_gate)==G['new_dev_reference_receipt_sha256']==R['pins']['devref_verify_sha256'] and D['independent_replay']is True and sha(refdata)==D['data_sha256']==R['pins']['fixed_reference_sha256'],'historical admitted source/labels/ref mismatch')
 need(P['batch']==128 and P['epochs']==8 and P['seeds']==list(SEEDS) and P['train_count']>=10112 and P['dev_count']>=2500 and P['train_count']==len(P['train'])==R['matched_train'] and P['dev_count']==len(P['validation'])==R['matched_dev'] and P['train_count']%128==0 and P['steps']==P['train_count']//128*8 and P['exposures']==P['steps']*128,'matched compute/count mismatch')
 for sp,k in (('train','full'),('validation','common_dev')):
  order=O[k]['ordered_ids'];chosen=set(P[sp]);need(len(chosen)==len(P[sp]) and [i for i in order if i in chosen]==P[sp],'matched order not subsequence of original')
 refs=readj(refdata);need(len(refs)==D['rows']==R['fixed_reference_rows']==716 and len({z['game_id']for z in refs})==716 and sorted(z['id']for z in refs)==P['fixed_reference_ids'] and set(P['fixed_reference_ids']).issubset(P['validation']),'fixed 716 dev reference lost')
 packs={arm:b/f'pack{arm}' for arm in (20000,40000)};man={arm:read(q/'manifest.json')for arm,q in packs.items()}
 for arm,q in packs.items():
  m=man[arm];need(sha(q/'manifest.json')==R['pack_manifest_sha256'][str(arm)] and m['teacher_nodes']==arm and m['teacher_gen13_sha256']==GEN13 and m['source_scope']=='V3_NORMAL_MATCHED20K40K' and m['source_run']==RUN and m['plan_sha256']==sha(p) and m['research_only'] is True and m['champion_approved'] is False and m['production_gate_approved'] is False and m['format']=='BTDATA1' and m['record_bytes']==32 and m['dedup']=='network' and m['wdl_lambda']==0,'pack manifest provenance mismatch')
  need({f.name for f in q.glob('*.btd')}=={z['file']for z in m['files']},'extra shard')
 pair=readj(pairp);verify_pair_bytes(packs,man,pair,P)
 expected=dict(schema='BT-E094-MATCHED-H512-ADMISSION-v1',run=RUN,coordinator='Ram Dotman',independent_verify_sha256=sha(receipt),report_sha256=sha(r),control_plan_sha256=sha(p),paired_order_sha256=sha(pairp),pack_manifest_sha256=R['pack_manifest_sha256'],fixed_reference_sha256=sha(refdata),pretrain_code_sha256={k:sha(Path(__file__).with_name(k)) for k in ('matched_common.py','matched_run.py','matched_dev_gate.py')},research_training_authorized=True,production_approved=False,champion_approved=False,global_historical_clearance=False,final_full_checkpoint_only=True,fresh_control_both_seeds=True,budget_eur=0,local_only=True)
 need(A==expected,'separate independent/coordinator training admission missing')
 return P,R,packs,pair,refs
