#!/usr/bin/env python3
"""Dev-only differential fallback source producer; no teacher labels or training.
Without explicit external static review, root lease, independent complete E098 BLOCK
receipt, and exact prior proof plan/review, no source games can run.
`verify` is producer reconstruction only, NEVER independent AG07 verification.
"""
import argparse
import collections
import json
import os
import signal
import sys
import time
from pathlib import Path
import contract_logic as c
import pipeline_common as p

BATCH=32
PLAN_SCHEMA='AG05_DIFF_V3_FRESH_PRIOR_PLAN_V1'
SOURCE_SCHEMA='AG05_DIFF_V3_FRESH_SOURCE_CONTRACT_V1'
SOURCE_FIXED={'CONTRACT.json','JOBS.jsonl','FROZEN-REQUESTS.jsonl','SOURCE-REPORT.json','SOURCE-PLAN.json','PRIOR-EXCLUSION-MANIFEST.json'}
OLD_RECEIPTS=(
 ('AG07-20K-LABEL-RECEIPT.json','agent05-v3-normal-20k','label_artifact_hashes'),
 ('AG07-DEVREF200K-RECEIPT.json','agent05-v3-normal-devref200k','devref_artifact_hashes'),
 ('AG07-TEACHER40-RECEIPT.json','agent05-v3-compare-40000','comparison_artifact_hashes'),
 ('AG07-FULL40K-RECEIPT.json','agent05-v3-full40k','full40k_artifact_hashes'),
)

def get_paths(root,a):
 return {k:p.safe_rel(root,getattr(a,k))for k in ('r2_review','r2_receipt','r2_proof','normal_receipt','special_receipt','claude_review','static_review','whole_path_coverage','lease')}

def import_helpers(root):
 # Only invoke after exact static pin verification. No alt helper import paths permitted.
 sys.path.insert(0,str(root/'day25-expansion/agent05-v3'))
 import source_scale_v3 as scale
 import source_v3_parallel as parallel
 p.need(Path(scale.__file__).resolve()==root/'day25-expansion/agent05-v3/source_scale_v3.py'and Path(parallel.__file__).resolve()==root/'day25-expansion/agent05-v3/source_v3_parallel.py','helper path')
 return scale,parallel

def require_prior_receipt_scope(paths):
 n=json.loads(paths['normal_receipt'].read_text());s=json.loads(paths['special_receipt'].read_text())
 p.need(p.sha(paths['normal_receipt'])=='03fba88c65f6aeee8a4bdaca20ceef551659709268b41230bd729373fdacaa23','normal receipt pin')
 p.need(n.get('independent_replay')is True and n.get('source_run')=='AG05-FRESH-V3-NORMAL-20261225T2050Z'and n.get('status')=='SOURCE_GATE_REVIEW_PENDING','normal prior scope')
 p.need(s.get('independent_replay')is True and s.get('source_run')=='AG05-FRESH-V3-SPECIAL-20261225T2050Z' and s.get('status')=='SOURCE_GATE_BLOCK' and s.get('labels_authorized')is False and s.get('training_authorized')is False and p.hexdigest(s.get('verifier_sha256'))and p.hexdigest(s.get('coordinator_terminal_receipt_sha256'))and s.get('exclusive_verification_lease') and isinstance(s.get('failed_quotas'),list) and bool(s['failed_quotas']),'independent E098 strict rare quality BLOCK required; count-only/pass/unknown not enough')
 return n,s

def load_prior_stage(root,paths,pins):
 scale,parallel=import_helpers(root);n,s=require_prior_receipt_scope(paths)
 # Material coverage BLOCK discovered by AG07: old sampled u64 arrays are not a full prior path proof.
 # Additional exact independent full-path membership is required BEFORE any new source opening.
 full_hit,full_coverage=p.load_coverage_membership(root,paths['whole_path_coverage'],pins['bt-feature-audit/h512-ab-match/opening_keys.py'])
 # This existing reviewed proof pins *all* complete raw normal/special paths, holdout/jobs/frozen rows and current prior tests.
 m,digest,known,test,path_hit,proof=scale.prior(root,paths['r2_review'],paths['r2_receipt'],paths['r2_proof'],paths['normal_receipt'],paths['special_receipt'])
 p.need(proof['global_historical_clearance']is False,'unknown historical gaps retain BLOCK')
 for scope,receipt in (('normal',n),('special',s)):
  d=root/'day25-expansion'/('agent05-v3-'+scope);sup=d/'PRESELECTION-SUPPLY.json'
  p.need(p.sha(p.safe_rel(root,sup))==receipt['supply_sha256'],'prior preselection supply exact')
  p.need({f.name for f in d.iterdir()}==set(receipt['source_artifact_hashes'])|{'PRESELECTION-SUPPLY.json'}and all(f.is_file()and not f.is_symlink()for f in d.iterdir()),'exact full prior source directory')
  rr=p.json_file(root,d/'SOURCE-REPORT.json');p.need(rr['status']==receipt['status'] and rr['supply_sha256']==receipt['supply_sha256'] and rr['counts']==receipt['counts'] and rr.get('failed_quotas')==receipt.get('failed_quotas'),'prior status/supply receipt exact')
 # Old label packs / diagnosed 716 reference bind to immutable normal source paths.
 # Read only exact identity/history provenance, never old scores for new selection.
 old={};base=root/'day25-expansion'
 for name,folder,key in OLD_RECEIPTS:
  f=base/'agent05-v3'/name;r=p.json_file(root,f);p.need(r.get('independent_replay')is True and r.get('training_authorized')is False,'old independent receipt scope '+name)
  refs=r[key];p.need(isinstance(refs,dict)and refs,'old artifact map')
  for rel,expected in refs.items():
   rp=Path(rel);p.need(not rp.is_absolute()and '..'not in rp.parts and p.hexdigest(expected),'unsafe old artifact reference')
   p.need(p.sha(p.safe_rel(root,base/folder/rp))==expected,'old reference changed '+rel)
  old[name]=dict(receipt_sha256=p.sha(f),artifacts=len(refs),artifact_hashes_sha256=p.digest(p.canon(refs)))
 normal={r['id']:r for r in p.readj(base/'agent05-v3-normal/FROZEN-SOURCE-ROWS.jsonl')}
 hist={}
 for h in p.readj(base/'agent05-v3-normal-20k/FULL-HISTORY.jsonl'):
  ident=h['id'];p.need(ident not in hist and ident in normal,'old history missing/duplicate normal source ID');q=normal[ident]
  p.need(h['game_sha256']==q['game_sha256'] and h['game_index']==q['index'] and h['canonical_sha256']==q['canonical_sha256'] and h['history_sha256']==q['history_sha256'] and h['true_fen']==q['fen'] and h['split']==q['split'] and p.digest(p.canon(h['history_moves']))==q['history_sha256'],'old history/normal source identity')
  hist[ident]=q
 ref_ids=[]
 for r in p.readj(base/'agent05-v3-normal-devref200k/DEV-REFERENCE.jsonl'):
  ident=r['id'];p.need(ident in hist and ident not in ref_ids and r['game_id']==hist[ident]['game_sha256']and r['fen']==hist[ident]['fen'],'old 716 reference outside prior full paths');ref_ids.append(ident)
 p.need(len(ref_ids)==716,'old ref exact count')
 full=[]
 for r in p.readj(base/'agent05-v3-full40k/PAIRED-ORDER.jsonl'):
  ident=r['id'];p.need(ident in hist and r['game_id']==hist[ident]['game_sha256']and r['game_index']==hist[ident]['index']and r['canonical_id']==hist[ident]['canonical_sha256']and r['state_id']==hist[ident]['history_sha256']and r['split']==hist[ident]['split'],'old E094/E096 pair outside prior full paths');full.append(ident)
 p.need(len(full)==len(set(full))==14268 and set(ref_ids).issubset(full),'E094/E096 pair and old dev716 identity')
 # No known missing previous source can be silently replaced by the fallback. Other fresh scale source outputs are not covered by this proof.
 for profile in ('scale24','scale30'):
  p.need(not (base/('agent05-v3-normal-'+profile)).exists(),'new scale source requires exact expanded refreeze')
 p.need(not (root/p.LABEL_OUT).exists(),'label output already exists; new source/refreeze forbidden')
 full_manifest=dict(proof,additional_independent_full_available_raw_path_membership=full_coverage,normal_and_special_supply_sha256={'normal':n['supply_sha256'],'special':s['supply_sha256']},old_label_receipts=old,old_normal_label_history_count=len(hist),old_716_ids_sha256=p.digest(p.canon(ref_ids)),old_e094_e096_pair_ids_sha256=p.digest(p.canon(full)),old_reference_rows_are_exclusion_only=True,full_known_path_exclusion_ply=10)
 # Strictly stronger than source replay's existing old test-only path rejection.
 base_known=known;known=lambda k:base_known(k)or full_hit(k)
 holdout=m.PathExclusions(set(test),lambda k:known(k)or path_hit(k))
 m.SEED,m.ATTEMPTS,m.TRAIN,m.DEV,m.CAP=c.SEED,c.ATTEMPTS,0,768,c.SOURCE_CAP;m.RUN=c.RUN;m.FULL_CAP=(768+2*4096)*8192+16*2**20;m.split=lambda _:'validation'
 plan=dict(schema=PLAN_SCHEMA,run=c.RUN,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pins_sha256=p.digest(p.canon(pins)),full_prior_exclusion_manifest=full_manifest,full_prior_exclusion_manifest_sha256=p.digest(p.canon(full_manifest)+b'\n'),normal_receipt_sha256=p.sha(paths['normal_receipt']),special_receipt_sha256=p.sha(paths['special_receipt']),claude_root_review_sha256=p.sha(paths['claude_review']),seed=c.SEED,attempts=c.ATTEMPTS,source_rows_requested=768,train_rows=0,test_rows=0,score_blind_freeze=True,source_scope='DEV_REFERENCE_ONLY')
 return m,parallel,digest,known,holdout,plan

def project(row,q):
 p.need(row['index']==q['index'] and row['split']=='validation' and row['game_sha256']==p.digest(p.canon(q)) and row['history_sha256']==p.digest(p.canon(q['moves'][:row['ply']])) and row['id']==p.digest(p.canon([row['game_sha256'],row['ply'],row['canonical_sha256']])),'exact replay projection identity')
 return {**{k:row[k]for k in c.ROW_FIELDS-{'game_moves_sha256'}},'game_moves_sha256':p.digest(p.canon(q['moves']))}

def output_row(r,ordinal,full_moves,fen):
 hist=full_moves[:r['ply']];p.need(p.digest(p.canon(hist))==r['history_sha256'] and p.digest(p.canon(full_moves))==r['game_moves_sha256'],'exact frozen history digest')
 return dict(id=r['id'],ordinal=ordinal,game_id=r['game_sha256'],game_index=r['index'],game_moves_sha256=r['game_moves_sha256'],canonical_sha256=r['canonical_sha256'],history_sha256=r['history_sha256'],true_fen=fen,history_moves=hist)

def source_run(root,a,m,parallel,digest,known,holdout,plan,pins,paths,review_sha,lease,binding):
 mode=a.mode;space=p.source_space;out=p.out_dir(root,p.SOURCE_OUT,mode)
 expected={f'RAW-{b:06d}.json.gz'for b in range(0,c.ATTEMPTS,BATCH)}
 p.need(all(f.name in expected|SOURCE_FIXED or f.name.startswith('LEASE-')for f in out.iterdir()),'unexpected source artifact before compute')
 p.need(mode!='execute'or not (out/'SOURCE-REPORT.json').exists(),'terminal source immutable; verify-only')
 used=p.used_bytes(out);p.need(p.memory_safe()and (mode=='verify' or space(out,used,0,initial=True)),'source initial/remaining hard floor/memory')
 lease_key=None
 if mode=='execute':lease_key=p.record_lease(out,lease,mode,space)
 leases=p.historical_leases(out,'source_generate',binding)
 p.need(leases,'generation lease evidence missing')
 fam=m.book(root);seen=set();jobs=[]
 for i in range(c.SEED,c.SEED+c.ATTEMPTS):
  op=m.opening(i,fam[(i-c.SEED)%len(fam)],digest,lambda k:known(k)or k in holdout,seen,True)
  jobs.append(dict(index=i,moves_uci=op['moves_uci'],opening_key=op['opening_key'],suffix_keys=op['suffix_keys']))
 contract=dict(schema=SOURCE_SCHEMA,run=c.RUN,scope='DEV_REFERENCE_ONLY',source_plan_sha256=p.sha(p.safe_rel(root,a.plan)),source_review_sha256=review_sha,static_review_sha256=p.sha(paths['static_review']),code_pins_sha256=p.digest(p.canon(pins)),full_prior_exclusion_manifest_sha256=plan['full_prior_exclusion_manifest_sha256'],normal_receipt_sha256=plan['normal_receipt_sha256'],special_receipt_sha256=plan['special_receipt_sha256'],seed=c.SEED,attempts=c.ATTEMPTS,requested=768,train_rows=0,test_rows=0,jobs_sha256=p.digest(p.jl(jobs)),gen13_sha256=p.PIN_EXTRA['gen17-recovery/gen13-c0.bnn'],canonical_equivalence='opening_keys pinned',selection='representative one per game, fixed six exact quotas; hash whole moves/prefix/position, no raw score inputs',whole_path_exclude_start_ply=10,score_blind_freeze_before_labels=True,all_available_prior_whole_paths_excluded=True,no_replacements=True,no_old_ref_reuse=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,production_approved=False,champion_approved=False)
 p.immutable(out,'SOURCE-PLAN.json',p.safe_rel(root,a.plan).read_bytes(),mode,space);p.immutable(out,'PRIOR-EXCLUSION-MANIFEST.json',p.canon(plan['full_prior_exclusion_manifest'])+b'\n',mode,space)
 p.need(p.sha(out/'PRIOR-EXCLUSION-MANIFEST.json')==plan['full_prior_exclusion_manifest_sha256'],'exact full prior manifest artifact')
 p.immutable(out,'CONTRACT.json',p.canon(contract)+b'\n',mode,space);p.immutable(out,'JOBS.jsonl',p.jl(jobs),mode,space)
 cmd=[str(root/'gen17-night/selfplay_equalgame_scout_realized_noteacher'),'--eval-file',str(root/'gen17-recovery/gen13-c0.bnn'),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5']
 p.need(all(f.name in expected for f in out.glob('RAW-*')),'unexpected source raw batch')
 pool=[];full_moves={};position_fens={};counts=collections.Counter();nodes=0;t=time.monotonic();missing=False;wave={}
 for b in range(0,len(jobs),BATCH):
  p.validate_lease(lease,'source_generate'if mode=='execute'else 'source_reconstruct',binding);p.need(p.memory_safe(),'source replay/compute memory gate')
  name=f'RAW-{b:06d}.json.gz';f=out/name;sub=jobs[b:b+BATCH];inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in sub).encode()
  if f.exists():
   p.need(not missing,'noncontiguous source raw artifacts');rec=p.decode_raw(f.read_bytes());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode()
  else:
   missing=True;p.need(mode=='execute' and time.monotonic()-t<3600 and p.memory_safe(),'root lease/wall/memory gate')
   p.validate_lease(lease,'source_generate',binding)
   if b not in wave:
    starts=list(range(b,min(len(jobs),b+4*BATCH),BATCH));p.need(all(not (out/f'RAW-{k:06d}.json.gz').exists()for k in starts),'noncontiguous before wave')
    p.need(space(out,p.used_bytes(out),len(starts)*2**20)and nodes+sum(len(jobs[k:k+BATCH])for k in starts)*(300*2500+20000)<=c.ATTEMPTS*(300*2500+20000),'4x pending storage/node reserve')
    remaining=min(3600-(time.monotonic()-t),(p.parse_utc(lease['expires_utc'])-p.now_utc()).total_seconds());p.need(remaining>1,'source deadline')
    inputs=[''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in jobs[k:k+BATCH]).encode()for k in starts]
    wave=dict(zip(starts,parallel.parallel_wave(cmd,inputs,timeout=min(90,remaining))))
   raw,err=wave.pop(b);rec=dict(batch=b,cmd=cmd,input_sha256=p.digest(inp),raw_stdout_sha256=p.digest(raw),stderr_sha256=p.digest(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),source_binary_sha256=p.PIN_EXTRA['gen17-night/selfplay_equalgame_scout_realized_noteacher'],exit=0,lease_sha256=lease_key)
  expected_rec=dict(batch=b,cmd=cmd,input_sha256=p.digest(inp),raw_stdout_sha256=p.digest(raw),stderr_sha256=p.digest(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),source_binary_sha256=p.PIN_EXTRA['gen17-night/selfplay_equalgame_scout_realized_noteacher'],exit=0,lease_sha256=rec.get('lease_sha256'))
  p.need(rec==expected_rec and rec['lease_sha256']in leases and len(raw)<=2**20 and len(err)<=65536,'raw receipt identity/lease mismatch')
  rs=list(map(json.loads,raw.splitlines()));p.need([q['index']for q in rs]==[j['index']for j in sub],'raw source ordering')
  for q,j in zip(rs,sub):
   stats=q['stats'];p.need(type(stats['nodes_fast'])is int and type(stats['nodes_scout'])is int and type(stats['searches_fast'])is int and 0<=stats['nodes_scout']<=20000 and 0<=stats['searches_fast']<=300 and 0<=stats['nodes_fast']<=2500*stats['searches_fast'] and len(q['moves'])<=300,'source actual telemetry bounds')
   status,rows=m.replay(q,j['moves_uci'],digest,known,holdout);counts[status]+=1;nodes+=stats['nodes_fast']+stats['nodes_scout'];p.need(0<=nodes<=c.ATTEMPTS*(300*2500+20000),'real node cap')
   for r in rows:
    x=project(r,q);p.need(status=='complete'and x['id']not in position_fens,'source eligible rows unique complete game');pool.append(x);position_fens[x['id']]=r['fen'];full_moves[x['index']]=q['moves']
  p.immutable(out,name,p.encode_raw(rec),mode,space)
  if mode=='execute'and b%320==0:print('attempts',b+len(sub),'counts',dict(counts),flush=True,file=sys.stderr)
 p.validate_lease(lease,'source_generate'if mode=='execute'else 'source_reconstruct',binding)
 p.need(sum(counts.values())==c.ATTEMPTS,'all source attempts accounted')
 try:selected=c.freeze(pool,c.QUOTAS);status='REFERENCE_SOURCE_REVIEW_PENDING'
 except ValueError as exc:
  if str(exc).startswith('fixed representative quota shortage:'):selected=[];status='REFERENCE_SOURCE_BLOCK'
  else:raise
 rows=[output_row(r,i,full_moves[r['index']],position_fens[r['id']])for i,r in enumerate(selected)]
 p.need(all(set(r)==p.IDENTITY_FIELDS for r in rows),'frozen output schema')
 # Count all candidate supply without including labels/results; no phase/STM fallback.
 cells=collections.Counter((r['phase'],r['stm'])for r in pool);selected_cells=collections.Counter((r['phase'],r['stm'])for r in selected)
 p.immutable(out,'FROZEN-REQUESTS.jsonl',p.jl(rows),mode,space)
 report=dict(schema='AG05_DIFF_V3_FRESH_SOURCE_REPORT_V1',run=c.RUN,status=status,attempts=c.ATTEMPTS,actual_nodes=nodes,game_counts=dict(counts),source_eligible_candidates=len(pool),candidate_cells={'|'.join(k):v for k,v in sorted(cells.items())},frozen_requested=768,rows=len(rows),selected_cells={'|'.join(k):v for k,v in sorted(selected_cells.items())},distinct_games=len({r['game_index']for r in rows}),distinct_raw_game_ids=len({r['game_id']for r in rows}),distinct_full_moves=len({r['game_moves_sha256']for r in rows}),distinct_canonical=len({r['canonical_sha256']for r in rows}),contract_sha256=p.sha(out/'CONTRACT.json'),frozen_requests_sha256=p.sha(out/'FROZEN-REQUESTS.jsonl'),ordered_frozen_ids_sha256=p.digest(p.canon([r['id']for r in rows])+b'\n'),source_plan_sha256=contract['source_plan_sha256'],full_prior_exclusion_manifest_sha256=contract['full_prior_exclusion_manifest_sha256'],score_blind_freeze_before_labels=True,all_available_prior_whole_paths_excluded=True,no_replacements=True,reference_only=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,production_approved=False,champion_approved=False)
 if status=='REFERENCE_SOURCE_REVIEW_PENDING':p.need(report['rows']==report['distinct_games']==report['distinct_raw_game_ids']==report['distinct_full_moves']==report['distinct_canonical']==768 and selected_cells==c.QUOTAS,'exact 768 freeze')
 p.immutable(out,'SOURCE-REPORT.json',p.canon(report)+b'\n',mode,space)
 print(json.dumps(dict(report,source_run=c.RUN,source_artifact_hashes=p.receipt_keys(out,expected|SOURCE_FIXED),producer_reconstruction=mode=='verify',independent_replay=False),sort_keys=True))

def run(a):
 root=a.root.resolve(strict=True)
 if a.mode=='preflight':print(json.dumps(p.storage_snapshot(root),sort_keys=True));return
 pins=p.load_pins(root);paths=get_paths(root,a);review=p.json_file(root,paths['static_review']);claude=p.claude_root_review(p.json_file(root,paths['claude_review']));p.validate_review(review,'pipeline_static',pins,{})
 require_prior_receipt_scope(paths)
 initial_bind={k+'_sha256':p.sha(paths[k])for k in ('r2_review','r2_receipt','r2_proof','normal_receipt','special_receipt','claude_review','static_review','whole_path_coverage')}
 stage='prior_plan'if a.mode=='plan'else 'source_generate'if a.mode=='execute'else 'source_reconstruct'
 lease=p.json_file(root,paths['lease']);review_sha=None;binding=initial_bind
 if a.mode!='plan':
  p.need(a.plan and a.source_review,'frozen prior plan and AG07 review required');plan_file=p.safe_rel(root,a.plan);review_file=p.safe_rel(root,a.source_review);review_sha=p.sha(review_file)
  source_bind=dict(initial_bind,source_plan_sha256=p.sha(plan_file));p.validate_review(p.json_file(root,review_file),'source_plan',pins,source_bind);binding=dict(source_bind,source_review_sha256=review_sha)
 p.validate_lease(lease,stage,binding)
 if a.mode=='execute':p.need(not (root/p.SOURCE_OUT/'SOURCE-REPORT.json').exists(),'terminal source immutable: use verify')
 p.need(p.memory_safe()and(a.mode=='verify'or p.source_space(root,0,0,initial=True)),'before-source full path storage/memory gate')
 m,parallel,digest,known,holdout,computed=load_prior_stage(root,paths,pins)
 p.validate_lease(lease,stage,binding)
 if a.mode=='plan':print(json.dumps(computed,sort_keys=True));return
 frozen=p.json_file(root,a.plan);p.need(frozen==computed,'exact prior plan changed since independent review')
 # Verify stage references generate binding; reconstruct lease is separate, never recorded as a generator.
 source_run(root,a,m,parallel,digest,known,holdout,computed,pins,paths,review_sha,lease,binding)

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',required=True,type=Path);parser.add_argument('--mode',choices=('preflight','plan','execute','verify'),required=True)
 for k in ('r2-review','r2-receipt','r2-proof','normal-receipt','special-receipt','claude-review','static-review','whole-path-coverage','lease','plan','source-review'):parser.add_argument('--'+k,type=Path)
 a=parser.parse_args()
 if a.mode!='preflight':p.need(all(getattr(a,k)for k in ('r2_review','r2_receipt','r2_proof','normal_receipt','special_receipt','claude_review','static_review','whole_path_coverage','lease')),'all exact prerequisite files required')
 def stop(*_):raise KeyboardInterrupt('source deadline/stop')
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(5400)
 try:run(a)
 finally:signal.alarm(0)
if __name__=='__main__':main()
