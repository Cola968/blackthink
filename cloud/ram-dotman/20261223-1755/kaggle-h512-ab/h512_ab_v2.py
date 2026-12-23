#!/usr/bin/env python3
"""Fail-closed private matched H512 A/B candidate training. Default: gate-only.
No holdout clearance or GPU authority inferred. All artifacts remain experimental.
"""
import argparse,hashlib,json,math,os,re,shutil,struct,subprocess,sys,time,tarfile
from pathlib import Path
C='723c1744992f3df3c0a618033aadab7ba8546b12'
SOURCE='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855'
BASE='c7b48b0e8a8f3c603d077d14f2e8227ffbe39c9db2100fb251259d12a1a3ba1d'
TEACHER='81a3447776aee0b1e0bba18cc981d71ff0cc5a92aec5f750544e85c08a975ded'
BASE_EXPORT='92a5941900be9a36b1200d5e280429a0c84e3832176a321b452f2495f57fb0ef'
CONFIG={'hidden':512,'arch':'BT-A3','bucket_scheme':1,'qat':True,'residual':False,'virtual_features':False,'seed':61,'batch':4096,'epochs':12,'lr':0.0001,'lr_final_ratio':0.1,'weight_decay':0.0,'wdl_lambda':0.0,'checkpoint_every':100}
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,x):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(x,indent=2,sort_keys=True));t.replace(p)
def verify_file(root,entry):
 need(set(entry)=={'file','sha256'} and re.fullmatch('[a-f0-9]{64}',entry['sha256']) is not None,'missing exact artifact SHA')
 p=(root/entry['file']).resolve()
 need(p.is_relative_to(root.resolve()) and p.is_file() and sha(p)==entry['sha256'],'missing/changed approved artifact')
 return p
def records(path,manifest):
 for f in manifest['files']:
  b=(path/f['file']).read_bytes()
  need(len(b)==32*f['rows'] and sha(path/f['file'])==f['sha256'],'pack shard mismatch')
  for off in range(0,len(b),32):yield f['split'],f['file'],off,b[off:off+32]
def match_bytes(a,b,split):
 return a==b if split=='validation' else a[:24]==b[:24] and a[26:]==b[26:]
def no_score(r):return r[:24]+r[26:]
def cp(r):return struct.unpack_from('<h',r,24)[0]
def gate(args):
 # Preliminary authorization, before any CUDA query or torch import.
 need(args.release_sha256 and re.fullmatch('[a-f0-9]{64}',args.release_sha256),'must externally pin independently approved release manifest SHA')
 release=args.release.resolve();need(sha(release)==args.release_sha256,'approved release bytes changed')
 root=release.parent;r=read(release)
 need(r['schema']=='BT-H512-AB-RELEASE-2' and r['issue']==57 and r['status']=='APPROVED_EXPERIMENTAL' and r['train_authorization'] is True and r['production_promotion'] is False,'missing explicit experimental authorization')
 need(r['source_commit']==C and r['source_manifest_sha256']==SOURCE and r['base_pack_manifest_sha256']==BASE,'unapproved source/base')
 need(r['config']==CONFIG,'recipe drift')
 need(r['teacher_binary_sha256']==TEACHER and r['training_label_depth']==40000 and r['validation_label_depth']==200000,'teacher/depth mismatch')
 need(r['approval']['owner_confirmed'] is True and r['approval']['independent_local_review'] is True and bool(r['approval']['receipt_id']) and bool(r['approval']['reviewer']), 'approval receipt missing')
 need(r['approval']['budget_eur']==0 and r['approval']['private_only'] is True,'budget/privacy gate')
 # Gate cannot establish human approval itself; release SHA must arrive out-of-band from owner/authorized root.
 import chess
 source=sorted({x.parent for x in args.inputs.rglob('SOURCE_MANIFEST.json') if sha(x)==SOURCE},key=str)
 src=None
 for x in source:
  m=read(x/'SOURCE_MANIFEST.json')
  if m['ref']==C and all((x/f).is_file() and sha(x/f)==h for f,h in m['sha256'].items()):src=x;break
 need(src is not None,'pinned source unavailable')
 sys.path.insert(0,str(src/'tools'));import nnue_pack as pk,nnue_data as nd
 basepaths=[x.parent for x in args.inputs.rglob('manifest.json') if sha(x)==BASE]
 need(basepaths,'corrected base missing');base=basepaths[0];bm=read(base/'manifest.json')
 need(pk.verify_pack(base)['rows']=={'train':197613,'validation':22489},'base receipt mismatch')
 def pack_from_manifest(entry):
  path=verify_file(root,entry).parent
  need((path/'manifest.json').resolve()==verify_file(root,entry),'expected pack manifest')
  pk.verify_pack(path);return path,read(path/'manifest.json')
 A,am=pack_from_manifest(r['artifacts']['original_pack_manifest']);B,bm2=pack_from_manifest(r['artifacts']['uniform40k_pack_manifest'])
 need(A!=B and am['rows']==bm2['rows'],'matched pack counts mismatch')
 need(am['rows']['train']>=32768 and am['rows']['validation']>=2048,'insufficient matched accepted labels')
 need([(f['file'],f['split'],f['rows']) for f in am['files']]==[(f['file'],f['split'],f['rows']) for f in bm2['files']],'different shard order/count/split')
 # Independent complete local exclusion inventory: SHA256 of 25-byte NNUE
 # position identity, no FEN or secret evaluation content required in cloud.
 inv=verify_file(root,r['artifacts']['exclusion_inventory']);iv=read(inv)
 need(iv['schema']=='BT-EXCLUSION-FINGERPRINTS-1' and iv['complete'] is True and iv['issue']==57 and iv['reviewer']==r['approval']['reviewer'],'historical completeness unattested')
 expected={'historical_holdouts','independent_benchmarks','fresh_reserve','cloud_reference_v1','cloud_reference_v2'}
 need(set(g['category'] for g in iv['groups'])==expected,'missing protected inventory categories')
 forbidden=set()
 for g in iv['groups']:
  path=verify_file(root,g['fingerprints']);rows=path.read_text().splitlines()
  need(len(rows)==g['unique_fingerprints'] and len(rows)==len(set(rows)) and len(rows)>0 and all(re.fullmatch('[a-f0-9]{64}',x) for x in rows),'bad exclusion fingerprint list')
  need(g['source_receipt_sha256'] and re.fullmatch('[a-f0-9]{64}',g['source_receipt_sha256']) and g['complete'] is True,'missing inventory provenance')
  forbidden.update(rows)
 # Prove original-training bytes are a subset of the corrected base pack,
 # and link every retained row to a locally verified source position ID.
 base_index={}
 for split,file,off,rec in records(base,bm):
  h=digest(pk.network_key(rec));need(h not in base_index,'duplicate base key');base_index[h]=(split,rec)
 # Reconstruct source position IDs from exact pinned corrected-export bytes.
 export_paths=list(args.inputs.rglob('corrected-export.tar.gz'));need(len(export_paths)==1,'attach exact corrected export')
 ids_from_source={};replayed=0
 with tarfile.open(export_paths[0],'r:gz') as tar:
  em_bytes=tar.extractfile('corrected-export/manifest.json').read()
  need(digest(em_bytes)==BASE_EXPORT and bm['source_manifest_sha256']==BASE_EXPORT,'corrected export manifest differs')
  em=json.loads(em_bytes);need(em['source_config']['engine_sha256']==TEACHER and em['source_config']['source_commit']==C,'corrected export provenance mismatch')
  for entry in sorted(em['files'],key=lambda x:0 if x['file'].startswith('validation-') else 1):
   member=tar.getmember('corrected-export/'+entry['file']);need(member.isfile() and member.size<200000000,'unexpected export shard')
   data=tar.extractfile(member).read();need(digest(data)==entry['sha256'],'corrected export shard differs')
   split=entry['file'].split('-')[0];lines=data.splitlines();need(len(lines)==entry['rows'],'export row count mismatch')
   for line in lines:
    row=json.loads(line);b=chess.Board(row['fen']);need(b.is_valid() and nd.position_id(b)==row['position_id'],'export position identity mismatch')
    rec=pk.pack_board(b,row['score_cp'],pk.wdl_of(row['result_stm']),row['game_index']);h=digest(pk.network_key(rec))
    if h in ids_from_source:continue
    need(h in base_index and base_index[h]==(split,rec),'export-to-pack replay mismatch')
    ids_from_source[h]=(row['position_id'],row['ply']);replayed+=1
 need(replayed==len(base_index),'incomplete corrected pack replay')
 # New development-validation cohort is made of NEW games only (not the
 # 220k source validation rows, not protected reference experiments).
 vm_path=verify_file(root,r['artifacts']['validation_source_manifest']);vm=read(vm_path)
 vr_path=verify_file(root,r['artifacts']['validation_source_rows'])
 vg_path=verify_file(root,r['artifacts']['validation_source_games'])
 need(vm['schema']=='BT-INDEPENDENT-VALIDATION-SOURCE-1' and vm['train_authorization'] is False and vm['source_commit']==C and vm['teacher_binary_sha256']==TEACHER and vm['seed']==2026122413 and vm['game_index_offset']==1000000 and vm['label_depth']==200000 and vm['known_reference_overlap']==0,'new validation provenance mismatch')
 need(vm['source_rows_sha256']==sha(vr_path) and vm['source_games_sha256']==sha(vg_path),'new validation content mismatch')
 need({x['seed'] for x in vm['prior_reference_reconstruction']}=={2026122391,2026122397},'missing prior exclusion reconstruction receipt')
 fresh=[json.loads(line) for line in vr_path.read_text().splitlines()];need(len(fresh)==vm['rows']==am['rows']['validation'],'new validation row count mismatch')
 games_needed={x['source_game_index'] for x in fresh};cache={}
 with tarfile.open(vg_path,'r:gz') as tar:
  vcfg=json.load(tar.extractfile('validation-games/config.json'));native=json.load(tar.extractfile('validation-games/native.json'))
 need(vcfg['seed']==vm['seed'] and vcfg['source_commit']==C and vcfg['engine_sha256']==TEACHER and vcfg.get('eval_file_sha256') is None and native['native_sha256']==vm['native_teacher_sha256'],'new validation game protocol mismatch')
 with tarfile.open(vg_path,'r|gz') as tar:
  for member in tar:
   if not member.isfile() or not member.name.startswith('validation-games/games/') or not member.name.endswith('.json'):continue
   stem=Path(member.name).stem
   if not stem.isdigit() or int(stem) not in games_needed:continue
   gi=int(stem);raw=tar.extractfile(member).read();cache[gi]=(nd.validate_game(json.loads(raw),vcfg),digest(raw))
 need(set(cache)==games_needed and len(cache)==vm['retained_games'],'missing fresh validation game')
 for row in fresh:
  gi=row['source_game_index'];record,h0=cache[gi]
  need(row['game_index']==gi+vm['game_index_offset'] and row['source_game_sha256']==h0 and row['history_uci']==record['moves'][:row['ply']],'fresh validation history mismatch')
  b=chess.Board()
  for move in row['history_uci']:b.push_uci(move)
  need(b.is_valid() and not b.is_check() and b.fen()==row['fen'] and nd.position_id(b)==row['position_id'] and nd.result_stm(record['result'],b.turn)==row['result_stm'],'fresh validation board identity mismatch')
  mv=b.parse_uci(row['bestmove']);need(not b.is_capture(mv) and not mv.promotion,'fresh validation teacher move not quiet')
  rec=pk.pack_board(b,row['score_cp'],pk.wdl_of(row['result_stm']),row['game_index']);h=digest(pk.network_key(rec))
  need(h==row['network_key_sha256'] and h not in base_index,'fresh validation identity collides')
  base_index[h]=('validation',rec);ids_from_source[h]=(row['position_id'],row['ply'])
 source_bundle=verify_file(root,r['artifacts']['matched_source_manifest']);bundle=read(source_bundle)
 need(bundle['schema']=='BT-MATCHED-QUARANTINED-SOURCE-1' and bundle['train_authorization'] is False and bundle['base_pack_manifest_sha256']==BASE and bundle['base_export_manifest_sha256']==BASE_EXPORT and bundle['validation_source_manifest_sha256']==sha(vm_path) and am['source_manifest_sha256']==bm2['source_manifest_sha256']==sha(source_bundle),'combined source manifest mismatch')
 ledger=verify_file(root,r['artifacts']['matched_label_ledger'])
 need(bundle['ledger_sha256']==sha(ledger),'combined ledger hash mismatch')
 labels={}
 with ledger.open() as f:
  for line in f:
   x=json.loads(line);h=x['network_key_sha256']
   need(h not in labels and h in base_index and re.fullmatch('[a-f0-9]{64}',x['position_id']),'invalid ledger identity')
   need(x['source_split']==base_index[h][0] and x['game_index']==struct.unpack_from('<I',base_index[h][1],28)[0] and (x['position_id'],x['ply'])==ids_from_source[h],'ledger source game/position/ply/split mismatch')
   need(x['teacher_binary_sha256']==TEACHER and x['node_cap']==(40000 if x['source_split']=='train' else 200000),'nonuniform/mixed teacher')
   need(x['status']=='accepted_exact_cp' and x['bound']=='exact' and x['mate'] is None and x['bestmove_legal'] is True and x['bestmove_quiet'] is True and x['in_check'] is False and x['history_replayed'] is True and x['repetition_preserved'] is True,'inadmissible label')
   need(type(x['score_cp']) is int and abs(x['score_cp'])<=1000 and type(x['depth']) is int and x['depth']>0 and type(x['actual_nodes']) is int and 0<x['actual_nodes']<=x['node_cap']+1000000,'bad label evidence')
   labels[h]=x
 need(len(labels)==sum(am['rows'].values()),'ledger count mismatch')
 # Every row matched, strict teacher evidence, all symmetry keys checked against
 # inventory AND between validation and training, no reference rows reused.
 seen=set();splitkeys={'train':set(),'validation':set()};games={'train':set(),'validation':set()};changes=0;counts={'train':0,'validation':0};ids=set()
 for aa,bb in zip(records(A,am),records(B,bm2),strict=True):
  split,file,off,ar=aa;s2,f2,o2,br=bb;need((split,file,off)==(s2,f2,o2) and match_bytes(ar,br,split),'non-score mutation or validation difference')
  h=digest(pk.network_key(ar));need(h in labels and h not in seen and (split!='validation' or labels[h]['game_index']>=1000000),'missing/duplicate selected position or non-fresh validation')
  seen.add(h);l=labels[h];bs,orig=base_index[h]
  need(split==bs and no_score(ar)==no_score(orig),'not an exact base subset')
  need((ar==orig if split=='train' else cp(ar)==l['score_cp']) and cp(br)==l['score_cp'],'original/teacher score mismatch')
  need(l['position_id'] not in ids,'duplicate source position ID');ids.add(l['position_id'])
  games[split].add(l['game_index']);counts[split]+=1;changes+=int(split=='train' and cp(ar)!=cp(br))
  unpack=pk.unpack_record(ar);board=chess.Board.empty()
  for sq,piece in unpack['pieces'].items():board.set_piece_at(sq,piece)
  board.turn=unpack['stm']==0
  sk={digest(pk.network_key(pk.pack_board(q,0,255,0))) for q in (board,board.mirror(),board.transform(chess.flip_horizontal),board.mirror().transform(chess.flip_horizontal))}
  need(not sk&forbidden,'protected key overlap (no details exported)')
  splitkeys[split].update(sk)
 need(counts==am['rows'] and seen==set(labels) and not games['train']&games['validation'] and not splitkeys['train']&splitkeys['validation'],'split/ledger mismatch or leakage')
 need(changes>0,'no label contrast')
 # Independent label quality audit (not holdout labels): enough validation depth,
 # direct source trace checks, same protocol and a separate, preregistered calibration set.
 auditpath=verify_file(root,r['artifacts']['teacher_quality_audit']);audit=read(auditpath)
 need(audit['teacher_binary_sha256']==TEACHER and audit['matched_label_ledger_sha256']==sha(ledger) and audit['source_replay_all_rows'] is True and audit['source_position_ids_verified_all_rows'] is True and audit['validity_checked_all_rows'] is True and audit['historical_inventory_complete'] is True,'missing independent label audit')
 need(audit['validation_independent_of_train_and_references'] is True and audit['validation_label_depth']==200000 and audit['validation_labels_match_both_packs'] is True and audit['calibration_report_sha256'] and re.fullmatch('[a-f0-9]{64}',audit['calibration_report_sha256']),'validation/quality audit missing')
 need(audit['training_labels_valid']==counts['train'] and audit['validation_labels_valid']==counts['validation'] and audit['rejected_pairs_excluded_both_arms'] is True,'label coverage mismatch')
 # Exact active H512 champion + compatible float checkpoint. Distinct from classical labels.
 ck=verify_file(root,r['artifacts']['champion_checkpoint']);bnn=verify_file(root,r['artifacts']['champion_bnn']);engine=verify_file(root,r['artifacts']['engine_binary'])
 need(r['champion']['active_bnn_sha256']==sha(bnn) and r['champion']['checkpoint_sha256']==sha(ck) and r['champion']['active_confirmed'] is True and re.fullmatch('[a-f0-9]{40}',r['champion']['active_engine_commit']) and r['comparison_engine_sha256']==sha(engine)==TEACHER,'champion lineage missing')
 # Import torch only after all data/authorization gates. CPU-only checkpoint load.
 import torch
 from nnue_export import read_btnn,quantise,payload_of
 init=torch.load(ck,map_location='cpu',weights_only=True);ic=init['config']
 need(ic['arch']=='BT-A3' and ic['hidden']==512 and ic['qat'] is True and ic['bucket_scheme']==1 and not ic.get('residual') and not ic.get('virtual_features'),'champion checkpoint incompatible')
 sd=init['model'];need(set(sd)=={'ft.weight','b0','w1','b1'} and all(torch.isfinite(t).all().item() for t in sd.values()),'champion checkpoint invalid')
 q=quantise(sd,scheme=1);q.mirrored=True;active=read_btnn(bnn)
 need(active.mirrored and active.hidden==512 and active.scheme==1 and payload_of(q)==payload_of(active),'checkpoint does not quantize to exact active champion payload')
 # No model weights, records, positions or protected fingerprints in receipt.
 receipt={'status':'GATES_PASSED_NOT_TRAINED','release_sha256':args.release_sha256,'source_commit':C,'source_manifest_sha256':SOURCE,'base_manifest_sha256':BASE,'matched_A':sha(A/'manifest.json'),'matched_B':sha(B/'manifest.json'),'row_counts':counts,'changed_train_labels':changes,'identity_count':len(ids),'split_game_counts':{k:len(v) for k,v in games.items()},'protected_inventory_sha256':sha(inv),'protected_group_count':len(iv['groups']),'protected_key_hits':0,'cross_split_symmetric_hits':0,'ledger_sha256':sha(ledger),'quality_audit_sha256':sha(auditpath),'champion_checkpoint_sha256':sha(ck),'champion_bnn_sha256':sha(bnn),'active_engine_commit':r['champion']['active_engine_commit'],'comparison_engine_sha256':sha(engine),'base_export_manifest_sha256':BASE_EXPORT,'source_replayed_rows':replayed,'fresh_validation_source_manifest_sha256':sha(vm_path),'fresh_validation_games_sha256':sha(vg_path),'fresh_validation_rows':len(fresh),'matched_source_manifest_sha256':sha(source_bundle),'config':CONFIG,'release_approved':False,'champion_promotion':False}
 return src,A,B,ck,bnn,engine,receipt
def train(args,src,A,B,ck,bnn,engine,receipt):
 import torch
 # Prior gate must pass and caller must explicitly supply --execute. Platform
 # quota/private scope is an operator precondition, not inferred from hardware.
 need(torch.cuda.is_available() and torch.cuda.device_count()==2 and all('T4' in torch.cuda.get_device_name(i) for i in range(2)),'requires approved free T4x2 session')
 out=args.output;out.mkdir(parents=True,exist_ok=False)
 write(out/'GATE_RECEIPT.json',receipt)
 steps=receipt['row_counts']['train']//CONFIG['batch']*CONFIG['epochs'];need(steps>0,'no full batches')
 # Unmodified trainer: separate cuda:0/1 via process visibility; same seed,
 # ordering and recipe. No cache/stream experiments alter training semantics.
 runtime=Path('/kaggle/temp');runtime.mkdir(exist_ok=True)
 executable=runtime/'blackthink-ab-engine';shutil.copyfile(engine,executable);executable.chmod(0o700)
 ps=[];logs=[];start=time.monotonic();status={'status':'RUNNING','steps_per_arm':steps,'samples_per_epoch_per_arm':steps//CONFIG['epochs']*CONFIG['batch'],'discarded_tail_per_epoch_per_arm':receipt['row_counts']['train']%CONFIG['batch'],'release_approved':False}
 try:
  for i,(name,pack) in enumerate((('A_original',A),('B_uniform40k',B))):
   run=out/name;run.mkdir()
   env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(i),OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
   cmd=[sys.executable,'-u',str(src/'tools'/'nnue_train.py'),'--pack',str(pack),'--out',str(run),'--hidden','512','--arch','3','--bucket-scheme','1','--qat','--epochs','12','--batch','4096','--lr','0.0001','--lr-final-ratio','0.1','--weight-decay','0','--wdl-lambda','0','--seed','61','--device','cuda','--owner-approved-gpu','--init-checkpoint',str(ck),'--checkpoint-every','100','--log-every','10','--save-best','--save-every-epoch','--early-stop-patience','0','--lr-plateau-patience','0']
   f=(run/'train.log').open('w');logs.append(f);ps.append(subprocess.Popen(cmd,env=env,stdout=f,stderr=subprocess.STDOUT))
  while any(p.poll() is None for p in ps):
   need(time.monotonic()-start<1800,'training bounded time exceeded')
   need(all(p.poll() in (None,0) for p in ps),'training arm failed; stop counterpart')
   time.sleep(2)
  need(all(p.returncode==0 for p in ps),'training failed')
  for name,pack in (('A_original',A),('B_uniform40k',B)):
   run=out/name;state=torch.load(run/'checkpoint.pt',map_location='cpu',weights_only=True)
   cfg=state['config'];need(state['step']==steps and cfg['init_checkpoint_sha256']==sha(ck) and cfg['pack_manifest_sha256']==sha(pack/'manifest.json'),'incomplete or divergent training')
   vals=[json.loads(line) for line in (run/'metrics.jsonl').read_text().splitlines()];vl=[v for v in vals if 'val_loss' in v]
   need(len(vl)==12 and [v['epoch'] for v in vl]==list(range(1,13)) and all(math.isfinite(v['val_loss']) for v in vl),'incomplete validation')
   need(all(math.isfinite(v['train_loss']) for v in vals if 'train_loss' in v),'nonfinite training')
   # Fixed epoch12 checkpoint is primary endpoint (not whichever got lower val loss).
   # Quantization fidelity checked with independent C++ engine on public technical fixture.
   report=run/'export-report.json';net=run/'candidate-final.bnn'
   subprocess.run([sys.executable,str(src/'tools'/'nnue_export.py'),'--run',str(run),'--pack',str(pack),'--out',str(net),'--report',str(report),'--engine',str(executable),'--checkpoint','checkpoint.pt'],check=True,capture_output=True,timeout=600)
   ex=read(report)
   need(ex['file_sha256']==sha(net) and ex['trained_steps']==steps and ex['q3_gates']['Q3_FID_max_abs_cp_le_1.1'] is True and ex['engine_cross_check']['mismatches']==0,'quantized candidate gate failed')
   status[name]={'final_checkpoint_sha256':sha(run/'checkpoint.pt'),'best_checkpoint_sha256':sha(run/'best.pt'),'candidate_bnn_sha256':sha(net),'metrics_sha256':sha(run/'metrics.jsonl'),'export_report_sha256':sha(report),'final_val_loss':vl[-1]['val_loss'],'integer_val_score_mse':ex['integer_val_score_mse'],'epoch_losses':[v['val_loss'] for v in vl],'train_steps':steps,'candidate_files':{p.name:sha(p) for p in run.glob('epoch-*.pt')}}
  status['status']='EXPERIMENTAL_CANDIDATES_ONLY';status['wall_s']=time.monotonic()-start
  write(out/'COMPARATOR_INPUT.json',{'status':'NOT_RUN','requires_independent_opening_inventory_and_explicit_ab_test_release':True,'source_commit':C,'engine_binary_sha256':sha(engine),'baseline_champion_bnn_sha256':sha(bnn),'candidate_A':status['A_original']['candidate_bnn_sha256'],'candidate_B':status['B_uniform40k']['candidate_bnn_sha256'],'configuration':'same engine build, fixed nodes, same threads/hash, paired openings with colors exchanged, no overlap with either training pack or calibration/reference sets; pre-register stopping rule and pair bootstrap/SPRT; compare B vs A and separately vs active champion','champion_promotion':False})
 except BaseException as e:
  status['status']='INCOMPLETE_NO_ELO_NO_PROMOTION';status['failure_type']=type(e).__name__
  raise
 finally:
  for p in ps:
   if p.poll() is None:p.terminate()
  for p in ps:
   try:p.wait(timeout=10)
   except subprocess.TimeoutExpired:p.kill();p.wait()
  for f in logs:f.close()
  write(out/'TRAINING_RECEIPT.json',status)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--release',type=Path,required=True);p.add_argument('--release-sha256',required=True);p.add_argument('--inputs',type=Path,default=Path('/kaggle/input'));p.add_argument('--output',type=Path,default=Path('/kaggle/working/BT-H512-AB'));p.add_argument('--execute',action='store_true');args=p.parse_args()
 src,A,B,ck,bnn,engine,receipt=gate(args);print(json.dumps(receipt,sort_keys=True),flush=True)
 if args.execute:train(args,src,A,B,ck,bnn,engine,receipt)
 else:print('Gate-only pass: no training started.',flush=True)
if __name__=='__main__':main()
