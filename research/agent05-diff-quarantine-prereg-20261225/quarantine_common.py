"""Distinct quarantine stage schema/helpers. No actual lease/review creation or source."""
import datetime as dt
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'agent05-differential-fallback'))
import pipeline_common as p

RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SEED=2600950000;ATTEMPTS=6000
PACKAGE='day25-expansion/agent05-differential-quarantine-prereg'
OUT='day25-expansion/agent05-v3-diff-quarantine-raw'
CONTRACT_SHA='90da048895424549166f82becab7d19b907a4d91fb0f51378f7e096f490fa231'
OLD_PINS_SHA='813ef75c8d69e13cc9ed9aac7eefcc3493665863455ce1ed784f5284260637ef'
SOURCE_CAP=24*2**20;JOIN_CAP=16*2**20;LABEL_CAP=8*2**20;CUSHION=16*2**20;TRAIN_FLOOR=3017867264
INITIAL_MIN=TRAIN_FLOOR+SOURCE_CAP+JOIN_CAP+LABEL_CAP+CUSHION
STAGES={'prior_plan','raw_generate','raw_reconstruct','freeze_after_join'}

def pins(root):
 old=p.load_pins(root);p.need(p.digest(p.canon(old))==OLD_PINS_SHA,'old blocked pipeline pins changed')
 new={PACKAGE+'/'+n:p.sha(p.safe_rel(root,PACKAGE+'/'+n))for n in ('CONTRACT.json','quarantine_common.py','quarantine_raw_source.py','quarantine_freeze_guard.py')}
 p.need(new[PACKAGE+'/CONTRACT.json']==CONTRACT_SHA,'distinct prereg changed')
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
def frozen_inventory(root,path):
 """Inventory byte identity only, NOT full legal path membership/coverage proof."""
 doc=p.json_file(root,path);p.need(doc.get('schema')=='AG04_QUARANTINE_HISTORICAL_INVENTORY_V1' and doc.get('source_run')==RUN and doc.get('available_scopes_inventory_complete')is True and doc.get('independent_inventory_review_agent')=='AG07' and doc.get('unknown_historical_gaps_retained')is True and doc.get('global_historical_clearance')is False and doc.get('full_path_join_completed')is False,'independent pre-source raw inventory only required')
 scopes=doc.get('scope_manifests');p.need(isinstance(scopes,list)and scopes,'inventory scope manifests');raw={};names=set();gen=0
 for x in scopes:
  p.need(set(x)=={'scope','path','sha256','bytes'}and x['scope']not in names,'scope manifest identity');names.add(x['scope']);f=p.safe_rel(root,x['path']);p.need(f.stat().st_size==x['bytes']and p.sha(f)==x['sha256'],'scope manifest bytes');s=p.json_file(root,f);refs=s.get('files');p.need(isinstance(refs,list)and refs,'scope refs')
  if x['scope']=='gen17-night/shard-*':
   p.need(s.get('schema')=='AG04_GEN17_WHOLEPATH_SCOPE_V1'and s.get('scope')==x['scope']and s.get('historical_clearance')is False and len(refs)==4494,'GEN17 exact metadata inventory');gen+=1
  for r in refs:
   p.need(set(r)=={'path','sha256','bytes'}and p.hexdigest(r['sha256']) and type(r['bytes'])is int and r['bytes']>=0,'historic raw file ref')
   f=p.safe_rel(root,r['path']);p.need(raw.setdefault(r['path'],(r['sha256'],r['bytes']))==(r['sha256'],r['bytes']),'conflicting raw alias ref');p.need(f.is_file()and f.stat().st_size==r['bytes']and p.sha(f)==r['sha256'],'historic file changed')
 p.need(gen==1 and p.mandatory_raw_inventory(root).issubset(raw),'historic raw inventory omission')
 return dict(inventory_sha256=p.sha(p.safe_rel(root,path)),scope_count=len(scopes),raw_file_count=len(raw),raw_identity_sha256=p.digest(p.canon(raw)),full_path_join_completed=False)
