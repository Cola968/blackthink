#!/usr/bin/env python3
"""Independent source-transform diagnostic after original E125 order failure. No holdout recompute."""
import argparse,collections as C,datetime as dt,os,pathlib,re,resource,time
import verify_zip1 as v
import verify_filtered_prefix_linkage as link
P=pathlib.Path
RUN=v.RUN;SCOPE='E125_FAILED_ORDER_DIAGNOSTIC_ONLY'
PINS={**{k:link.PINS[k]for k in ('e115_producer','e115_independent','b8_producer','b8_independent','b9_producer','b9_independent')},'plan':'5f744683aba467739c2a65c0f878ee628d024342caa49eef289507053340d1e3','linkage_plan':link.PINS['plan'],'runner':'dc3a26435bc07ce59d97fc58691a2a176c4e0727b169050f74f0e66781396490','review':'23d22825a3c5e6bea9ef0f370fbf6c1b4088888884031c039dfc697a8915a30f','prior_failed_runner':link.PINS['runner'],'failed_log':'87c9546f19529f4fac71542124147e4b58886795b90bee94683a5ca76d174d10','failed_exit':'4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865','failed_lease':'b8507399acb0b6318b1175728391fb0ac1bb3726da5c2dc12416ff0f0c3858b3'}
HELPER='55173db98403ad922519fb8922c37e65cd7d8450cfa234ae4b2bf74774da818a';ZIP_HELPER=link.ZIP_HELPER
req=v.req;sha=v.digest;canon=v.canon
KEYS={'position_id','game_index','ply','split','network_symmetry_sha256','reason','tier_A','tier_B'}
def hx(s):return type(s)is str and re.fullmatch('[a-f0-9]{64}',s)is not None
def diagnose(original,filtered,excluded,manifest,expected,guard):
 # Independently stable-sort original ordinal indices by pinned manifest bucket, then compare observed sequences.
 order=[];pos={};net=set();gp=set();oldsplit=C.Counter();bucket=C.Counter()
 groups=[(x['split'],int(P(x['file']).stem.split('-')[1]))for x in manifest];rank={x:i for i,x in enumerate(groups)};req(len(rank)==len(groups),'unique manifest groups')
 def key(x):return x['split'],int(x['position_id'][:16],16)%4
 for r in original:
  guard();link.rowcheck(r);k=r['position_id'];n=r['network_symmetry_sha256'];g=(r['game_index'],r['ply']);req(k not in pos and n not in net and g not in gp,'duplicate source identity')
  pos[k]=len(order);order.append(r);net.add(n);gp.add(g);oldsplit[r['split']]+=1;bucket[key(r)]+=1
 group_counts=[bucket[t]for t in groups];group_ok=set(bucket)==set(groups)and group_counts==[x['rows']for x in manifest]
 grouped=sorted(range(len(order)),key=lambda i:(rank.get(key(order[i]),len(rank)),i))
 kept=set();actual=[];retrows=novel=dup=equal=changed=novel_schema=0;split=C.Counter();fields=C.Counter()
 for x in filtered:
  guard();retrows+=1
  if type(x)is not dict or not hx(x.get('position_id')):novel+=1;novel_schema+=1;continue
  k=x['position_id']
  if k not in pos:novel+=1;continue
  i=pos[k]
  if i in kept:dup+=1;continue
  kept.add(i);actual.append(i);r=order[i];split[r['split']]+=1
  if canon(x)==canon(r):equal+=1
  else:
   changed+=1
   for f in set(x)|set(r):
    if f not in x or f not in r or canon(x[f])!=canon(r[f]):
     req(type(f)is str and len(f)<=96 and all(32<=ord(c)<127 for c in f),'unexpected field name');fields[f]+=1
 expect_keep=[i for i in grouped if i in kept];expect_drop=[i for i in grouped if i not in kept];missing=C.Counter(order[i]['split']for i in expect_drop)
 seen=set();exorder=[];exr=exnovel=exdup=exbad=schema_mismatch=0;exsplit=C.Counter();reasons=C.Counter();tiers=C.Counter()
 for x in excluded:
  guard();exr+=1
  if type(x)is not dict or set(x)!=KEYS:schema_mismatch+=1;exbad+=1;continue
  k=x['position_id']
  if not hx(k)or k not in pos:exnovel+=1;continue
  i=pos[k]
  if i in seen:exdup+=1;continue
  seen.add(i);exorder.append(i);r=order[i];exsplit[r['split']]+=1
  reason=x['reason']=='partial_holdout_A_or_B';reasons['partial_holdout_A_or_B'if reason else'OTHER']+=1
  typed=type(x['tier_A'])is bool and type(x['tier_B'])is bool
  if typed:tiers[str(int(x['tier_A']))+str(int(x['tier_B']))]+=1
  if not(all(canon(x[f])==canon(r[f])for f in KEYS-{'reason','tier_A','tier_B'})and reason and typed and(x['tier_A']or x['tier_B'])and i not in kept):exbad+=1
 origin_order=len(actual)==retrows and all(a<b for a,b in zip(actual,actual[1:]))
 order_ok=actual==expect_keep and len(actual)==retrows;exorder_ok=exorder==expect_drop and len(exorder)==exr;exset_ok=seen==set(expect_drop)
 good=all((group_ok,len(order)==expected['original'],dict(oldsplit)==expected['original_split'],retrows==expected['filtered'],equal==retrows,not novel,not dup,not changed,dict(split)==expected['filtered_split'],len(expect_drop)==expected['exclusions'],dict(missing)==expected['complement_split'],order_ok,exr==expected['exclusions'],not exnovel,not exdup,not exbad,exorder_ok,exset_ok,dict(exsplit)==expected['complement_split'],reasons=={'partial_holdout_A_or_B':expected['exclusions']}))
 digest=lambda x:sha(canon(x))
 return dict(original_rows=len(order),filtered_rows=retrows,archived_exclusion_rows=exr,original_split=dict(oldsplit),filtered_split=dict(split),complement_split=dict(missing),archived_exclusion_split=dict(exsplit),original_group_counts=group_counts,original_group_counts_exact=group_ok,filtered_exact_full_row_matches=equal,filtered_changed_full_rows=changed,filtered_novel_identity_rows=novel,filtered_duplicate_identity_rows=dup,filtered_unrecognized_identity_schema_rows=novel_schema,filtered_differing_field_name_counts=dict(fields),original_global_order_subsequence=origin_order,source_manifest_group_order_exact=order_ok,archived_complement_group_order_exact=exorder_ok,archived_complement_exact_set=exset_ok,archived_identity_novel=exnovel,archived_identity_duplicate=exdup,archived_field_reason_or_tier_mismatch=exbad,archived_schema_mismatch=schema_mismatch,archived_reason_counts=dict(reasons),archived_tier_bool_pair_counts=dict(tiers),filtered_actual_source_ordinal_sequence_sha256=digest(actual),filtered_expected_grouped_source_ordinal_sequence_sha256=digest(expect_keep),exclusion_actual_source_ordinal_sequence_sha256=digest(exorder),exclusion_expected_grouped_source_ordinal_sequence_sha256=digest(expect_drop),exact_source_transform_all_checks=good)
def lease_doc(l,b):
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent diagnostic lease')
 expected=dict(schema='AG07_E125_SOURCE_TRANSFORM_DIAGNOSTIC_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=b,producer_exit=0,no_active_source_transform_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_rss_bytes=256*2**20,exact_input_file_count=3,max_input_bytes=13898347,exclusive_source_transform_diagnostic_only=True,actual_row_parsing_authorized=True,actual_legal_replay_authorized=False,holdout_recomputation_authorized=False,derived_pack_reads_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return hi
def main():
 a=argparse.ArgumentParser()
 for k in ('root','plan','linkage-plan','runner','review','prior-failed-runner','failed-log','failed-exit','failed-lease','e115-producer','e115-independent','b8-producer','b8-independent','b9-producer','b9-independent','producer-lease','producer-receipt','verification-lease','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names=[*PINS,'producer_lease','producer_receipt','verification_lease'];raw={k:v.path(root,getattr(q,k)).read_bytes()for k in names}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact pin '+k)
 req(sha(P(link.__file__).read_bytes())==HELPER and sha(P(v.__file__).read_bytes())==ZIP_HELPER,'own exact independent helper')
 b={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};b['verifier_sha256']=sha(P(__file__).read_bytes());b['independent_linkage_helper_sha256']=HELPER;b['independent_hash_helper_sha256']=ZIP_HELPER
 l=v.decode(raw['verification_lease']);expiry=lease_doc(l,b);req(len(os.sched_getaffinity(0))==1,'one CPU');resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(expiry-v.now()).total_seconds()
 def guard():
  req(v.now()<expiry and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan=v.decode(raw['plan']);lp=v.decode(raw['linkage_plan']);prod=v.decode(raw['producer_receipt']);pl=v.decode(raw['producer_lease'])
 req(plan['inputs']==lp['inputs']and plan['source_filter_metadata_refs']==lp['source_filter_metadata_refs']and plan['prior_failed_runner_sha256']==PINS['prior_failed_runner'] and plan['prior_failed_exit']==1 and plan['diagnostic_only']is True and raw['failed_exit']==b'1\n'and b'too many missing/misordered/novel filtered rows'in raw['failed_log'],'original failed gate exact')
 folder=v.path(root,q.plan).parent;req(not(folder/'E125-PREFIX-ACTUAL.json').exists(),'prior failed receipt absent')
 metadata={}
 for r in [plan['source_filter_code'],plan['source_pack_manifest_metadata']]+plan['source_filter_metadata_refs']:
  p=v.path(root,r['path']);s=tuple(r[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));req(v.ident(p.stat())==s,'source metadata stat');bb=p.read_bytes();req(len(bb)==r['bytes']and sha(bb)==r['sha256']and v.ident(p.stat())==s,'metadata pin');metadata[r['path']]=(s,bb)
  if r==plan['source_pack_manifest_metadata']:
   m=v.decode(bb);req(m['train_authorization']is False and [dict(file=x['file'],split=x['split'],rows=x['rows'])for x in m['files']]==plan['source_pack_manifest_order'],'exact original manifest order')
 for n in ('E122-B8-EXIT.txt','E122-AG07-EXIT.txt','E124-B9-EXIT.txt','E124-AG07-EXIT.txt'):req((folder/n).read_bytes()==b'0\n','actual prior external exit')
 early=v.path(root,q.e115_producer).parent
 for n in ('E115-EARLY-PREFIX-EXIT.txt','E115-AG07-EXIT.txt'):req((early/n).read_bytes()==b'0\n','actual prior external exit')
 pbnd=dict(runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],prior_failure_helper_sha256=PINS['prior_failed_runner'],source_filter_code_sha256=plan['source_filter_code']['sha256'],source_pack_manifest_sha256=plan['source_pack_manifest_metadata']['sha256'],e125_failed_log_sha256=PINS['failed_log'],e115_producer_sha256=PINS['e115_producer'],e115_independent_sha256=PINS['e115_independent'],b8_producer_sha256=PINS['b8_producer'],b8_independent_sha256=PINS['b8_independent'],b9_producer_sha256=PINS['b9_producer'],b9_independent_sha256=PINS['b9_independent'],static_review_sha256=PINS['review'])
 req(prod['schema']=='AG05_E125_SOURCE_TRANSFORM_DIAGNOSTIC_RECEIPT_V1' and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']in ('EXACT_SOURCE_TRANSFORM_REVIEW_PENDING_HOLDOUT_BLOCK','SOURCE_TRANSFORM_DIAGNOSTIC_BLOCK')and prod['bindings']==pbnd==pl['bindings']and prod['root_lease_sha256']==b['producer_lease_sha256'],'exact producer receipt')
 for k in ('original_order_gate_relaxed','actual_legal_replay','old_filter_decision_recomputed','teacher_recomputed','derived_pack_body_reads','all_prior_coverage_complete','global_historical_clearance'):req(prod[k]is False,'producer scope '+k)
 for k in ('original_e125_failure_preserved','no_raw_values_output','original_full_histories_previously_independently_replayed_e115','no_alias_dedupe_authorized','no_source','no_labels','no_training'):req(prod[k]is True,'producer scope '+k)
 req(prod['unknown_missing_holdout_categories']==8 and prod['historical_holdout_status']=='PARTIAL_COMMITTED_ONLY_LOCAL_MISSING','historical unknowns retained')
 expected=dict(original=14176,filtered=14126,exclusions=50,original_split=lp['original_split'],filtered_split=lp['filtered_split'],complement_split=lp['complement_split']);stamps={}
 result=diagnose(*(link.stream(root,x,guard,stamps)for x in plan['inputs']),plan['source_pack_manifest_order'],expected,guard)
 req(len(stamps)==3 and all(prod[k]==x for k,x in result.items()) and (prod['status']=='EXACT_SOURCE_TRANSFORM_REVIEW_PENDING_HOLDOUT_BLOCK')==result['exact_source_transform_all_checks'],'exact independent diagnostic findings including BLOCK')
 def terminal():
  guard()
  for n,s in stamps.items():req(v.ident(v.path(root,n).stat())==s,'terminal input identity drift')
  for n,(s,x) in metadata.items():p=v.path(root,n);req(v.ident(p.stat())==s and p.read_bytes()==x,'terminal metadata drift')
  for k in names:req(v.path(root,getattr(q,k)).read_bytes()==raw[k],'terminal control drift')
  req(not(folder/'E125-PREFIX-ACTUAL.json').exists(),'prior failed receipt still absent');guard()
 terminal();out=root/q.out;req(out.parent==folder and not out.exists(),'fresh receipt')
 receipt=dict(schema='AG07_E125_SOURCE_TRANSFORM_DIAGNOSTIC_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='EXACT_SOURCE_TRANSFORM_INDEPENDENT_HOLDOUT_BLOCK'if result['exact_source_transform_all_checks']else'SOURCE_TRANSFORM_DIAGNOSTIC_INDEPENDENT_BLOCK',bindings=b,producer_receipt_sha256=b['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],**result,exact_independent_diagnostic_findings_equality=True,actual_input_bytes=13898347,original_e125_failure_preserved=True,original_order_gate_relaxed=False,no_raw_values_output=True,original_full_histories_previously_independently_replayed_e115=True,actual_legal_replay=False,old_filter_decision_recomputed=False,teacher_recomputed=False,derived_pack_body_reads=False,unknown_missing_holdout_categories=8,historical_holdout_status='PARTIAL_COMMITTED_ONLY_LOCAL_MISSING',all_prior_coverage_complete=False,global_historical_clearance=False,no_alias_dedupe_authorized=True,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=65536,'receipt cap')
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
