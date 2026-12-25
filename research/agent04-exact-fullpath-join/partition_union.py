#!/usr/bin/env python3
"""Typed complete+partial GEN17 collision union; pure proof composition, no replay.
Both actual scoped receipts, root terminal exit0 and independent AG07 equality required.
"""
import datetime,hashlib,os,pathlib,time
import pathjoin_stream as base
import partial_pathjoin as partial
import partitioned_complete as complete
P=pathlib.Path
need=base.need
UNION_SCHEMA='AG04_GEN17_PARTITION_COLLISION_UNION_V1'
UNION_SCOPE='gen17-night/partitioned-report-backed-and-reportless-available-raw'
def refs_from_ledger(rows):
 need(type(rows)is list,'scoped ledger list')
 return base.maprefs([{k:x[k]for k in ('path','sha256','bytes')}for x in rows])
def counts_ledger(rows,t):
 names=('rows','plies','scope_path_plies','occupancy_possible','exact_matching_historical_plies','newly_blocked_games')
 for r in rows:
  need(all(base.intv(r[k])and r[k]>=0 for k in names)and r['scope_path_plies']<=r['plies']and r['exact_matching_historical_plies']<=r['occupancy_possible']<=r['scope_path_plies'],'scoped ledger count invalid')
 expected=dict(files=len(rows),**{k:sum(r[k]for r in rows)for k in names[:-1]},blocked_games=sum(r['newly_blocked_games']for r in rows))
 need(t==expected,'scoped native total/ledger count mismatch')
def check_identity(r,c,cm,pm,partproof,production):
 for k in ('global_historical_clearance','all_prior_coverage_complete','labels_authorized','training_authorized','source_gate_approved'):
  need(r[k]is False,'unsafe scope flag '+k)
 need(r['actual_production_scope'] is production,'scope actual/synthetic mismatch')
 need(r['candidate_manifest_canonical_sha256']==base.sha(base.canon(c))and r['complete_manifest_canonical_sha256']==base.sha(base.canon(cm))and r['partial_manifest_canonical_sha256']==base.sha(base.canon(pm))and r['partition_metadata']==partproof,'scope manifest/partition identity mismatch')
 need(r['candidate_seed_start']==c['seed_start']and r['candidate_attempts']==c['attempts']and r['candidate_terminal_receipt_sha256']==c['producer_terminal_receipt_sha256']and r['candidate_independent_terminal_receipt_sha256']==c['independently_verified_terminal_receipt_sha256'],'scope candidate terminal/seed mismatch')
 candidate_raw={x['path']:x for x in c['files']if base.RAW.fullmatch(P(x['path']).name)}
 need(refs_from_ledger(r['candidate_raw_files'])==candidate_raw,'scope candidate raw manifest coverage')
 cr=r['candidate_raw_files'];cp=r['candidate_paths']
 need(all(all(base.intv(x[k])and x[k]>=0 for k in ('rows','plies','scope_path_plies'))and x['scope_path_plies']<=x['plies']for x in cr),'scope candidate raw counts')
 need(cp['candidate_games']==c['attempts']==sum(x['rows']for x in cr)and cp['candidate_plies']==sum(x['plies']for x in cr)and cp['candidate_scope_path_records']==sum(x['scope_path_plies']for x in cr)and 0<cp['candidate_unique_occ_projection']<=cp['candidate_scope_path_records'],'scope candidate path record totals')
def check_complete(r,cm):
 need(r['schema']==complete.COMPLETE_SCHEMA and r['scope']==complete.COMPLETE_SCOPE and r['status']=='PARTITIONED_COMPLETE_SCOPE_REVIEW_PENDING','distinct typed report complete receipt required')
 need(r['all_jobs_openings_covered_by_worker_prefix']is True and r['all_scoped_historical_paths_replayed']is True and r['all_report_complete_scoped_raw_replayed']is True and r['partial_scope_replayed']is False and r['complete_pair_union_authorized']is False,'complete scope flags')
 refs=base.maprefs(cm['files']);raw={p:x for p,x in refs.items()if P(p).name=='games-complete.jsonl'or base.WORKER.fullmatch(P(p).name)}
 meta={p:x for p,x in refs.items()if P(p).name in ('jobs.json','REPORT.json')}
 need(refs_from_ledger(r['historical_raw_files'])==raw and refs_from_ledger(r['historical_metadata_files'])==meta and len(raw)+len(meta)==len(refs),'complete exact raw/metadata coverage')
 rows=r['historical_raw_files'];t=r['historical_replay_totals'];counts_ledger(rows,t);h=cm['counts']
 need(r['history_counts']==h and sum(q['rows']for q in rows if q['kind']=='worker')==h['attempts']and sum(q['rows']for q in rows if q['kind']=='complete')==h['complete']and sum(q['kind']=='worker'for q in rows)==h['worker_files']and sum(q['kind']=='complete'for q in rows)==h['shards'],'complete typed row totals')
 need(all((q['kind']=='worker'and base.WORKER.fullmatch(P(q['path']).name))or(q['kind']=='complete'and P(q['path']).name=='games-complete.jsonl')for q in rows),'complete raw ledger kind mismatch')
 return rows,t
def check_partial(r,pm):
 need(r['schema']=='AG04_EXACT_PARTIAL_PATH_JOIN_V1' and r['scope']==partial.PARTIAL_SCOPE and r['status']=='PARTIAL_AVAILABLE_RAW_JOIN_REVIEW_PENDING','distinct typed partial receipt required')
 need(r['all_available_scoped_raw_replayed']is True and r['all_scoped_available_job_openings_replayed']is True and r['planned_attempts_terminal_complete']is False and r['complete_report_scope_replayed']is False and r['unknown_historical_gaps_retained']is True,'partial scope flags')
 need(refs_from_ledger(r['partial_path_files'])==base.maprefs(pm['files'])and refs_from_ledger(r['partial_nonpath_metadata_files'])==base.maprefs(pm['nonpath_files']),'partial exact raw/nonpath scope coverage')
 rows=r['partial_path_files'];t=r['partial_replay_totals'];counts_ledger(rows,t)
 need(all((q['kind']=='planned_job_opening'and P(q['path']).name=='jobs.json')or(q['kind']=='partial_worker_available_raw'and base.WORKER.fullmatch(P(q['path']).name))for q in rows),'partial ledger kind mismatch')
 planned=sum(x['rows']for x in rows if x['kind']=='planned_job_opening');available=sum(x['rows']for x in rows if x['kind']=='partial_worker_available_raw')
 missing=[];bydir={q['directory']:q for q in pm['shards']};seen=set()
 for x in r['partial_shards']:
  d=x['directory'];need(d in bydir and d not in seen,'partial missing/duplicate shard ledger');seen.add(d);q=bydir[d]
  se=x['missing_worker_game_indices'];need(type(se)is list and se==sorted(set(se))and all(base.intv(i)and q['seed_start']<=i<q['seed_end_exclusive']for i in se),'partial missing seeds invalid')
  jr=[l for l in rows if str(P(l['path']).parent)==d and l['kind']=='planned_job_opening'];wr=[l for l in rows if str(P(l['path']).parent)==d and l['kind']=='partial_worker_available_raw']
  need(len(jr)==1 and len(wr)==len(q['worker_names'])and x['planned_job_openings_replayed']==jr[0]['rows']==q['planned_jobs']and x['actual_available_worker_rows_replayed']==sum(l['rows']for l in wr)and x['actual_available_worker_rows_replayed']+len(se)==q['planned_jobs']and x['missing_worker_game_count']==len(se)and x['all_planned_worker_seed_ids_present']is(not se)and x['report_present']is False and x['games_complete_present']is False and x['planned_attempts_terminal_complete']is False,'partial shard reconciliation')
  need(x['planned_job_opening_plies_replayed']==jr[0]['plies']and x['planned_job_opening_scope_path_plies']==jr[0]['scope_path_plies']and x['actual_available_worker_plies_replayed']==sum(l['plies']for l in wr)and x['actual_available_worker_scope_path_plies']==sum(l['scope_path_plies']for l in wr),'partial shard plies reconciliation')
  missing.extend(se)
 need(seen==bydir.keys()and planned==sum(q['planned_jobs']for q in pm['shards'])==available+len(missing)and len(set(missing))==len(missing)and r['planned_job_openings_replayed']==planned and r['actual_available_worker_rows_replayed']==available and r['missing_worker_game_count']==len(missing)and r['missing_worker_game_indices']==sorted(missing)and r['all_planned_worker_seed_ids_present']is(not missing)and r['missing_worker_suffixes_unavailable']is bool(missing),'partial missing/available totals')
 need(r['planned_job_opening_plies_replayed']+r['actual_available_worker_plies_replayed']==t['plies']and r['planned_job_opening_scope_path_plies']+r['actual_available_worker_scope_path_plies']==t['scope_path_plies'],'partial separated path plies total')
 return rows,t,sorted(missing)
def check_ordinals(r,rows,t,seed,n):
 ids=r['blocked_candidate_ordinals'];need(type(ids)is list and ids==sorted(set(ids))and all(base.intv(i)and 0<=i<n for i in ids),'invalid blocked ordinal set')
 need(r['blocked_game_indices']==[seed+i for i in ids]and r['collision_set_sha256']==base.sha(base.canon(ids)+b'\n')and t['blocked_games']==len(ids),'blocked ordinal SHA/number mapping mismatch')
 w=r['first_exact_witnesses'];need(type(w)is list and len(w)==len(ids)and [a['candidate_ordinal']for a in w]==ids,'blocked first witness coverage')
 l={x['path']:x for x in rows}
 for a in w:
  i=a['candidate_ordinal'];x=l.get(a['historical_file'])
  need(x is not None and a['historical_path_kind']==x['kind']and base.intv(a['historical_row_1based'])and 1<=a['historical_row_1based']<=x['rows']and a['candidate_game_index']==seed+i and all(base.intv(a[k])and 10<=a[k]<=300 for k in ('candidate_ply','historical_ply'))and base.intv(a['historical_game_index']),'exact witness identity')
  b=bytes.fromhex(a['canonical_key_25B_hex']);need(len(b)==25 and a['canonical_sha256']==base.sha(b),'exact full witness key/SHA')
 return ids
def independent_authority(run,receipt_bytes,coord_bytes,ind_bytes):
 r=base.decode(receipt_bytes);co=base.decode(coord_bytes);i=base.decode(ind_bytes);scope=r['scope'];lease=i.get('exclusive_verification_lease');verifier=i.get('verifier_sha256')
 need(type(lease)is str and lease.startswith('DOT-') and type(verifier)is str and base.HEX.fullmatch(verifier),'scoped independent verifier/lease identity')
 expected_co=dict(schema='RAM_GEN17_SCOPED_JOIN_TERMINAL_V1',source_run=run,scope=scope,producer_receipt_sha256=base.sha(receipt_bytes),producer_exit=0,no_active_join_process=True,exclusive_verify_lease=lease)
 need(co==expected_co and base.intv(co['producer_exit'])and co['no_active_join_process']is True,'scoped actual root terminal/exit receipt required')
 expected_i=dict(schema='AG07_GEN17_SCOPED_JOIN_INDEPENDENT_V1',agent='AG07',source_run=run,scope=scope,producer_receipt_sha256=base.sha(receipt_bytes),coordinator_terminal_receipt_sha256=base.sha(coord_bytes),candidate_manifest_canonical_sha256=r['candidate_manifest_canonical_sha256'],collision_set_sha256=r['collision_set_sha256'],blocked_candidate_ordinals=r['blocked_candidate_ordinals'],independent_replay=True,all_scoped_available_paths_replayed=True,exact_collision_set_equality=True,verifier_sha256=verifier,exclusive_verification_lease=lease,global_historical_clearance=False,source_gate_approved=False,labels_authorized=False,training_authorized=False)
 need(type(i.get('blocked_candidate_ordinals'))is list and all(base.intv(z)for z in i['blocked_candidate_ordinals']) and i['blocked_candidate_ordinals']==sorted(set(i['blocked_candidate_ordinals'])) and i.get('collision_set_sha256')==base.sha(base.canon(i['blocked_candidate_ordinals'])+b'\n'),'independent typed ordinal list/hash mismatch')
 need(i==expected_i and all(i[k]is True for k in ('independent_replay','all_scoped_available_paths_replayed','exact_collision_set_equality'))and all(i[k]is False for k in ('global_historical_clearance','source_gate_approved','labels_authorized','training_authorized')),'separate independent exact scoped replay/collision equality receipt required')
 return dict(producer_receipt_sha256=base.sha(receipt_bytes),coordinator_terminal_receipt_sha256=base.sha(coord_bytes),independent_receipt_sha256=base.sha(ind_bytes),independent_verification_lease=lease,independent_verifier_sha256=verifier)
def outer_binding(root,meta,outer_bytes,cm,pm):
 """Source raw CONTRACT binds the pre-source outer inventory, not merely offered scoped manifests."""
 outer=base.decode(outer_bytes);binding=meta['contract']['bindings']
 need(binding.get('historical_inventory_sha256')==base.sha(outer_bytes),'source raw CONTRACT outer inventory binding')
 prior=base.decode(base.small(root,meta['byname']['PRIOR-KNOWN-MANIFEST.json']))
 need(prior.get('inventory',{}).get('inventory_sha256')==base.sha(outer_bytes),'source prior known plan outer inventory binding')
 need(outer.get('schema')=='AG04_QUARANTINE_HISTORICAL_INVENTORY_V1' and outer.get('source_run')==base.RUN and outer.get('available_scopes_inventory_complete')is True and outer.get('independent_inventory_review_agent')=='AG07'and outer.get('unknown_historical_gaps_retained')is True and outer.get('global_historical_clearance')is False and outer.get('full_path_join_completed')is False,'frozen outer inventory identity')
 scopes=outer['scope_manifests'];need(type(scopes)is list and scopes and len({x['scope']for x in scopes})==len(scopes),'outer scope inventory duplicate')
 wanted={'gen17-night/shard-*':cm,partial.PARTIAL_SCOPE:pm};pins={}
 for x in scopes:
  need(set(x)=={'scope','path','sha256','bytes'},'outer scope ref schema')
  if x['scope']in wanted:
   data=base.small(root,{k:x[k]for k in ('path','sha256','bytes')});need(base.decode(data)==wanted[x['scope']],'actual outer manifest scope bytes mismatch')
   pins[x['scope']]=base.sha(data)
 need(pins.keys()==wanted.keys(),'source outer inventory missing typed GEN17 scope')
 return dict(outer_inventory_sha256=base.sha(outer_bytes),complete_manifest_sha256=pins['gen17-night/shard-*'],partial_manifest_sha256=pins[partial.PARTIAL_SCOPE])
def check_actual_scope_bindings(cr,pr,pins,source_p,source_i,source_c,candidate_bytes):
 keys=dict(pins);keys.pop('outer_inventory_sha256')
 keys.update(candidate_manifest_sha256=base.sha(candidate_bytes),producer_terminal_sha256=base.sha(source_p),independent_terminal_sha256=base.sha(source_i),coordinator_terminal_sha256=base.sha(source_c))
 for k,v in keys.items():need(cr.get(k)==pr.get(k)==v,'scope actual immutable input bytes mismatch '+k)
 return keys
def union_lease(run,hashes,review_bytes,lease_bytes):
 expected=dict(schema='AG07_GEN17_PARTITION_UNION_REVIEW_V1',agent='AG07',source_run=run,scope=UNION_SCOPE,typed_scope_receipts_validated=True,actual_source_outer_inventory_binding_validated=True,scoped_historical_sha_revalidation_authorized=True,source_gate_approved=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,**hashes)
 r=base.decode(review_bytes)
 need(r==expected and all(r[k]is True for k in ('typed_scope_receipts_validated','actual_source_outer_inventory_binding_validated','scoped_historical_sha_revalidation_authorized'))and all(r[k]is False for k in ('source_gate_approved','labels_authorized','training_authorized','global_historical_clearance')),'independent typed union SHA review required')
 l=base.decode(lease_bytes);need(set(l)=={'schema','source_run','scope','review_sha256','issued_utc','expires_utc','cpu_core','exclusive','root_approved','labels_authorized','training_authorized'} and l['schema']=='RAM_GEN17_PARTITION_UNION_HASH_LEASE_V1' and l['source_run']==run and l['scope']==UNION_SCOPE and l['review_sha256']==base.sha(review_bytes)and l['exclusive']is True and l['root_approved']is True and l['labels_authorized']is False and l['training_authorized']is False,'root typed union hash-only exclusive lease required')
 now=datetime.datetime.now(datetime.timezone.utc);issued=base.utc(l['issued_utc']);expires=base.utc(l['expires_utc']);need(issued<=now<expires and expires-issued<=datetime.timedelta(hours=2),'typed union lease expired/too long')
 core=l['cpu_core'];need(base.intv(core)and core in os.sched_getaffinity(0),'typed union CPU core unavailable')
 return core,time.monotonic()+(expires-now).total_seconds(),expires
def hash_revalidate(root,refs,deadline,expires):
 """Exact SHA recheck, no replay, under separate root union lease."""
 stamps={p:base.stamp(base.rel(root,p).stat())for p in refs};nbytes=0
 for p,x in sorted(refs.items()):
  base.final_lease_current(deadline,expires);f,st=base.open_checked(root,x);h=hashlib.sha256();n=0
  with f:
   while True:
    base.final_lease_current(deadline,expires);b=f.read(1024*1024)
    if not b:break
    n+=len(b);h.update(b)
   base.finish(root,x,f,st,h.hexdigest(),n)
  nbytes+=n
 need(all(base.stamp(base.rel(root,p).stat())==st for p,st in stamps.items()),'scoped file changed after union hash revalidation')
 base.final_lease_current(deadline,expires)
 return dict(files=len(refs),bytes=nbytes,all_scoped_actual_sha256_revalidated=True)
def pair_union(root,candidate_manifest,complete_manifest,partial_manifest,complete_receipt_bytes,partial_receipt_bytes,complete_coord_bytes,partial_coord_bytes,complete_ind_bytes,partial_ind_bytes,production=False,actual=None):
 root=P(root).resolve();c=candidate_manifest;cm=complete_manifest;pm=partial_manifest;seed=c['seed_start'];n=c['attempts'];run=c['run']
 if production:
  need(type(actual)is dict and set(actual)=={'candidate_manifest_bytes','source_producer_bytes','source_independent_bytes','source_coordinator_bytes','outer_inventory_bytes','union_review_bytes','union_lease_bytes','complete_verifier_source_bytes','partial_verifier_source_bytes'},'actual source+outer inventory and separate typed union lease required')
  need(base.decode(actual['candidate_manifest_bytes'])==c,'actual candidate manifest bytes mismatch')
  need(run==base.RUN and seed==base.PROD_SEED and n==base.PROD_N,'actual GEN17 union candidate contract')
  meta=base.validate_upstream(root,c,actual['source_producer_bytes'],actual['source_independent_bytes'],actual['source_coordinator_bytes'],True)
  pins=outer_binding(root,meta,actual['outer_inventory_bytes'],cm,pm)
  for x in c['files']:base.small(root,x)
 else:need(root.is_relative_to(P('/tmp'))and run=='SYNTHETIC'and n<=64,'synthetic-only test mode')
 partition=partial.partition_metadata(root,cm,pm,seed,n,production)
 cr=base.decode(complete_receipt_bytes);pr=base.decode(partial_receipt_bytes)
 check_identity(cr,c,cm,pm,partition,production);check_identity(pr,c,cm,pm,partition,production)
 need(cr['candidate_paths']==pr['candidate_paths']and cr['candidate_raw_files']==pr['candidate_raw_files'],'two typed scopes candidate path records mismatch')
 crows,ct=check_complete(cr,cm);prows,pt,missing=check_partial(pr,pm)
 ci=check_ordinals(cr,crows,ct,seed,n);pi=check_ordinals(pr,prows,pt,seed,n)
 ca=independent_authority(run,complete_receipt_bytes,complete_coord_bytes,complete_ind_bytes)
 pa=independent_authority(run,partial_receipt_bytes,partial_coord_bytes,partial_ind_bytes)
 need(ca['independent_verification_lease']!=pa['independent_verification_lease'],'separate scoped independent verification leases required')
 blocked=sorted(set(ci)|set(pi))
 complete_refs=base.maprefs(cm['files']);partial_refs=base.maprefs(pm['files']);other=base.maprefs(pm['nonpath_files'])
 need(not(complete_refs.keys()&partial_refs.keys())and not((complete_refs.keys()|partial_refs.keys())&other.keys()),'GEN17 exact partition refs overlap')
 allrefs=[x for _,x in sorted({**complete_refs,**partial_refs}.items())]
 extra=dict(scoped_sha_revalidated=False)
 if production:
  verified=check_actual_scope_bindings(cr,pr,pins,actual['source_producer_bytes'],actual['source_independent_bytes'],actual['source_coordinator_bytes'],actual['candidate_manifest_bytes'])
  need(base.sha(actual['complete_verifier_source_bytes'])==ca['independent_verifier_sha256'] and base.sha(actual['partial_verifier_source_bytes'])==pa['independent_verifier_sha256'],'actual independent verifier source bytes mismatch')
  here=P(__file__).parent
  need(cr.get('native_cpp_sha256')==pr.get('native_cpp_sha256')==partial.NATIVE_CPP_SHA and cr.get('stream_py_sha256')==pr.get('stream_py_sha256')==partial.ORIGINAL_STREAM_SHA and cr.get('partial_py_sha256')==pr.get('partial_py_sha256')==complete.PARTIAL_PY_SHA and cr.get('canonical_key_source_sha256')==pr.get('canonical_key_source_sha256')==base.KEY_PIN and cr.get('pinned_native_sources')==pr.get('pinned_native_sources')==base.PINS and type(cr.get('native_binary_sha256'))is str and base.HEX.fullmatch(cr['native_binary_sha256'])and cr['native_binary_sha256']==pr.get('native_binary_sha256')and cr.get('partitioned_complete_py_sha256')==base.sha(base.filebytes(here/'partitioned_complete.py')),'two scopes actual canonical/native/source build identities mismatch')
  hashes=dict(verified,outer_inventory_sha256=pins['outer_inventory_sha256'],complete_receipt_sha256=ca['producer_receipt_sha256'],partial_receipt_sha256=pa['producer_receipt_sha256'],complete_terminal_sha256=ca['coordinator_terminal_receipt_sha256'],partial_terminal_sha256=pa['coordinator_terminal_receipt_sha256'],complete_independent_sha256=ca['independent_receipt_sha256'],partial_independent_sha256=pa['independent_receipt_sha256'],complete_independent_verifier_sha256=ca['independent_verifier_sha256'],partial_independent_verifier_sha256=pa['independent_verifier_sha256'],partition_union_py_sha256=base.sha(base.filebytes(__file__)))
  core,deadline,expires=union_lease(run,hashes,actual['union_review_bytes'],actual['union_lease_bytes']);aff=os.sched_getaffinity(0)
  try:
   os.sched_setaffinity(0,{core});recheck=hash_revalidate(root,{**complete_refs,**partial_refs,**other},deadline,expires)
   need(partition==partial.partition_metadata(root,cm,pm,seed,n,True)and pins==outer_binding(root,meta,actual['outer_inventory_bytes'],cm,pm),'GEN17 partition/outer manifest drift after union SHA validation')
   base.exact_candidate_dir(root,c,True)
   for x in c['files']:base.small(root,x)
   base.final_lease_current(deadline,expires)
  finally:os.sched_setaffinity(0,aff)
  extra=dict(hashes,scoped_sha_revalidated=True,scoped_sha_revalidation=recheck,union_review_sha256=base.sha(actual['union_review_bytes']),union_root_hash_lease_sha256=base.sha(actual['union_lease_bytes']))
 return dict(schema=UNION_SCHEMA,scope=UNION_SCOPE,source_run=run,status='GEN17_PARTITION_UNION_REVIEW_PENDING',candidate_manifest_canonical_sha256=base.sha(base.canon(c)),complete_manifest_canonical_sha256=base.sha(base.canon(cm)),partial_manifest_canonical_sha256=base.sha(base.canon(pm)),candidate_terminal_receipt_sha256=c['producer_terminal_receipt_sha256'],candidate_independent_terminal_receipt_sha256=c['independently_verified_terminal_receipt_sha256'],candidate_seed_start=seed,candidate_attempts=n,complete_scope=ca,partial_scope=pa,partition_metadata=partition,gen17_exact_path_inventory_files=len(allrefs),gen17_exact_path_inventory_sha256=base.sha(base.canon(allrefs)+b'\n'),gen17_nonpath_metadata_files=len(other),complete_scope_actual_worker_rows=cr['history_counts']['attempts'],complete_scope_actual_summary_duplicate_rows=cr['history_counts']['complete'],partial_scope_planned_job_openings=pr['planned_job_openings_replayed'],partial_scope_actual_available_worker_rows=pr['actual_available_worker_rows_replayed'],partial_scope_missing_worker_game_indices=missing,partial_scope_missing_worker_game_count=len(missing),partial_planned_attempts_terminal_complete=False,complete_scope_blocked_candidate_ordinals=ci,partial_scope_blocked_candidate_ordinals=pi,blocked_candidate_ordinals=blocked,blocked_game_indices=[seed+i for i in blocked],collision_set_sha256=base.sha(base.canon(blocked)+b'\n'),all_available_gen17_scoped_raw_paths_replayed=True,all_prior_coverage_complete=False,unknown_historical_gaps_retained=True,global_historical_clearance=False,source_gate_approved=False,labels_authorized=False,training_authorized=False,actual_production_scope=production,**extra)
