#!/usr/bin/env python3
"""Independent prior-plan verification only; no source/labels. No actual run without root lease."""
import argparse,datetime as dt,os,signal
from pathlib import Path
import verify_quarantine_raw as q

PLAN_KEYS=q.EXPECTED_BINDINGS-{'known_plan','known_plan_review'}
VERIFIER_SHA='ec886a9362eecb038ac74320c4eccf3ebb945374b8a8ffe6f6772a69346e83e2'

def check_producer_lease(doc,bind):
 expected=dict(schema='AG05_DIFF_QUARANTINE_ROOT_LEASE_V1',run=q.RUN,stage='prior_plan',lease_id=doc.get('lease_id'),issued_utc=doc.get('issued_utc'),expires_utc=doc.get('expires_utc'),coordinator='Ram Dotman',exclusive_heavy=True,no_other_heavy_jobs=True,bindings=bind,raw_quarantine_only=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 q.need(doc==expected and type(doc['lease_id'])is str and doc['lease_id'].startswith('DOT-') and 0<(q.utc(doc['expires_utc'])-q.utc(doc['issued_utc'])).total_seconds()<=5400,'exact historical producer prior-plan lease')

def lease_gate(doc,plan_sha,producer_lease_sha,bind,now=None):
 expected=dict(schema='AG07_QUARANTINE_PRIOR_PLAN_TERMINAL_VERIFICATION_LEASE_V1',source_run=q.RUN,producer_plan_sha256=plan_sha,producer_lease_sha256=producer_lease_sha,producer_exit=0,no_active_prior_plan_process=True,exclusive_verify_lease=doc.get('exclusive_verify_lease'),issued_utc=doc.get('issued_utc'),expires_utc=doc.get('expires_utc'),bindings=bind,raw_quarantine_only=True,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)
 q.need(doc==expected and all(doc[k]is False for k in ('source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')) and doc['raw_quarantine_only']is True and type(doc['producer_exit'])is int and doc['no_active_prior_plan_process']is True and type(doc['exclusive_verify_lease'])is str and doc['exclusive_verify_lease'].startswith('DOT-'),'root prior-plan actual terminal/independent verifier lease binding')
 lo=q.utc(doc['issued_utc']);hi=q.utc(doc['expires_utc']);now=now or dt.datetime.now(dt.timezone.utc)
 q.need(lo<=now<hi and 0<(hi-lo).total_seconds()<=5400,'current exclusive plan verification lease')
 return doc['exclusive_verify_lease']

def review_doc(stage,pins,bind):
 return dict(schema='AG05_AG07_DIFF_QUARANTINE_REVIEW_V1',run=q.RUN,stage=stage,reviewed_by='AG07',substantive_independent_review_pass=True,pins=pins,bindings=bind,quarantine_source_distribution_distinct=True,original_pre_generation_contract_remains_blocked=True,training_authorized=False,global_historical_clearance=False)

def verify(root,plan,producer_lease,lease,mapfile,out):
 q.need(q.sha(Path(q.__file__).resolve())==VERIFIER_SHA,'pinned independent RAW helper source')
 q.need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'new review output path required')
 mapping=q.read(mapfile);q.need(set(mapping)==PLAN_KEYS,'exact prerequisite plan bindings');paths={k:q.rel(root,p)for k,p in mapping.items()};bind={k+'_sha256':q.sha(p)for k,p in paths.items()}
 psha=q.sha(plan);lsha=q.sha(producer_lease);check_producer_lease(q.read(producer_lease),bind);doc=q.read(lease);lease_gate(doc,psha,lsha,bind)
 q.need(doc['exclusive_verify_lease']!=q.read(producer_lease)['lease_id'],'separate verification lease')
 q.need(not(root/q.OUT).exists(),'raw source already present before prior-plan review')
 static=q.read(paths['static_review']);pins=static['pins'];q.need(type(pins)is dict and pins and all(q.issha(h)and q.sha(q.rel(root,p))==h for p,h in pins.items()),'actual static review code pins')
 q.need(all(pins.get(k)==h for k,h in q.PARTITION_PINS.items())and pins.get(q.PACKAGE+'/quarantine_common.py')=='380d79c9dfcb28bd9a7f7a9debeb3e9d944b24211c3f5baa8a26c30a47e8bc7c'and pins.get(q.PACKAGE+'/quarantine_raw_source.py')=='5b03c9ac3fc9fa6fd71d927f55c46f72c12f5d02504d09af1a4b64f5158a9b10'and pins.get('day25-expansion/agent05-v3/source_scale_v3.py')==q.SCALE_SHA,'actual reviewed exact producer and partition pins')
 q.need(q.digest(q.canon(pins))=='f5176b2dbc0da7b07d317c0e76c7d0267c5552e375c75ec43764ce56eb08d680' and static==review_doc('pipeline_static',pins,{}),'exact reviewed 39 producer/static pins')
 concept=q.read(paths['concept_review']);q.need(concept==dict(schema='AG05_DIFF_QUARANTINE_ROOT_CONCEPTUAL_REVIEW_V1',run=q.RUN,repository='Cola968/blackthink',issue=57,claude_comment_id=concept.get('claude_comment_id'),reviewed_by='Ram Dotman',root_decision='PROCEED_QUARANTINE_REFERENCE_ONLY',original_pre_generation_contract_remains_blocked=True,quarantine_source_distribution_distinct=True,ag04_ag07_concept_review_sound=True,training_authorized=False)and type(concept['claude_comment_id'])is int and concept['claude_comment_id']>0,'exact root conceptual review')
 seed=q.check_seed(root,paths['seed_reservation']);inventory=q.known_inventory(root,paths['historical_inventory'],paths['historical_inventory_review'],paths['partial_scope_policy']);proof,_=q.prior_known(root,paths);_,partial=q.planned_prefix_proof(root,paths['historical_inventory'],inventory)
 expected=dict(schema='AG05_DIFF_QUARANTINE_KNOWN_PLAN_V1',run=q.RUN,code_pins_sha256=q.digest(q.canon(pins)),known_prior_proof=proof,inventory=inventory,partial_planned_prefix_proof=partial,seed_reservation=seed,normal_receipt_sha256=q.sha(paths['normal_receipt']),special_receipt_sha256=q.sha(paths['special_receipt']),concept_review_sha256=q.sha(paths['concept_review']),seed_start=q.SEED,seed_end_exclusive=q.SEED+q.ATTEMPTS,attempts=q.ATTEMPTS,unindexed_historic_membership_not_prechecked=True,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False)
 q.need(q.read(plan)==expected and q.sha(plan)==psha and q.sha(producer_lease)==lsha and q.read(lease)==doc and all(q.sha(p)==bind[k+'_sha256']for k,p in paths.items())and not(root/q.OUT).exists(),'exact independent prior plan/proof and immutable prerequisites')
 lease_gate(doc,psha,lsha,bind)
 review=review_doc('known_plan',pins,dict(bind,known_plan_sha256=psha));b=q.canon(review)+b'\n'
 with out.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 lease_gate(doc,psha,lsha,bind)
 print('AG07 independently verified exact prior plan; no source generation authority',q.sha(out),flush=True)

def main():
 p=argparse.ArgumentParser()
 for k in ('root','plan','producer-lease','terminal-verification-lease','binding-files','review-out'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args()
 def stop(*_):raise KeyboardInterrupt('independent prior-plan wall deadline')
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(5400)
 try:verify(a.root.resolve(strict=True),a.plan,a.producer_lease,a.terminal_verification_lease,a.binding_files,a.review_out)
 finally:signal.alarm(0)
if __name__=='__main__':main()
