"""Distinct quarantine stage schema/helpers. No actual lease/review creation or source."""
import datetime as dt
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
SOURCE_CAP=24*2**20;JOIN_CAP=16*2**20;LABEL_CAP=8*2**20;CUSHION=16*2**20;TRAIN_FLOOR=3017867264
INITIAL_MIN=TRAIN_FLOOR+SOURCE_CAP+JOIN_CAP+LABEL_CAP+CUSHION
STAGES={'prior_plan','raw_generate','raw_reconstruct','freeze_after_join'}

def pins(root):
 old=p.load_pins(root);p.need(p.digest(p.canon(old))==OLD_PINS_SHA,'old blocked pipeline pins changed')
 new={PACKAGE+'/'+n:p.sha(p.safe_rel(root,PACKAGE+'/'+n))for n in ('CONTRACT.json','quarantine_common.py','quarantine_raw_source.py','quarantine_freeze_guard.py')}
 p.need(new[PACKAGE+'/CONTRACT.json']==CONTRACT_SHA,'distinct prereg changed')
 floor=p.safe_rel(root,METADATA_FLOOR);p.need(p.sha(floor)==METADATA_FLOOR_SHA,'other-scope metadata floor changed');new[METADATA_FLOOR]=METADATA_FLOOR_SHA
 return dict(sorted({**old,**new}.items()))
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

def required_historical_candidates(root):
 floor=p.json_file(root,p.safe_rel(root,METADATA_FLOOR));p.need(p.sha(root/METADATA_FLOOR)==METADATA_FLOOR_SHA and floor.get('full_scope_complete')is False,'metadata floor not pass')
 expected={};mandatory=set(p.mandatory_raw_inventory(root))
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

def validate_inventory_classifications(classifications,required,raw,scopes,mandatory):
 p.need(isinstance(classifications,dict)and set(classifications)==set(required),'independent inventory must classify every exact required path')
 for rel,c in classifications.items():
  p.need(isinstance(c,dict)and p.hexdigest(c.get('sha256'))and type(c.get('bytes'))is int and c['bytes']>=0,'classification actual byte identity')
  role=c.get('role')
  if role=='NON_CHESS_METADATA':p.need(set(c)=={'role','scope','sha256','bytes','reason'} and c['scope']is None and rel not in mandatory and rel not in raw and isinstance(c['reason'],str)and bool(c['reason'].strip()),'mandatory/known history cannot be omitted as metadata')
  else:p.need(role in ('REPLAY_REQUIRED','ALIAS_PROOF_REQUIRED','PREFIX_PROOF_REQUIRED','SUPPORT_METADATA')and set(c)=={'role','scope','sha256','bytes'}and c['scope']in scopes and rel in scopes[c['scope']]and raw.get(rel)==(c['sha256'],c['bytes']),'classification must bind exact actual scoped bytes')
 p.need(mandatory.issubset(raw),'mandatory prior path coverage scope omitted')

def frozen_inventory(root,path,review_path):
 """Inventory byte identity only, NOT full legal path membership/coverage proof."""
 doc=p.json_file(root,path);p.need(doc.get('schema')=='AG04_QUARANTINE_HISTORICAL_INVENTORY_V1' and doc.get('source_run')==RUN and doc.get('available_scopes_inventory_complete')is True and doc.get('independent_inventory_review_agent')=='AG07' and doc.get('unknown_historical_gaps_retained')is True and doc.get('global_historical_clearance')is False and doc.get('full_path_join_completed')is False,'independent pre-source raw inventory only required')
 scopes=doc.get('scope_manifests');p.need(isinstance(scopes,list)and scopes,'inventory scope manifests');raw={};names=set();scope_files={};gen=0
 for x in scopes:
  p.need(set(x)=={'scope','path','sha256','bytes'}and x['scope']not in names,'scope manifest identity');names.add(x['scope']);scope_files[x['scope']]=set();f=p.safe_rel(root,x['path']);p.need(f.stat().st_size==x['bytes']and p.sha(f)==x['sha256'],'scope manifest bytes');s=p.json_file(root,f);refs=s.get('files');p.need(isinstance(refs,list)and refs,'scope refs')
  if x['scope']=='gen17-night/shard-*':
   p.need(s.get('schema')=='AG04_GEN17_WHOLEPATH_SCOPE_V1'and s.get('scope')==x['scope']and s.get('historical_clearance')is False and len(refs)==4494,'GEN17 exact metadata inventory');gen+=1
  for r in refs:
   p.need(set(r)=={'path','sha256','bytes'}and p.hexdigest(r['sha256']) and type(r['bytes'])is int and r['bytes']>=0,'historic raw file ref')
   f=p.safe_rel(root,r['path']);scope_files[x['scope']].add(r['path']);p.need(raw.setdefault(r['path'],(r['sha256'],r['bytes']))==(r['sha256'],r['bytes']),'conflicting raw alias ref');p.need(f.is_file()and f.stat().st_size==r['bytes']and p.sha(f)==r['sha256'],'historic file changed')
 required,mandatory,pinned_floor=required_historical_candidates(root);required|=set(raw)
 p.need(gen==1,'one exact GEN17 scope required')
 inv_sha=p.sha(p.safe_rel(root,path));review_doc=p.json_file(root,review_path)
 p.need(review_doc.get('schema')=='AG07_QUARANTINE_HISTORICAL_INVENTORY_REVIEW_V1' and review_doc.get('agent')=='AG07'and review_doc.get('source_run')==RUN and review_doc.get('historical_inventory_sha256')==inv_sha and review_doc.get('metadata_floor_sha256')==METADATA_FLOOR_SHA and review_doc.get('required_candidate_paths_sha256')==p.digest(p.canon(sorted(required))+b'\n')and review_doc.get('all_actual_available_scope_inventory_reviewed')is True and review_doc.get('unknown_historical_gaps_retained')is True and review_doc.get('full_path_join_completed')is False and review_doc.get('global_historical_clearance')is False and review_doc.get('training_authorized')is False and p.hexdigest(review_doc.get('independent_reviewer_sha256')),'exact independent AG07 umbrella inventory review required; no one scoped join')
 classifications=review_doc.get('classifications');validate_inventory_classifications(classifications,required,raw,scope_files,mandatory)
 for rel,c in classifications.items():
  old=pinned_floor.get(rel);p.need(old is None or old==c['sha256'],'existing historical manifest pin changed '+rel)
  if c['role']=='NON_CHESS_METADATA':
   f=p.safe_rel(root,rel);p.need(f.stat().st_size==c['bytes']and p.sha(f)==c['sha256'],'nonhistory classification byte identity')
 return dict(inventory_sha256=inv_sha,inventory_review_sha256=p.sha(p.safe_rel(root,review_path)),metadata_floor_sha256=METADATA_FLOOR_SHA,required_candidate_paths_sha256=review_doc['required_candidate_paths_sha256'],classified_path_count=len(classifications),scope_count=len(scopes),raw_file_count=len(raw),raw_identity_sha256=p.digest(p.canon(raw)),full_path_join_completed=False)
