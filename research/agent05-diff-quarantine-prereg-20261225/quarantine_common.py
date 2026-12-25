"""Distinct quarantine stage schema/helpers. No actual lease/review creation or source."""
import datetime as dt
import collections
import json
import re
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'agent05-differential-fallback'))
import pipeline_common as p

RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SEED=2600950000;ATTEMPTS=6000
PACKAGE='day25-expansion/agent05-differential-quarantine-prereg'
OUT='day25-expansion/agent05-v3-diff-quarantine-raw'
CONTRACT_SHA='90da048895424549166f82becab7d19b907a4d91fb0f51378f7e096f490fa231'
OLD_PINS_SHA='813ef75c8d69e13cc9ed9aac7eefcc3493665863455ce1ed784f5284260637ef'
E098_RECEIPT_SHA='8ed704a8ffa57456f5902b0f0a77a3379d7305e12271897c15a747bb2c53d739'
E098_REPORT_SHA='752cd098d0079fb30590c265f279e8ceb7987224325bd25615955dfd4af11451'
SEED_RESERVATION_SHA='1354585a87fe1c99ae2d3b506c3995573f6b02f91a4721ef7d758fa2fd29f3ee'
METADATA_FLOOR='day25-expansion/agent05-quarantine-remaining-scopes/OTHER-SCOPES-METADATA.json'
METADATA_FLOOR_SHA='ae8cfd6ed843a938ea370f03d6103e3b5786c6ef403e2339c9c7fa2306211ee4'
BROAD_METADATA='day25-expansion/agent05-quarantine-outer-inventory/OUTER-METADATA-DRAFT.json'
BROAD_METADATA_SHA='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd'
BROAD_ROLE_DELTA='day25-expansion/agent05-quarantine-outer-inventory/OUTER-ROLE-DELTA.json'
BROAD_ROLE_DELTA_SHA='425d6976230f504dc320d595a564dcbd3a41d2899df06a0dccffa5b96d404d9b'
BROAD_PATHS_SHA='a18993bfd6015b083d5d1d25b4728c68ad3ca90273e0d614d66453dd2904205d'
ADD_ROOT='day25-expansion/agent05-quarantine-outer-inventory'
ORIGINAL_HASH_LEDGER=ADD_ROOT+'/OUTER-HASH-COMPOSITION-INDEPENDENT.json'
ORIGINAL_HASH_LEDGER_SHA='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5'
ADD_LEDGER=ADD_ROOT+'/OUTER-ADDITIVE-MANDATORY-LEDGER.json'
ADD_LEDGER_SHA='83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac'
ADD_PATHS_SHA='3fb9cf937ceed7404df934229e7c6944381308f9fda61c07b2b816d427df541d'
ADD_FILES_SHA='1f9e22e36658debf6f8c717f4487aad99356561215ba8df73ae6973f35cb0805'
ADD_META_PINS={
 'HASH-B4-PLAN.json':'b0188f2a22ba75f1d5ed229048f09cd73b03f37c725931e676a897aa89e92b4a',
 'hash_b4.py':'fc2a43ad7a0ce80ffa800c5c780c4d970af1413d0a3676593c051fc76de024ef',
 'HASH-B5-PLAN.json':'1bc897f02f3bb30b1c16445794a1636288f2e6875cce1c94f04be2053f41d8fe',
 'hash_b5.py':'09a3f4d77c9faace2610b918f2f52d7e68d646ac549f46b7c697d44f4eb82b4f',
 'HASH-B6-PLAN.json':'e9fb1836384aeab9a99ec58267a1bcad1c3ed8a4076794ddcb2f39af42a53f65',
 'hash_b6.py':'ce7f318cfee95ee64db4df5230946b9e575c4462809244556403e092f3ec61da',
 'HASH-B7-PLAN.json':'b65a02aa31ac919f4ea2153483debf3e079f46f0c7d8783ca288c6625ddd855c',
 'hash_b7.py':'fae0ce4c9a02e67a23c2c7a12ef186f4425162c2abfdf85140c8f1569c43818e',
 'OUTER-157-ROLE-EVIDENCE-DRAFT.json':'a4c74cc146a592156a4268d9a526d8da5cbb4678498c8809efd42f56ef40c039',
 'B4-REVIEW-97-ROLE-DRAFT.json':'d754be485c12a0a02bf1ba5a746d3db4bc674a65c72bcc582b4b64c7ac18a8f5',
 'B7-DIRECT-COPY-BYTE-LINK-PROOF.json':'ccbcb1a865c2fac01f816a9ea8005ec8741ad9323eeef86d2661256d6d716d9d',
 'E112-B7-AG07-RETRY2-ACTUAL.json':'8cf13950b9b4fe26d364119ccb4e4c53b77cadc8cfbde56e86d05fabc04e8df7',
 'E110-TELEMETRY-AG07-RETRY-ACTUAL.json':'c30f1612330bc6f9695d21e152dc356d26fabd8c6fb2d7cad13c15a375484915',
 'E110-EARLY-MANIFEST-AG07-ACTUAL.json':'733e0aae16f71477aee962be839b5d917ab96066047060a26a2a5a21851cb46f',
}

AG04_PARTIAL_COMMIT='a0e607a0bb83233c10382a95d79578564e8b36cf';AG04_PARTIAL_DIR='day25-expansion/agent04-fullpath-join'
AG04_PARTITION_PINS={AG04_PARTIAL_DIR+'/partial_pathjoin.py':'a16fbbf125e3775da1acb5686f9ca5f6dec8254a01eed37d5dc11131b1a5d742',AG04_PARTIAL_DIR+'/pathjoin_stream.py':'2e0cd349df2dee0946bf1fc271b33e9e5901278b35c5d0be7c833778a8e509e2',AG04_PARTIAL_DIR+'/pathjoin.cpp':'ac70f2327d4f8f7e9ba451809ce897f393270ea1c2577beba3cd562af03ee190','gen17-night/selfplay_equalgame_scout_realized_noteacher.cpp':'ccc4a5ccbd82bc8aba98d6682d668bf9d6546b59d514fa1b0e9a3d0054403517'}
COMPLETE_SCOPE='gen17-night/shard-*';PARTIAL_SCOPE='gen17-night/reportless-3-available-raw'
PARTIAL_DIRS={'gen17-night/shard-244535600-2400-40000':(244535600,244538000),'gen17-night/shard-244540400-2400-40000':(244540400,244542800),'gen17-night/shard-244705280-2400-40000':(244705280,244707680)}
PARTIAL_STDERR={f'gen17-night/shard-244535600-2400-40000/worker{i}.stderr'for i in (0,2,4,6)}
MISSING_PARTIAL_ARTIFACTS=sorted(f'{d}/{n}'for d in PARTIAL_DIRS for n in ('REPORT.json','games-complete.jsonl'))
SOURCE_CAP=24*2**20;JOIN_CAP=16*2**20;LABEL_CAP=8*2**20;CUSHION=16*2**20;TRAIN_FLOOR=3017867264
INITIAL_MIN=TRAIN_FLOOR+SOURCE_CAP+JOIN_CAP+LABEL_CAP+CUSHION
STAGES={'prior_plan','raw_generate','raw_reconstruct','freeze_after_join'}

def pins(root):
 old=p.load_pins(root);p.need(p.digest(p.canon(old))==OLD_PINS_SHA,'old blocked pipeline pins changed')
 new={PACKAGE+'/'+n:p.sha(p.safe_rel(root,PACKAGE+'/'+n))for n in ('CONTRACT.json','quarantine_common.py','quarantine_raw_source.py','quarantine_freeze_guard.py')}
 p.need(new[PACKAGE+'/CONTRACT.json']==CONTRACT_SHA,'distinct prereg changed')
 floor=p.safe_rel(root,METADATA_FLOOR);p.need(p.sha(floor)==METADATA_FLOOR_SHA,'other-scope metadata floor changed');new[METADATA_FLOOR]=METADATA_FLOOR_SHA
 for rel,h in {BROAD_METADATA:BROAD_METADATA_SHA,BROAD_ROLE_DELTA:BROAD_ROLE_DELTA_SHA,ORIGINAL_HASH_LEDGER:ORIGINAL_HASH_LEDGER_SHA,ADD_LEDGER:ADD_LEDGER_SHA,**{ADD_ROOT+'/'+k:v for k,v in ADD_META_PINS.items()}}.items():p.need(p.sha(p.safe_rel(root,rel))==h,'immutable broader metadata floor '+rel);new[rel]=h
 for rel,h in AG04_PARTITION_PINS.items():p.need(p.sha(p.safe_rel(root,rel))==h,'immutable AG04 partition/source pin '+rel)
 return dict(sorted({**old,**new,**AG04_PARTITION_PINS}.items()))
def review(stage,code,bind):
 p.need(stage in ('pipeline_static','known_plan','freeze_join') and all(p.hexdigest(v)for v in code.values())and all(p.hexdigest(v)for v in bind.values()),'review stage/pins')
 return dict(schema='AG05_AG07_DIFF_QUARANTINE_REVIEW_V1',run=RUN,stage=stage,reviewed_by='AG07',substantive_independent_review_pass=True,pins=code,bindings=bind,quarantine_source_distribution_distinct=True,original_pre_generation_contract_remains_blocked=True,training_authorized=False,global_historical_clearance=False)
def check_review(doc,stage,code,bind):p.need(doc==review(stage,code,bind),'exact distinct independent AG07 review required')
def concept(doc):
 expected=dict(schema='AG05_DIFF_QUARANTINE_ROOT_CONCEPTUAL_REVIEW_V1',run=RUN,repository='Cola968/blackthink',issue=57,claude_comment_id=doc.get('claude_comment_id'),reviewed_by='Ram Dotman',root_decision='PROCEED_QUARANTINE_REFERENCE_ONLY',original_pre_generation_contract_remains_blocked=True,quarantine_source_distribution_distinct=True,ag04_ag07_concept_review_sound=True,training_authorized=False)
 p.need(type(doc.get('claude_comment_id'))is int and doc['claude_comment_id']>0 and doc==expected,'root conceptual review actual Claude reference')
def lease_doc(stage,bind,lease_id,issued,expires):
 p.need(stage in STAGES and isinstance(lease_id,str)and lease_id.startswith('DOT-') and 0<(expires-issued).total_seconds()<=5400 and issued.utcoffset()==expires.utcoffset()==dt.timedelta(0)and all(p.hexdigest(v)for v in bind.values()),'lease scope/time')
 return dict(schema='AG05_DIFF_QUARANTINE_ROOT_LEASE_V1',run=RUN,stage=stage,lease_id=lease_id,issued_utc=issued.isoformat(),expires_utc=expires.isoformat(),coordinator='Ram Dotman',exclusive_heavy=True,no_other_heavy_jobs=True,bindings=bind,raw_quarantine_only=stage!='freeze_after_join',labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def check_lease(doc,stage,bind,historical=False,now=None):
 issued=p.parse_utc(doc.get('issued_utc'));expiry=p.parse_utc(doc.get('expires_utc'));p.need(doc==lease_doc(stage,bind,doc.get('lease_id'),issued,expiry),'exact root quarantine lease required')
 if not historical:p.need(issued<=(now or p.now_utc())<expiry,'lease expired/not yet valid')
def space(path,used=0,add=0,initial=False):
 snap=p.storage_snapshot(path);p.need(0<=used<=SOURCE_CAP and 0<=add and used+add<=SOURCE_CAP,'source cap');base=snap['floor']+snap['reserve']+snap['margin'];full=snap['source_full_reserve']
 return snap['free']>=max(base+max(SOURCE_CAP-used,full if initial else 0),TRAIN_FLOOR+SOURCE_CAP-used+JOIN_CAP+LABEL_CAP+CUSHION)
def validate_seed_reservation(doc,registry,registry_sha):
 expected=dict(schema='AG05_DIFF_QUARANTINE_ROOT_SEED_RESERVATION_V1',run=RUN,seed_start=SEED,seed_end_exclusive=SEED+ATTEMPTS,registry_revision=doc.get('registry_revision'),registry_commit_sha=doc.get('registry_commit_sha'),registry_artifact_path=doc.get('registry_artifact_path'),registry_artifact_sha256=registry_sha,reservation_job_id=doc.get('reservation_job_id'),reviewed_by='Ram Dotman',no_overlap_confirmed=True,scope='DRAFT_ONLY_RAW_QUARANTINE',source_generation_authorized=False,original_pre_generation_contract_remains_blocked=True)
 p.need(doc==expected and type(doc['registry_revision'])is int and doc['registry_revision']>=140 and isinstance(doc['registry_commit_sha'],str)and re.fullmatch('[0-9a-f]{40}',doc['registry_commit_sha']) and isinstance(doc['registry_artifact_path'],str)and isinstance(doc['reservation_job_id'],str)and bool(doc['reservation_job_id'])and p.hexdigest(registry_sha),'exact root draft-only seed receipt')
 p.need(registry.get('schema')==1 and registry.get('revision')==doc['registry_revision'] and registry.get('dispatcher')=='Ram Dotman' and isinstance(registry.get('jobs'),list),'actual coordinator registry revision')
 matches=[j for j in registry['jobs']if j.get('id')==doc['reservation_job_id']];p.need(len(matches)==1,'unique actual registry reservation entry');job=matches[0];cfg=job.get('config',{})
 p.need(job.get('status')in ('blocked','queued','planned','reserved','draft') and (job.get('run_id')==RUN or cfg.get('source_run')==RUN)and cfg.get('seed_start')==SEED and cfg.get('seed_end_exclusive')==SEED+ATTEMPTS and cfg.get('seed_scope')=='DRAFT_ONLY_RAW_QUARANTINE'and cfg.get('source_generation_authorized')is False,'registry entry exact non-running draft reservation')
 for j in registry['jobs']:
  if j is job:continue
  c=j.get('config',{});lo=c.get('seed_start');hi=c.get('seed_end_exclusive')
  if type(lo)is int and type(hi)is int:p.need(lo<hi and (hi<=SEED or lo>=SEED+ATTEMPTS),'overlapping typed seed range in coordinator register')
 return doc

def seed_reservation(root,path):
 receipt=p.safe_rel(root,path);p.need(p.sha(receipt)==SEED_RESERVATION_SHA,'exact root Rev143 draft reservation receipt pin');doc=p.json_file(root,receipt);f=p.safe_rel(root,doc.get('registry_artifact_path'));reg=p.json_file(root,f);validate_seed_reservation(doc,reg,p.sha(f));return dict(seed_reservation_sha256=p.sha(receipt),registry_artifact_sha256=p.sha(f),registry_revision=reg['revision'],registry_commit_sha=doc['registry_commit_sha'],reservation_job_id=doc['reservation_job_id'],scope='DRAFT_ONLY_RAW_QUARANTINE')

def validate_partition_metadata(meta):
 p.need(meta.get('complete_report_files')==4470 and meta.get('partial_path_files')==27 and meta.get('partial_nonpath_files')==4 and meta.get('complete_report_counts')==dict(shards=432,worker_files=3174,attempts=528440,complete=184819) and meta.get('partial_planned_jobs')==7200 and meta.get('all_gen17_relative_path_partition_metadata_valid')is True and meta.get('full_complete_report_replay')is False and meta.get('alias_classification',{}).get('alias_dedupe_authorized')is False and meta.get('alias_classification',{}).get('partial_path_aliases_no_dedupe')is True,'exact complete+partial metadata partition; no actual replay or dedupe')
 return meta

def partition_metadata(root,complete,partial):
 """Pinned AG04 metadata-only adapter. Called only under eventual prior-plan lease.
 Never runs native historical replay. Original standalone complete/full-prior gate unchanged.
 """
 for rel,h in AG04_PARTITION_PINS.items():p.need(p.sha(p.safe_rel(root,rel))==h,'immutable partition/source pin '+rel)
 sys.path.insert(0,str(root/AG04_PARTIAL_DIR));import partial_pathjoin as adapter
 p.need(Path(adapter.__file__).resolve()==root/AG04_PARTIAL_DIR/'partial_pathjoin.py' and Path(adapter.base.__file__).resolve()==root/AG04_PARTIAL_DIR/'pathjoin_stream.py','exact partial and complete metadata adapter import')
 return validate_partition_metadata(adapter.partition_metadata(root,complete,partial,SEED,ATTEMPTS,True))

def partial_policy_document(bind):
 keys={'historical_inventory_sha256','complete_gen17_manifest_sha256','partial_gen17_manifest_sha256','gen17_partition_metadata_sha256'}
 p.need(set(bind)==keys and all(p.hexdigest(v)for v in bind.values()),'partial policy exact prior inventory/partition bindings')
 return dict(schema='AG05_DIFF_QUARANTINE_ROOT_PARTIAL_SCOPE_POLICY_V1',source_run=RUN,reviewed_by='Ram Dotman',scope='DRAFT_RAW_QUARANTINE_ONLY',bindings=bind,missing_report_and_complete_paths=MISSING_PARTIAL_ARTIFACTS,planned_job_openings=7200,all_planned_job_prefixes_pre_source_exclusion_required=True,partial_extant_worker_paths_join_before_first_freeze=True,missing_worker_suffixes_unknown=True,planned_attempts_are_not_actual_attempts=True,planned_attempts_terminal_complete=False,all_available_scope_join_required_before_freeze=True,original_pre_generation_contract_remains_blocked=True,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)

def validate_partial_policy(doc,bind):p.need(doc==partial_policy_document(bind),'exact root partial available-only scope policy; no source or historical completion')

def replay_planned_prefixes(jobs,lo,hi,expected_balance,digest):
 """Actual future planned opening proof only, no raw worker history, no missing-game inference.
 Synthetic fixtures may use a tiny range; production wrapper below fixes all 3 x 2400.
 """
 import chess
 p.need(type(lo)is int and type(hi)is int and lo<hi and isinstance(jobs,list)and len(jobs)==hi-lo,'exact planned job count/range')
 seen=set();keys=set();plies=occ=0;lens=collections.Counter()
 for row in jobs:
  p.need(isinstance(row,list)and len(row)==2,'planned job schema');idx,moves=row
  p.need(type(idx)is int and lo<=idx<hi and idx not in seen and isinstance(moves,list)and len(moves)in (11,12)and all(isinstance(u,str)for u in moves),'planned seed/prefix length/schema');seen.add(idx);lens[len(moves)]+=1
  board=chess.Board()
  for ply,u in enumerate(moves,1):
   p.need(not board.is_game_over(claim_draw=False),'planned opening continues after automatic terminal');board.push_uci(u);plies+=1
   if ply>=10:
    k=digest(board);p.need(p.hexdigest(k),'planned prefix canonical SHA');keys.add(k);occ+=1
 p.need(seen==set(range(lo,hi))and dict(lens)==expected_balance,'exact planned seed and opening balance')
 return keys,dict(planned_jobs=len(jobs),planned_opening_plies=plies,suffix_occurrences=occ,length_counts={str(k):v for k,v in sorted(lens.items())})

def partial_planned_prefixes(root,inventory_path,summary,digest):
 inv=p.json_file(root,inventory_path);ref=[x for x in inv['scope_manifests']if x['scope']==PARTIAL_SCOPE];p.need(len(ref)==1,'exact one partial scope');ref=ref[0]
 f=p.safe_rel(root,ref['path']);p.need(p.sha(f)==ref['sha256']==summary['gen17_partition']['partial_gen17_manifest_sha256'],'exact partial manifest bytes')
 partial=p.json_file(root,f);raw={x['path']:x for x in partial['files']};keys=set();stats=[];total_jobs=total_plies=total_occ=0
 p.need({x['directory']for x in partial['shards']}==set(PARTIAL_DIRS),'exact three declared partial directories')
 for d,(lo,hi)in sorted(PARTIAL_DIRS.items()):
  ref_j=raw[d+'/jobs.json'];j=p.safe_rel(root,ref_j['path']);p.need(j.stat().st_size==ref_j['bytes']and p.sha(j)==ref_j['sha256'],'exact planned job file bytes')
  k,r=replay_planned_prefixes(p.json_file(root,j),lo,hi,{11:1200,12:1200},digest);keys.update(k);total_jobs+=r['planned_jobs'];total_plies+=r['planned_opening_plies'];total_occ+=r['suffix_occurrences']
  stats.append(dict(directory=d,jobs_path=ref_j['path'],jobs_sha256=ref_j['sha256'],jobs_bytes=ref_j['bytes'],seed_start=lo,seed_end_exclusive=hi,unique_suffix_keys=len(k),**r))
 p.need((total_jobs,total_plies,total_occ)==(7200,82800,18000),'exact aggregate planned opening-prefix proof')
 proof=dict(schema='AG05_QUARANTINE_PARTIAL_PLANNED_PREFIX_PROOF_V1',source_run=RUN,partial_gen17_manifest_sha256=ref['sha256'],shards=stats,planned_job_openings_replayed=total_jobs,planned_opening_plies_replayed=total_plies,planned_suffix_occurrences=total_occ,unique_suffix_keys=len(keys),suffix_keys_sha256=p.digest(p.canon(sorted(keys))+b'\n'),suffix_min_ply=10,all_planned_job_prefixes_including_missing_worker_cases=True,planned_attempts_are_not_actual_attempts=True,actual_missing_worker_ids_unknown_before_join=True,partial_worker_raw_paths_replayed=False,missing_worker_suffixes_unknown=True,global_historical_clearance=False)
 return keys,proof

def required_historical_candidates(root,partition_refs=None):
 floor=p.json_file(root,p.safe_rel(root,METADATA_FLOOR));p.need(p.sha(root/METADATA_FLOOR)==METADATA_FLOOR_SHA and floor.get('full_scope_complete')is False,'metadata floor not pass')
 expected={}
 if partition_refs is None:
  # Preserve strict old behavior whenever the exact separate partition is not provided.
  mandatory=set(p.mandatory_raw_inventory(root))
 else:
  # Production caller obtains this exact partition only via pinned AG04 metadata and the independent review below.
  mandatory=set(partition_refs)
  for dirname in ('gen17-night','day25-expansion'):
   for pat in ('*worker*.jsonl','games-complete.jsonl','COMPLETE-GAMES.jsonl'):
    for f in (root/dirname).rglob(pat):p.need(f.is_file()and not f.is_symlink(),'historical candidate path');mandatory.add(str(f.relative_to(root)))
  # No wildcard omissions: only the six specifically absent partial REPORT/complete paths are exempt,
  # and none can appear without invalidating the exact AG04 partition metadata.
  p.need(all(not(root/x).exists()for x in MISSING_PARTIAL_ARTIFACTS),'unexpected partial completion artifact; new exact refreeze required')
 for s in floor['scopes'].values():
  for x in s['files']:
   old=expected.setdefault(x['path'],x.get('existing_manifest_sha256'));p.need(old==x.get('existing_manifest_sha256'),'metadata floor pin conflict')
 required=set(expected)|mandatory
 # Named source roots and broad path-bearing candidates, metadata only. An independent reviewer must additionally discover any other available raw scopes.
 for base in ('gen17-night','gen17-gpu-prep','gen17-quality','gen17-recovery','day25-expansion','compute-coordinator-20261225','bt-feature-audit','blackthink-audit'):
  d=root/base
  if not d.exists():continue
  for f in d.rglob('*'):
   if not f.is_file():continue
   rel=str(f.relative_to(root));n=f.name.lower()
   if rel.startswith(OUT+'/'):continue
   hard=(n.endswith('.pgn')or n.endswith('games.tsv')or n.endswith('moves.tsv')or n=='openings.tsv'or ('openings' in n and f.suffix=='.jsonl')or n in ('games-complete.jsonl','complete-games.jsonl')or ('worker' in n and f.suffix=='.jsonl')or('/gworker' in rel and n=='raw.jsonl')or('shard-'in rel and n=='jobs.json')or any(rel.startswith('day25-expansion/'+d+'/')and n.startswith('raw-')for d in ('agent05-fresh-source-small','agent05-v3-normal','agent05-v3-special')))
   candidate=hard or n in ('raw.jsonl','jobs.jsonl','jobs.json','holdout.jsonl')or f.suffix.lower()=='.epd'or('game'in n and f.suffix in('.jsonl','.tsv','.json'))or('opening'in n and f.suffix in('.jsonl','.tsv','.json'))
   if candidate:required.add(rel)
   if hard:mandatory.add(rel)
 for rel in required:p.need(p.safe_rel(root,rel).is_file(),'available metadata floor file missing '+rel)
 return required,mandatory,expected

def validate_inventory_classifications(classifications,required,raw,scopes,mandatory,strict_replay=frozenset(),strict_support=frozenset(),path_required=frozenset()):
 p.need(isinstance(classifications,dict)and set(classifications)==set(required),'independent inventory must classify every exact required path')
 for rel,c in classifications.items():
  p.need(isinstance(c,dict)and p.hexdigest(c.get('sha256'))and type(c.get('bytes'))is int and c['bytes']>=0,'classification actual byte identity')
  role=c.get('role')
  if rel in strict_replay:p.need(role=='REPLAY_REQUIRED','exact GEN17 raw/job/complete path must replay, not support/alias')
  if rel in strict_support:p.need(role=='SUPPORT_METADATA','known GEN17 report/stderr is exact nonpath support')
  if rel in path_required:p.need(role in ('REPLAY_REQUIRED','ALIAS_PROOF_REQUIRED','PREFIX_PROOF_REQUIRED'),'path-bearing history cannot be arbitrary support metadata')
  if role=='NON_CHESS_METADATA':p.need(set(c)=={'role','scope','sha256','bytes','reason'} and c['scope']is None and rel not in mandatory and rel not in raw and isinstance(c['reason'],str)and bool(c['reason'].strip()),'mandatory/known history cannot be omitted as metadata')
  else:p.need(role in ('REPLAY_REQUIRED','ALIAS_PROOF_REQUIRED','PREFIX_PROOF_REQUIRED','SUPPORT_METADATA')and set(c)=={'role','scope','sha256','bytes'}and c['scope']in scopes and rel in scopes[c['scope']]and raw.get(rel)==(c['sha256'],c['bytes']),'classification must bind exact actual scoped bytes')
 p.need(mandatory.issubset(raw),'mandatory prior path coverage scope omitted')


def discover_broad_candidates(root,required):
 """Re-run the exact V2 stat/name discovery without reading ZIP members or raw content."""
 out=set(required)
 for d in sorted(root.iterdir()):
  if not d.is_dir()or not d.name.startswith(('blackthink','gen17','kaggle','bt-feature','compute-coord','day25')):continue
  for f in d.rglob('*'):
   if not f.is_file():continue
   rel=str(f.relative_to(root));n=f.name.lower();ext=f.suffix.lower()
   if rel in out or rel.startswith(OUT+'/')or rel.startswith('day25-expansion/agent05-quarantine-outer-inventory/')or rel.startswith('day25-expansion/agent05-quarantine-remaining-scopes/')or rel.startswith('day25-expansion/agent05-differential-quarantine-prereg/'):continue
   if rel.startswith('gen17-night/shard-'):
    if n in ('retained.jsonl','excluded.jsonl'):out.add(rel)
    continue
   if ext in ('.zip','.gz','.tgz','.tar','.7z','.xz','.zst','.btd','.epd','.pgn','.u64')or (ext in ('.json','.jsonl','.tsv','.txt','.csv')and any(v in n for v in ('fen','moves','positions','keys','holdout','path','openings','raw','games','sample'))):out.add(rel)
 for f in root.glob('*.zip'):
  if f.name.startswith(('GEN17','blackthink-')):out.add(f.name)
 return out

def broad_metadata_floor(root):
 """Exact metadata-only candidate floor and proposed role correction; not a clearance."""
 m=p.json_file(root,BROAD_METADATA);d=p.json_file(root,BROAD_ROLE_DELTA)
 p.need(p.sha(p.safe_rel(root,BROAD_METADATA))==BROAD_METADATA_SHA and p.sha(p.safe_rel(root,BROAD_ROLE_DELTA))==BROAD_ROLE_DELTA_SHA,'exact broad metadata/role-delta pins')
 p.need(m.get('schema')=='AG05_QUARANTINE_OUTER_METADATA_DRAFT_V2'and m.get('source_run')==RUN and m.get('status')=='BLOCK_METADATA_ONLY_UNREVIEWED'and m.get('actual_raw_sha_reverified')is False and m.get('global_historical_clearance')is False,'metadata draft not a clearance')
 paths=m['paths'];p.need(len(paths)==8869 and p.digest(p.canon(sorted(paths))+b'\n')==BROAD_PATHS_SHA,'fixed exact broader candidate floor')
 p.need(d.get('schema')=='AG05_OUTER_METADATA_ROLE_DELTA_V1'and d.get('base_metadata_sha256')==BROAD_METADATA_SHA and d.get('candidate_paths_sha256')==BROAD_PATHS_SHA and d.get('all_roles_proposed_not_reviewed')is True and d.get('remaining_review_required')==157,'exact broad role correction')
 corrected=d['changes'];p.need(len(corrected)==233 and set(corrected)<=set(paths)and sum(x['proposed_role']=='REPLAY_REQUIRED'for x in corrected.values())==227,'227 fixed explicit path role corrections')
 strict={k for k,x in corrected.items()if x['proposed_role']=='REPLAY_REQUIRED'}
 roles={};pins={}
 for rel,x in paths.items():
  f=p.safe_rel(root,rel);st=f.stat();p.need(f.is_file()and st.st_size==x['bytes']and st.st_mtime_ns==x['mtime_ns'],'broader metadata snapshot drift '+rel)
  if rel in corrected:p.need(x['proposed_role']==corrected[rel]['previous'],'broader role correction prior mismatch')
  roles[rel]=corrected.get(rel,x)['proposed_role'];pins[rel]=x.get('existing_sha256')
 return roles,pins,strict

def additive_floor(root,broad_roles):
 # Actual independent byte evidence only. Role and legal replay remain blocked.
 import importlib.util
 for rel,h in {ORIGINAL_HASH_LEDGER:ORIGINAL_HASH_LEDGER_SHA,ADD_LEDGER:ADD_LEDGER_SHA,**{ADD_ROOT+'/'+k:v for k,v in ADD_META_PINS.items()}}.items():
  p.need(p.sha(p.safe_rel(root,rel))==h,'exact additive metadata/code pin '+rel)
 orig=p.json_file(root,ORIGINAL_HASH_LEDGER);doc=p.json_file(root,ADD_LEDGER)
 p.need(orig.get('schema')=='AG05_OUTER_HASH_COMPOSITION_DRAFT_V1'and orig.get('actual_file_count')==8869 and orig.get('all_8869_independent_hashes_verified')is True and orig.get('all_prior_coverage_complete')is False and orig.get('files_sha256')==p.digest(p.canon(orig['files'])+b'\n'),'original8869 immutable independent hash ledger')
 o={z['path']:z for z in orig['files']};p.need(set(o)==set(broad_roles)and len(o)==8869 and all(z['independent_exact_file_digest_equality']is True for z in o.values()),'original candidate floor exact independently hashed paths')
 p.need(doc.get('schema')=='AG05_OUTER_ADDITIVE_MANDATORY_LEDGER_V1'and doc.get('source_run')==RUN and doc.get('status')=='INDEPENDENT_SCOPED_BYTE_EQUALITY_ROLE_AND_LEGAL_HISTORY_BLOCK'and doc.get('original_8869_composition_sha256')==ORIGINAL_HASH_LEDGER_SHA and doc.get('original_8869_files_sha256')==orig['files_sha256'] and doc.get('addendum_count')==5077 and doc.get('addendum_bytes')==546217563 and doc.get('addendum_ordered_paths_sha256')==ADD_PATHS_SHA and doc.get('addendum_files_sha256')==ADD_FILES_SHA==p.digest(p.canon(doc['files'])+b'\n')and doc.get('all_original_plus_addenda_count')==13946 and doc.get('all_original_plus_addenda_bytes')==7099006932 and doc.get('all_scoped_byte_digests_independently_verified')is True and doc.get('all_scoped_roles_independently_reviewed')is False and doc.get('all_prior_coverage_complete')is False and doc.get('global_historical_clearance')is False,'additive independent byte-only ledger; no role or history gate')
 a={z['path']:z for z in doc['files']};p.need(len(a)==5077 and not(set(a)&set(o))and p.digest(p.canon(sorted(a))+b'\n')==ADD_PATHS_SHA,'exact disjoint addendum paths')
 for rel,z in {**o,**a}.items():
  f=p.safe_rel(root,rel);p.need(z['independent_exact_file_digest_equality']is True and p.hexdigest(z['sha256'])and type(z['bytes'])is int and f.is_file()and f.stat().st_size==z['bytes'],'actual scoped byte ref size/identity '+rel)
 def module(name):
  f=p.safe_rel(root,ADD_ROOT+'/'+name+'.py');spec=importlib.util.spec_from_file_location('_ag05_additive_'+name,f);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
 plans={n:p.json_file(root,ADD_ROOT+'/HASH-B'+str(n)+'-PLAN.json')for n in (4,5,6,7)}
 expected={n:{z['path']for z in plans[n]['files']}for n in plans}
 bybatch={n:{rel for rel,z in a.items()if z['batch']==label}for n,label in ((4,'E109-B4'),(5,'E110-B5'),(6,'E111-B6'),(7,'E112-B7'))}
 p.need(expected==bybatch and tuple(len(expected[n])for n in (4,5,6,7))==(261,2384,11,37),'exact typed disjoint addendum batch plan refs')
 for n in plans:
  for x in plans[n]['files']:
   z=a[x['path']];p.need(z['bytes']==x['bytes']and (x.get('expected_sha256')is None or z['sha256']==x['expected_sha256']),'prior exact addendum plan byte pins')
 p.need(module('hash_b4').discover(root,set(o))==expected[4],'B4 exact finite linkage scope drift')
 p.need(module('hash_b5').discover(root,plans[5],set(o)|expected[4])==expected[5],'B5 exact numeric full raw scope drift')
 p.need(module('hash_b6').discover(root)==expected[6],'B6 exact finite sampled/label linkage scope drift')
 known={**o,**{k:a[k]for k in expected[4]|expected[5]|expected[6]}}
 p.need(module('hash_b7').discover(root,plans[7],known)==expected[7],'B7 exact direct cohort refs drift')
 stats={rel for rel,z in a.items()if z['batch']=='E110-TELEMETRY'};actual_stats=set()
 for x in plans[5]['scopes']:
  d=root/x['directory']/'stats';names={f.name for f in d.iterdir()if f.is_file()};p.need(d.is_dir()and not d.is_symlink()and names=={f'{i:09d}.json'for i in range(x['raw_count'])},'B5 exact companion stats namespace drift')
  actual_stats|={str((d/n).relative_to(root))for n in names}
 p.need(stats==actual_stats and len(stats)==2384 and set(a)==set.union(*expected.values(),stats),'all addenda exact finite discovery')
 telemetry=p.json_file(root,ADD_ROOT+'/E110-TELEMETRY-AG07-RETRY-ACTUAL.json');al=p.json_file(root,ADD_ROOT+'/E110-EARLY-MANIFEST-AG07-ACTUAL.json');copies=p.json_file(root,ADD_ROOT+'/B7-DIRECT-COPY-BYTE-LINK-PROOF.json')
 p.need(telemetry.get('schema')=='AG07_B5_COMPANION_TELEMETRY_INDEPENDENT_SUPPORT_V1'and telemetry.get('stats_files')==2384 and telemetry.get('all_stats_byte_sha_equal')is True and telemetry.get('all_raw_game_digest_links_exact')is True and telemetry.get('no_raw_move_fen_pgn_history_fields')is True and telemetry.get('actual_legal_history_replayed')is False,'actual independently verified telemetry support only')
 p.need(al.get('schema')=='AG07_EARLY_GAME_MANIFEST_INDEPENDENT_ALIAS_LINK_V1'and al.get('manifest_rows')==1999 and al.get('all_manifest_game_stats_digest_index_equal')is True and al.get('absent_fallback_raw_index')==1938 and al.get('absent_fallback_raw_retained')is True and al.get('no_alias_dedupe_authorized')is True and al.get('actual_legal_history_replayed')is False,'actual independent early manifest digest-link, all raw retained')
 p.need(copies.get('all_37_expected_cohort_digest_matches')is True and copies.get('retained_copy_source_sha_size_exact_matches')==36 and copies.get('all_original_and_copy_paths_retained')is True and copies.get('no_alias_dedupe_authorized')is True and copies.get('actual_prefix_identity_replayed')is False,'B7 copy byte links only, no prefix clearance')
 for z in copies['refs']:
  p.need(z['path']in expected[7]and a[z['path']]['sha256']==z['sha256']and a[z['path']]['bytes']==z['bytes'],'B7 exact copied/source ref')
  v=z.get('original_verified_sample_copy_alias')
  if v is not None:p.need(v['path']in o and o[v['path']]['sha256']==v['sha256']==z['sha256']and o[v['path']]['bytes']==v['bytes']==z['bytes'],'B7 exact source copy byte equality')
 roles={k:z.get('conditional_role_draft',z['proposed_role'])for k,z in a.items()};forced={k for k,z in a.items()if 'conditional_role_draft'in z}
 p.need(len(forced)==97 and set(roles.values())<= {'REPLAY_REQUIRED','PREFIX_PROOF_REQUIRED','ALIAS_PROOF_REQUIRED','SUPPORT_METADATA','REVIEW_REQUIRED'},'exact addendum role proposals only')
 strict_replay={k for k,v in roles.items()if v=='REPLAY_REQUIRED'};strict_support=stats|{k for k in expected[6]|expected[7]if roles[k]=='SUPPORT_METADATA'}
 strict_prefix={k for k in expected[7]if roles[k]=='PREFIX_PROOF_REQUIRED'}
 mandatory={k for k,v in roles.items()if v in ('REPLAY_REQUIRED','PREFIX_PROOF_REQUIRED')}|strict_support
 pins={k:z['sha256']for k,z in {**o,**a}.items()}
 return roles,pins,forced,strict_replay,strict_support,strict_prefix,mandatory,stats

def validate_additive_review(review_doc):
 expected=dict(original_8869_composition_sha256=ORIGINAL_HASH_LEDGER_SHA,additive_mandatory_ledger_sha256=ADD_LEDGER_SHA,addendum_candidate_paths_sha256=ADD_PATHS_SHA,roles_157_evidence_draft_sha256=ADD_META_PINS['OUTER-157-ROLE-EVIDENCE-DRAFT.json'],roles_97_evidence_draft_sha256=ADD_META_PINS['B4-REVIEW-97-ROLE-DRAFT.json'],early_manifest_independent_receipt_sha256=ADD_META_PINS['E110-EARLY-MANIFEST-AG07-ACTUAL.json'],telemetry_independent_receipt_sha256=ADD_META_PINS['E110-TELEMETRY-AG07-RETRY-ACTUAL.json'],b7_independent_retry2_receipt_sha256=ADD_META_PINS['E112-B7-AG07-RETRY2-ACTUAL.json'],all_addendum_paths_independently_reviewed=True,known_role_link_gaps_retained=True,roles_157_explicit_gap_count=17)
 p.need(all(review_doc.get(k)==v and (type(v)is not bool or review_doc.get(k)is v)and(type(v)is not int or type(review_doc.get(k))is int)for k,v in expected.items()),'explicit independent additive role inventory review and unknown gaps retained')

def validate_broad_role_proofs(root,review_doc,classifications,roles,strict,forced=frozenset(),verified_support=frozenset(),verified_bytes=None,prior_gaps=None):
 """No candidate can disappear. Nonpath/changed/unresolved roles require explicit AG07 evidence."""
 p.need(review_doc.get('broad_metadata_floor_sha256')==BROAD_METADATA_SHA and review_doc.get('role_delta_sha256')==BROAD_ROLE_DELTA_SHA and review_doc.get('broad_candidate_paths_sha256')==BROAD_PATHS_SHA and review_doc.get('broad_metadata_roles_reviewed')is True,'exact independent broad inventory review required')
 proofs=review_doc.get('role_reclassification_proofs');p.need(isinstance(proofs,dict),'independent typed role proof ledger');prior_gaps=prior_gaps or {}
 needed=set()
 for rel,role in roles.items():
  c=classifications[rel];final=c['role']
  if rel in strict or role=='REPLAY_REQUIRED':p.need(final=='REPLAY_REQUIRED','effective explicit raw/game/opening replay role must remain exact replay; false path candidate requires separate reviewed prereg correction')
  if role=='PREFIX_PROOF_REQUIRED':p.need(final in ('PREFIX_PROOF_REQUIRED','ALIAS_PROOF_REQUIRED','REPLAY_REQUIRED'),'position identity cannot become arbitrary metadata')
  # Every changed/unresolved role or non-GEN17 support requires concrete independent proof.
  if role!=final or role=='REVIEW_REQUIRED' or rel in forced or rel in prior_gaps or role=='SUPPORT_METADATA' and rel not in verified_support and not(rel.startswith('gen17-night/shard-')and (rel.endswith('/REPORT.json')or rel in PARTIAL_STDERR)):
   needed.add(rel)
 p.need(set(proofs)==needed,'exact broad role proof coverage')
 for rel,ref in proofs.items():
  c=classifications[rel];p.need(set(ref)=={'path','sha256','bytes'}and p.hexdigest(ref['sha256'])and type(ref['bytes'])is int and ref['bytes']>=0,'typed role proof ref')
  f=p.safe_rel(root,ref['path']);p.need(f.is_file()and f.stat().st_size==ref['bytes']and p.sha(f)==ref['sha256'],'immutable independent role proof bytes')
  doc=p.json_file(root,f);p.need(doc.get('schema')=='AG07_QUARANTINE_ROLE_PROOF_V1'and doc.get('agent')=='AG07'and doc.get('source_run')==RUN and doc.get('path')==rel and doc.get('actual_file_sha256')==c['sha256']and doc.get('actual_file_bytes')==c['bytes']and doc.get('proposed_role')==roles[rel] and doc.get('final_role')==c['role'] and isinstance(doc.get('reason'),str)and doc['reason'].strip()and doc.get('substantive_schema_or_provenance_reviewed')is True and doc.get('underlying_path_references_or_unknowns_retained')is True and doc.get('global_historical_clearance')is False,'actual per-path independent role proof')
  evidence=doc.get('evidence');unknown=doc.get('unknown_path_gaps');summary=doc.get('schema_summary')
  p.need(isinstance(summary,str)and summary.strip()and isinstance(evidence,list)and isinstance(unknown,list)and all(isinstance(z,str)and z.strip()for z in unknown)and len(set(unknown))==len(unknown)and (evidence or unknown),'typed actual role proof evidence or explicit unknown path gaps')
  relations={'UNDERLYING_PATH_ARTIFACT','ALIASED_FULL_PATH_ARTIFACT','PREFIX_SOURCE_ARTIFACT','TYPED_SCHEMA_EVIDENCE','NONCHESS_PROVENANCE','SCOPE_SUPPORT_ARTIFACT'}
  seen=set();rels=set()
  for e in evidence:
   p.need(set(e)=={'path','sha256','bytes','relation'}and e['relation']in relations and p.hexdigest(e['sha256'])and type(e['bytes'])is int and e['bytes']>=0 and (e['path'],e['relation'])not in seen,'typed role evidence ref')
   ef=p.safe_rel(root,e['path']);p.need(ef.is_file()and ef.stat().st_size==e['bytes'],'exact role evidence size')
   if verified_bytes is not None and e['path']in verified_bytes:p.need(verified_bytes[e['path']]==(e['sha256'],e['bytes']),'role evidence verified byte mismatch')
   else:p.need(p.sha(ef)==e['sha256'],'exact actual role evidence bytes')
   if e['path'] in classifications:p.need(classifications[e['path']]['sha256']==e['sha256']and classifications[e['path']]['bytes']==e['bytes'],'role evidence classified byte mismatch')
   seen.add((e['path'],e['relation']));rels.add(e['relation'])
  if rel in prior_gaps:
   p.need(doc.get('prior_gap_obligations')==prior_gaps[rel],'explicit prior link gaps cannot disappear')
   resolved=doc.get('prior_gap_disposition');p.need(isinstance(resolved,dict)and set(resolved)==set(prior_gaps[rel]),'exact per-prior-gap disposition')
   for gap,status in resolved.items():
    p.need(status in ('UNKNOWN_RETAINED','BYTE_LINK_VERIFIED_LEGAL_REPLAY_PENDING'),'no actual history clearance from metadata role proof')
    if status=='UNKNOWN_RETAINED':p.need(gap in unknown,'unknown prior gap explicitly retained')
    else:p.need(bool(rels&{'UNDERLYING_PATH_ARTIFACT','ALIASED_FULL_PATH_ARTIFACT','PREFIX_SOURCE_ARTIFACT','SCOPE_SUPPORT_ARTIFACT'}),'byte-link disposition needs actual independently reviewed underlying ref')
  if c['role']=='NON_CHESS_METADATA':p.need(bool(rels&{'NONCHESS_PROVENANCE','TYPED_SCHEMA_EVIDENCE'}) and not unknown,'nonchess exclusion needs actual substantive provenance, not missing paths')

def frozen_inventory(root,path,review_path,policy_path):
 """Inventory byte identity only, NOT full legal path membership/coverage proof.
 Distinct partial available-only scope is explicitly authorized for prospective quarantine only.
 """
 doc=p.json_file(root,path);p.need(doc.get('schema')=='AG04_QUARANTINE_HISTORICAL_INVENTORY_V1' and doc.get('source_run')==RUN and doc.get('available_scopes_inventory_complete')is True and doc.get('independent_inventory_review_agent')=='AG07' and doc.get('unknown_historical_gaps_retained')is True and doc.get('global_historical_clearance')is False and doc.get('full_path_join_completed')is False,'independent pre-source raw inventory only required')
 scopes=doc.get('scope_manifests');p.need(isinstance(scopes,list)and scopes,'inventory scope manifests');raw={};names=set();scope_files={};docs={};scope_hashes={}
 for x in scopes:
  p.need(set(x)=={'scope','path','sha256','bytes'}and x['scope']not in names,'scope manifest identity');scope=x['scope'];names.add(scope);scope_files[scope]=set();f=p.safe_rel(root,x['path']);p.need(f.stat().st_size==x['bytes']and p.sha(f)==x['sha256'],'scope manifest bytes');s=p.json_file(root,f);docs[scope]=s;scope_hashes[scope]=x['sha256'];refs=s.get('files');p.need(isinstance(refs,list)and refs,'scope refs')
  if scope==COMPLETE_SCOPE:p.need(s.get('schema')=='AG04_GEN17_WHOLEPATH_SCOPE_V1'and s.get('scope')==scope and s.get('historical_clearance')is False and len(refs)==4470,'GEN17 exact metadata inventory')
  if scope==PARTIAL_SCOPE:
   p.need(s.get('schema')=='AG04_GEN17_PARTIAL_WHOLEPATH_SCOPE_V1'and s.get('scope')==scope and s.get('planned_attempts_are_not_actual_attempts')is True and s.get('unknown_historical_gaps_retained')is True and s.get('global_historical_clearance')is False and len(refs)==27 and isinstance(s.get('nonpath_files'),list)and len(s['nonpath_files'])==4,'exact distinct partial available-only manifest')
   p.need({r['path']for r in s['nonpath_files']}==PARTIAL_STDERR and all(r['bytes']==0 and r['sha256']==p.digest(b'')for r in s['nonpath_files']),'exact empty nonpath stderr refs');refs=refs+s['nonpath_files']
  for r in refs:
   p.need(set(r)=={'path','sha256','bytes'}and p.hexdigest(r['sha256']) and type(r['bytes'])is int and r['bytes']>=0 and r['path']not in scope_files[scope],'historic raw file ref')
   f=p.safe_rel(root,r['path']);scope_files[scope].add(r['path']);p.need(raw.setdefault(r['path'],(r['sha256'],r['bytes']))==(r['sha256'],r['bytes']),'conflicting raw alias ref');p.need(f.is_file()and f.stat().st_size==r['bytes'],'historic file size changed')
 p.need(COMPLETE_SCOPE in docs and PARTIAL_SCOPE in docs,'exact complete AND partial GEN17 scopes required; no missing report bypass')
 complete,partial=docs[COMPLETE_SCOPE],docs[PARTIAL_SCOPE];meta=partition_metadata(root,complete,partial)
 partition_refs=scope_files[COMPLETE_SCOPE]|scope_files[PARTIAL_SCOPE]
 inv_sha=p.sha(p.safe_rel(root,path));partition_sha=p.digest(p.canon(meta)+b'\n')
 policy_bind=dict(historical_inventory_sha256=inv_sha,complete_gen17_manifest_sha256=scope_hashes[COMPLETE_SCOPE],partial_gen17_manifest_sha256=scope_hashes[PARTIAL_SCOPE],gen17_partition_metadata_sha256=partition_sha)
 policy=p.json_file(root,policy_path);validate_partial_policy(policy,policy_bind);policy_sha=p.sha(p.safe_rel(root,policy_path))
 required,mandatory,pinned_floor=required_historical_candidates(root,partition_refs)
 broad_roles,broad_pins,broad_strict=broad_metadata_floor(root)
 fresh_broad=discover_broad_candidates(root,required);p.need(fresh_broad==set(broad_roles),'broader metadata discovery changed; exact independent refreeze required; added='+str(sorted(fresh_broad-set(broad_roles))[:10])+' removed='+str(sorted(set(broad_roles)-fresh_broad)[:10]))
 add_roles,actual_pins,forced,add_strict_replay,add_strict_support,add_strict_prefix,add_mandatory,verified_support=additive_floor(root,broad_roles)
 required|=set(raw)|set(broad_roles)|set(add_roles);mandatory|=add_mandatory
 for rel,h in actual_pins.items():p.need(pinned_floor.get(rel) in (None,h),'conflicting actual independent historical pin '+rel);pinned_floor[rel]=h
 for rel,h in broad_pins.items():
  if h is not None:p.need(pinned_floor.get(rel) in (None,h),'conflicting broad historical pin '+rel);pinned_floor[rel]=h
 review_doc=p.json_file(root,review_path);required_sha=p.digest(p.canon(sorted(required))+b'\n')
 p.need(review_doc.get('schema')=='AG07_QUARANTINE_HISTORICAL_INVENTORY_REVIEW_V1' and review_doc.get('agent')=='AG07'and review_doc.get('source_run')==RUN and review_doc.get('historical_inventory_sha256')==inv_sha and review_doc.get('metadata_floor_sha256')==METADATA_FLOOR_SHA and review_doc.get('required_candidate_paths_sha256')==required_sha and review_doc.get('all_actual_available_scope_inventory_reviewed')is True and review_doc.get('unknown_historical_gaps_retained')is True and review_doc.get('full_path_join_completed')is False and review_doc.get('global_historical_clearance')is False and review_doc.get('training_authorized')is False and p.hexdigest(review_doc.get('independent_reviewer_sha256')),'exact independent AG07 umbrella inventory review required; no one scoped join')
 p.need(all(review_doc.get(k)==v for k,v in policy_bind.items())and review_doc.get('partial_scope_policy_sha256')==policy_sha and review_doc.get('partial_available_only_scope_reviewed')is True and review_doc.get('all_planned_prefixes_pre_source_exclusion_required')is True and review_doc.get('missing_worker_suffixes_unknown')is True and review_doc.get('planned_attempts_terminal_complete')is False,'independent AG07 distinct partial scope/partition/policy binding')
 validate_additive_review(review_doc)
 strict_support={x for x in scope_files[COMPLETE_SCOPE]if x.endswith('/REPORT.json')}|PARTIAL_STDERR|add_strict_support
 strict_replay=(partition_refs-strict_support)|broad_strict|add_strict_replay;path_required={x for x in mandatory if x not in strict_support and (x.lower().endswith(('.pgn','.jsonl','.tsv','.gz'))or x.endswith('/jobs.json')or any(x.startswith('day25-expansion/'+d+'/RAW-')for d in ('agent05-fresh-source-small','agent05-v3-normal','agent05-v3-special')))}
 classifications=review_doc.get('classifications');validate_inventory_classifications(classifications,required,raw,scope_files,mandatory,strict_replay,strict_support,path_required)
 p.need(all(classifications[x]['role']=='PREFIX_PROOF_REQUIRED'for x in add_strict_prefix),'B7 exact retained copy prefix identity, no alias dedupe')
 verified_bytes={}
 for rel,c in classifications.items():
  old=pinned_floor.get(rel);p.need(old is None or old==c['sha256'],'existing historical manifest pin changed '+rel)
  f=p.safe_rel(root,rel);p.need(f.stat().st_size==c['bytes']and p.sha(f)==c['sha256'],'actual classified file byte identity '+rel);verified_bytes[rel]=(c['sha256'],c['bytes'])
 role157=p.json_file(root,ADD_ROOT+'/OUTER-157-ROLE-EVIDENCE-DRAFT.json');prior_gaps={k:v['unknown_path_gaps']for k,v in role157['proofs'].items()if v.get('unknown_path_gaps')};p.need(len(prior_gaps)==17 and role157['explicit_unknown_path_gaps_count']==17,'exact17 previous link-gap paths')
 validate_broad_role_proofs(root,review_doc,classifications,{**broad_roles,**add_roles},broad_strict|add_strict_replay,forced,verified_support,verified_bytes,prior_gaps)
 gen17_partition=dict(**policy_bind,partial_scope_policy_sha256=policy_sha,ag04_partial_adapter_private_commit=AG04_PARTIAL_COMMIT,partition_metadata=meta,partial_missing_report_and_complete_paths=MISSING_PARTIAL_ARTIFACTS,partial_planned_jobs=7200,partial_extant_worker_files=24,partial_nonpath_stderr_files=4,partial_actual_worker_rows_known=False,partial_actual_missing_worker_seed_count_known=False,partial_worker_raw_paths_replayed=False,planned_attempts_terminal_complete=False,missing_worker_suffixes_unknown=True,planned_attempts_are_not_actual_attempts=True,global_historical_clearance=False)
 return dict(inventory_sha256=inv_sha,inventory_review_sha256=p.sha(p.safe_rel(root,review_path)),metadata_floor_sha256=METADATA_FLOOR_SHA,broad_metadata_floor_sha256=BROAD_METADATA_SHA,role_delta_sha256=BROAD_ROLE_DELTA_SHA,broad_candidate_paths_sha256=BROAD_PATHS_SHA,original_8869_composition_sha256=ORIGINAL_HASH_LEDGER_SHA,additive_mandatory_ledger_sha256=ADD_LEDGER_SHA,addendum_candidate_paths_sha256=ADD_PATHS_SHA,addendum_file_count=5077,all_original_plus_addenda_count=13946,required_candidate_paths_sha256=required_sha,classified_path_count=len(classifications),scope_count=len(scopes),raw_file_count=len(raw),raw_identity_sha256=p.digest(p.canon(raw)),gen17_partition=gen17_partition,full_path_join_completed=False)
