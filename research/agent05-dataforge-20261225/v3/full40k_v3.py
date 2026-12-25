#!/usr/bin/env python3
"""Full V3 research-cohort own40k label-only, paired controlled 20k/40k packs.
No generation, no 20k re-label, no training or promotion. Existing 716 independently verified 40k dev rows reused.
"""
import argparse,collections,csv,io,json,os,subprocess,sys,time
from pathlib import Path
import label_v3 as l
RUN='AG05-V3-FULL-MATCHED-20K40K-20261225';BATCH=128;NODES=40000;MINTRAIN=10112;MINDEV=2500

def matched_plan(original,valid):
 train=[i for i in original['full']['ordered_ids'] if i in valid];dev=[i for i in original['common_dev']['ordered_ids'] if i in valid];train=train[:len(train)//128*128];steps=len(train)//128*original['full_epochs']
 return dict(train=train,validation=dev,train_count=len(train),dev_count=len(dev),steps=steps,exposures=steps*128,epochs=original['full_epochs'],seeds=original['seeds'],batch=128,original_order_and_membership_unchanged=train==original['full']['ordered_ids'] and dev==original['common_dev']['ordered_ids'],comparison_gate_count_pass=len(train)>=MINTRAIN and len(dev)>=MINDEV)

def precheck(root,admitted,src,compare,gate_sha,lv_path,dv_path,v40_path,plan_sha):
 import chess
 sys.path[:0]=[str(root/'bt-feature-audit/h512-ab-match'),str(root/'gen17-pipeline-audit-20261225/tools')];from opening_keys import digest;import nnue_pack as pk
 for name,d in l.PINS.items():l.need(l.sha(root/name)==d,'pin mismatch '+name)
 gatefile=admitted/'H512-INPUT-GATE.json';l.need(l.sha(gatefile)==gate_sha,'admitted input gate SHA');g=json.loads(gatefile.read_text());lv=json.loads(lv_path.read_text());dv=json.loads(dv_path.read_text());v=json.loads(v40_path.read_text());pfile=admitted/'NIGHT-PLAN.json';l.need(l.sha(pfile)==plan_sha,'original fixed comparator plan SHA');original=json.loads(pfile.read_text())
 l.need(g.get('schema')=='BT-NIGHT-H512-INPUT-v1'and g.get('source_scope')=='V3_NORMAL'and g.get('source_run')==l.SOURCE and g.get('teacher_nodes')==20000 and g.get('teacher_gen13_sha256')==l.GEN13,'exact admitted old 20k gate required')
 for k in ('independent_source_release','full_history_replay_pass','labels_quality_pass','research_training_authorized','new_dev_frozen','new_test_frozen','new_independent_dev_reference_frozen','exclusions_checked_for_research_scope'):l.need(g.get(k)is True,'incomplete old gate '+k)
 for k in ('synthetic_only','production_approved','champion_approved','global_historical_clearance','protected_test_used'):l.need(g.get(k)is False,'forbidden scope '+k)
 l.need(l.sha(admitted/'ROWS.jsonl')==g['rows_sha256'] and l.sha(lv_path)==g['label_gate_sha256'] and l.sha(dv_path)==g['new_dev_reference_receipt_sha256'],'old admitted input hashes');l.need(lv['independent_replay']is True and lv['status']=='LABEL_PACK_REVIEW_PENDING'and dv['independent_replay']is True and dv['status']=='DEV_REFERENCE_REVIEW_PENDING','independent old actual labels/ref required')
 l.need(v.get('independent_replay')is True and v.get('status')=='MATCHED_PROXY_REVIEW_PENDING' and v.get('candidate_nodes')==40000 and v.get('matched')==716 and v.get('actual_nodes')==28640000 and v.get('training_authorized')is False,'separate actual 40k independent proxy review required');l.need(v['pins']['admission_gate_sha256']==gate_sha and v['pins']['label_verify_sha256']==l.sha(lv_path) and v['pins']['devref_verify_sha256']==l.sha(dv_path),'prior 40k provenance mismatch')
 for name,key in [('FULL-HISTORY.jsonl','full_history_sha256'),('manifest.json','manifest_sha256'),('TEST-METADATA.jsonl','test_receipt_sha256')]:l.need(l.sha(src/name)==lv[key],'old label artifact mismatch '+name)
 for name,d in v['comparison_artifact_hashes'].items():l.need('/'not in name and not (compare/name).is_symlink() and l.sha(compare/name)==d,'prior40 artifact mismatch '+name)
 l.need(l.sha(compare/'MATCHED-RESULTS.jsonl')==v['matched_sha256'],'prior40 matched output mismatch');devref=root/'day25-expansion/agent05-v3-normal-devref200k/DEV-REFERENCE.jsonl';l.need(l.sha(devref)==dv['data_sha256']==v['pins']['reference_data_sha256'],'fixed independent reference mismatch');refs={q['id']:q for q in l.readj(devref)}
 bindings=l.readj(admitted/'ROWS.jsonl');bmap={q['id']:q for q in bindings};l.need(len(bmap)==len(bindings),'duplicate admitted ID');testgames={q['game_id']for q in bindings if q['split']=='test'};testkeys={q['canonical_id']for q in bindings if q['split']=='test'};count=collections.Counter(q['split']for q in bindings);l.need(count['train']==11569 and count['validation']==2893 and count['test']>=64,'exact initial cohort count')
 hist=l.readj(src/'FULL-HISTORY.jsonl');l.need(len(hist)==14462==len({q['id']for q in hist}),'full history ID count');rows=[];rec20={};offset=collections.Counter();shards={sp:(src/(sp+'-000.btd')).read_bytes()for sp in ('train','validation')};l.need(pk.verify_pack(src)['rows']=={'train':11569,'validation':2893},'old pack verify')
 for q in hist:
  b=bmap[q['id']];sp=q['split'];l.need(sp==b['split']in ('train','validation')and b['independently_released']is True and b['fresh']is True and b['protected']is False and b['actual_nodes']==q['actual_nodes']==20000 and b['label_exact']is True and b['game_id']==q['game_sha256']not in testgames and b['canonical_id']==q['canonical_sha256']not in testkeys and b['game_index']==q['game_index'],'old admitted binding')
  board=chess.Board()
  for u in q['history_moves']:board.push_uci(u)
  l.need(board.fen(en_passant='fen')==q['true_fen']and digest(board)==q['canonical_sha256']and l.h(l.canon(q['history_moves']))==q['history_sha256']==b['state_id']and chess.Move.from_uci(q['bestmove'])in board.legal_moves,'true full history failed')
  rec=pk.pack_board(board,max(-1000,min(1000,q['raw_cp'])),255,q['game_index']);l.need(l.h(rec)==b['record_sha256'] and rec==shards[sp][offset[sp]:offset[sp]+32],'exact prior BTDATA1 bytes');offset[sp]+=32;rec20[q['id']]=rec;rows.append(q)
 l.need(all(offset[sp]==len(shards[sp])for sp in shards),'old pack coverage');lookup={q['id']:q for q in rows};prior={q['id']:q for q in l.readj(compare/'MATCHED-RESULTS.jsonl')};l.need(len(prior)==716 and set(prior)==set(refs),'fixed 716 dev reference exact ID union');l.need(all(lookup[i]['split']=='validation'and lookup[i]['raw_cp']==z['cp20']and lookup[i]['game_sha256']==z['game_id']==refs[i]['game_id']and z['ref200']==refs[i]['cp']and z['candidate_nodes']==40000 and z['depth']>=2 and abs(z['cp40'])<31872 and chess.Move.from_uci(z['bestmove'])in chess.Board(lookup[i]['true_fen']).legal_moves for i,z in prior.items()),'40k reused exact dev label provenance')
 l.need(original['schema']=='BT-NIGHT-H512-PLAN-v1'and original['gate_sha256']==gate_sha and original['rows_sha256']==g['rows_sha256'] and original['teacher_nodes']==20000 and original['seeds']==[79,83]and original['batch']==128 and original['full_epochs']==8 and original['full']['rows']==11520,'old fixed order/recipe mismatch')
 for k,sp in [('full','train'),('common_dev','validation')]:
  block=original[k];l.need(len(block['ordered_ids'])==len(block['ordered_record_sha256'])==len(set(block['ordered_ids']))==block['rows'] and all(lookup[i]['split']==sp and l.h(rec20[i])==d for i,d in zip(block['ordered_ids'],block['ordered_record_sha256'])),'prior exact ordered pack binding')
 l.need(set(original['common_dev']['ordered_ids'])=={q['id']for q in rows if q['split']=='validation'} and set(original['new_test_metadata']['ordered_ids'])=={q['id']for q in bindings if q['split']=='test'},'fixed dev/test IDs mismatch')
 # Candidate labeling IDs fixed BEFORE any 40k outcomes from remaining rows. Existing independent 716 reused only.
 fixed=[dict(id=q['id'],split=q['split'],game_id=q['game_sha256'],history_sha256=q['history_sha256'],old_record_sha256=l.h(rec20[q['id']]),reuse40=q['id']in prior)for q in rows]
 pins=dict(admitted_gate_sha256=gate_sha,label_verify_sha256=l.sha(lv_path),devref_verify_sha256=l.sha(dv_path),prior40_verify_sha256=l.sha(v40_path),original_plan_sha256=plan_sha,old_manifest_sha256=lv['manifest_sha256'],old_history_sha256=lv['full_history_sha256'],fixed_reference_sha256=dv['data_sha256'],fixed_cohort_sha256=l.h(l.jl(fixed)))
 return rows,rec20,prior,original,fixed,pins,pk

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--mode',choices=('preflight','plan','execute','verify'),default='preflight');p.add_argument('--admitted-gate-sha');p.add_argument('--label-verify',type=Path);p.add_argument('--devref-verify',type=Path);p.add_argument('--prior40-verify',type=Path);p.add_argument('--original-plan-sha');p.add_argument('--review',type=Path);p.add_argument('--lease');a=p.parse_args();root=a.root.resolve(strict=True);src=root/'day25-expansion/agent05-v3-normal-20k';admitted=root/'day25-expansion/agent05-v3-normal-admitted';compare=root/'day25-expansion/agent05-v3-compare-40000';out=root/'day25-expansion/agent05-v3-full40k'
 if a.mode=='preflight':print(json.dumps(l.preflight(root)));return
 l.need(a.mode in ('verify','plan')or bool(a.lease),'separate full-cohort40k label-only lease required');l.need(all((a.admitted_gate_sha,a.label_verify,a.devref_verify,a.prior40_verify,a.original_plan_sha)),'exact prior receipt args required')
 rows,rec20,prior,original,fixed,pins,pk=precheck(root,admitted,src,compare,a.admitted_gate_sha,a.label_verify,a.devref_verify,a.prior40_verify,a.original_plan_sha)
 new=[q for q in rows if q['id']not in prior];l.need(len(new)==13746,'full remaining source count');expected=dict(schema='AG05_AG07_V3_FULL40K_LABEL_REVIEW_V1',run=RUN,driver_sha256=l.sha(Path(__file__)),pins=pins,teacher_gen13_sha256=l.GEN13,teacher_nodes=NODES,full_source_ids=len(rows),existing40k_reused=len(prior),new40k_ids=len(new),hard_new_nodes=len(new)*NODES,labels_only_authorized=True,training_authorized=False)
 if a.mode=='plan':print(json.dumps(dict(expected,labels_only_authorized=False),sort_keys=True));return
 l.need(a.review is not None and json.loads(a.review.read_text())==expected,'separate exact full40k review required');l.need(a.mode=='verify' or l.preflight(root)['ok'],'safe storage')
 if a.mode=='execute' and not out.exists():out.mkdir(mode=0o700)
 l.need(out.is_dir()and not out.is_symlink()and not any(f.name.startswith('.pending-')for f in out.rglob('*')),'isolated/no partial path')
 def immutable(rel,buf):
  f=out/rel;l.need(not f.is_symlink(),'symlink')
  if f.exists():l.need(f.read_bytes()==buf,'immutable mismatch '+rel);return
  used=sum(p.stat().st_size for p in out.rglob('*')if p.is_file());l.need(a.mode=='execute'and l.preflight(out,used,len(buf))['ok'],'storage/write scope');f.parent.mkdir(exist_ok=True);tmp=f.with_name('.pending-'+f.name)
  with tmp.open('xb')as z:z.write(buf);z.flush();os.fsync(z.fileno())
  l.need(tmp.read_bytes()==buf,'write readback');os.link(tmp,f);tmp.unlink();fd=os.open(f.parent,os.O_RDONLY);os.fsync(fd);os.close(fd)
 immutable('FIXED-COHORT.jsonl',l.jl(fixed));immutable('CONTRACT.json',l.canon(dict(expected,review_sha256=l.sha(a.review),scope='same independently research-admitted old20k source IDs, 40k candidate exact; old history/pack read-only; no 20k relabel or training',clip=1000,wdl=255,comparison_rule='filter original ordered11520 train+all2893 dev by exact paired intersection, floor train to128 rows, same seed/order/recipe/exposures for BOTH new matched arms; never reuse old control if membership/order/dev changes',fixed_716_reference=True))+b'\n')
 cmd=[str(root/'gen17-night/deep_teacher_history'),str(root/'gen17-recovery/gen13-c0.bnn'),str(NODES)];expected_files={f'RAW-{b:06d}.json'for b in range(0,len(new),BATCH)};l.need(all(f.name in expected_files for f in out.glob('RAW-*.json')),'unexpected raw batch');labels={i:dict(id=i,status='accepted',actual_nodes=NODES,depth=z['depth'],bestmove=z['bestmove'],score=z['cp40'],provenance='prior40_independent716')for i,z in prior.items()};reject=collections.Counter();nodes=0;missing=False;t=time.monotonic()
 import chess
 for b in range(0,len(new),BATCH):
  sub=list(enumerate(new[b:b+BATCH],b));inp=''.join(str(i)+' '+' '.join(q['history_moves'])+'\n'for i,q in sub).encode();name=f'RAW-{b:06d}.json';f=out/name
  if f.exists():
   l.need(not missing,'noncontiguous raw batch');rec=json.loads(f.read_text());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode();l.need(rec['batch']==b and rec['cmd']==cmd and rec['input_sha256']==l.h(inp) and rec['raw_sha256']==l.h(raw) and rec['stderr_sha256']==l.h(err)and rec['exit']==0,'raw receipt mismatch')
  else:
   missing=True;used=sum(p.stat().st_size for p in out.rglob('*')if p.is_file());l.need(a.mode=='execute'and time.monotonic()-t<3600 and l.preflight(out,used,2**20)['ok'],'lease/wall/storage');s=subprocess.run(cmd,input=inp,capture_output=True,timeout=240,env={**os.environ,'OMP_NUM_THREADS':'1'});l.need(s.returncode==0 and len(s.stdout)<=2**20 and len(s.stderr)<=65536,'systemic teacher failure');raw=s.stdout;err=s.stderr;rec=dict(batch=b,cmd=cmd,input_sha256=l.h(inp),raw_sha256=l.h(raw),stderr_sha256=l.h(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),exit=s.returncode)
  actual=list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t'));l.need(len(actual)==len(sub),'teacher output count')
  for (i,q),z in zip(sub,actual):
   n=int(z['actual_nodes']);d=int(z['depth']);cp=int(z['score']);ns=int(z['search_ns']);l.need(int(z['position'])==i and 0<n<=NODES and d>=0 and ns>=0 and chess.Move.from_uci(z['bestmove'])in chess.Board(q['true_fen']).legal_moves,'teacher telemetry/move');nodes+=n;status='nonexact_or_depth'if n!=NODES or d<2 else 'mate'if abs(cp)>=31872 else 'accepted';labels[q['id']]=dict(id=q['id'],status=status,actual_nodes=n,depth=d,bestmove=z['bestmove'],score=cp,search_ns=ns,provenance='new40k');reject[q['split']+':'+status]+=status!='accepted'
  immutable(name,l.canon(rec)+b'\n')
  if b%1024==0:print('new40k',min(b+BATCH,len(new)),nodes,flush=True)
 l.need(len(labels)==len(rows)and nodes<=len(new)*NODES,'full label/node accounting');immutable('LABELS40.jsonl',l.jl(labels[q['id']]for q in rows));valid={i for i,z in labels.items()if z['status']=='accepted'};ordered=matched_plan(original,valid);l.need(set(prior).issubset(ordered['validation']),'fixed 716 dev reference lost');lookup={q['id']:q for q in rows};pair=[];files={}
 for sp in ('train','validation'):
  a20=bytearray();a40=bytearray()
  for i in ordered[sp]:
   q=lookup[i];z=labels[i];r20=rec20[i];r40=pk.pack_board(chess.Board(q['true_fen']),max(-1000,min(1000,z['score'])),255,q['game_index']);l.need(r20[:24]==r40[:24]and r20[26:]==r40[26:]and len(r20)==len(r40)==32,'paired pack changed non-score bytes');a20.extend(r20);a40.extend(r40);pair.append(dict(id=i,split=sp,game_id=q['game_sha256'],game_index=q['game_index'],canonical_id=q['canonical_sha256'],state_id=q['history_sha256'],record20_sha256=l.h(r20),record40_sha256=l.h(r40)))
  for arm,mem in [(20000,a20),(40000,a40)]:
   name=sp+'-000.btd';immutable(f'pack{arm}/'+name,bytes(mem));files.setdefault(arm,[]).append(dict(file=name,split=sp,rows=len(mem)//32,sha256=l.sha(out/f'pack{arm}'/name)))
 immutable('PAIRED-ORDER.jsonl',l.jl(pair));new_plan=dict(schema='AG05_FULL40K_MATCHED_CONTROL_PLAN_V1',old_plan_sha256=a.original_plan_sha,ordered_pair_sha256=l.sha(out/'PAIRED-ORDER.jsonl'),**ordered,recipe={k:original[k]for k in ('hidden','arch','bucket_scheme','qat','wdl_lambda','lr','lr_final_ratio','weight_decay','optimizer','warmup_steps','lr_plateau_patience','early_stop_patience','trainer_sha256','init_checkpoint_sha256','engine_sha256')},fixed_reference_ids=sorted(prior),old_control_reuse_authorized=False,training_authorized=False);immutable('MATCHED-CONTROL-PLAN.json',l.canon(new_plan)+b'\n');manifests={}
 for arm in (20000,40000):
  d=out/f'pack{arm}';m=dict(schema=pk.SCHEMA,format='BTDATA1',record_bytes=32,label_source='own_gen13',dedup='network',rows={'train':ordered['train_count'],'validation':ordered['dev_count']},files=files[arm],research_only=True,production_gate_approved=False,champion_approved=False,source_scope='V3_NORMAL_MATCHED20K40K',source_run=RUN,teacher_nodes=arm,teacher_gen13_sha256=l.GEN13,wdl_lambda=0,plan_sha256=l.sha(out/'MATCHED-CONTROL-PLAN.json'));immutable(f'pack{arm}/manifest.json',l.canon(m)+b'\n');l.need(pk.verify_pack(d)['rows']==m['rows'],'paired pack verify');manifests[str(arm)]=l.sha(d/'manifest.json')
 report=dict(run=RUN,status='FULL40K_MATCHED_PACK_REVIEW_PENDING'if ordered['comparison_gate_count_pass'] else 'FULL40K_MATCHED_PACK_BLOCK',pins=pins,new40k_attempts=len(new),actual_new40k_nodes=nodes,reused40k_rows=len(prior),reused40k_nodes=len(prior)*NODES,matched_full_source=len(valid),excluded={k:v for k,v in reject.items()if v},matched_train=ordered['train_count'],matched_dev=ordered['dev_count'],fixed_reference_rows=len(prior),pack_manifest_sha256=manifests,control_plan_sha256=l.sha(out/'MATCHED-CONTROL-PLAN.json'),paired_order_sha256=l.sha(out/'PAIRED-ORDER.jsonl'),labels40_sha256=l.sha(out/'LABELS40.jsonl'),old_control_reuse_authorized=False,training_authorized=False,production_approved=False,champion_approved=False,global_historical_clearance=False);immutable('REPORT.json',l.canon(report)+b'\n');print(json.dumps(dict(report,independent_replay=a.mode=='verify'),sort_keys=True))
if __name__=='__main__':main()
