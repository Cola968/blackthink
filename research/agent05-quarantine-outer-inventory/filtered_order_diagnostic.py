#!/usr/bin/env python3
"""Distinct source-transform diagnostic after E125 original-order failure.
No old filter recomputation, pack body read, engine or row-value output.
"""
import argparse,collections,datetime as dt,hashlib,importlib.util,json,os,pathlib,re,resource,time
P=pathlib.Path
PLAN='5f744683aba467739c2a65c0f878ee628d024342caa49eef289507053340d1e3'
HELPER='4f3e21af178873124f45a349f2d7d337bb4625ece0c36bf094d97136a6fcebb3'
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='E125_FAILED_ORDER_DIAGNOSTIC_ONLY';CAP=65536
KEYS={'position_id','game_index','ply','split','network_symmetry_sha256','reason','tier_A','tier_B'}
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc)
def read_json(raw):
 def unique(pairs):
  d={}
  for k,v in pairs:need(k not in d,'duplicate key');d[k]=v
  return d
 def reject(k):raise ValueError('nonfinite JSON')
 return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
def hx(s):return type(s)is str and re.fullmatch('[a-f0-9]{64}',s)is not None
def helper():
 p=P(__file__).with_name('filtered_prefix_linkage.py');need(sha(p.read_bytes())==HELPER,'exact prior failed proof helper pin')
 sp=importlib.util.spec_from_file_location('filtered_prefix_linkage_helper',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def diagnose(original,filtered,excluded,manifest,expected,guard,source_row):
 """Count everything and certify only the exact independently preregistered transform."""
 old={};nets=set();pairs=set();order=[];byshard=collections.defaultdict(list);oldsplit=collections.Counter()
 for i,r in enumerate(original):
  guard();r=source_row(r);k=r['position_id'];n=r['network_symmetry_sha256'];gp=(r['game_index'],r['ply'])
  need(k not in old and n not in nets and gp not in pairs,'duplicate source identity')
  old[k]=(i,r);nets.add(n);pairs.add(gp);order.append(k);oldsplit[r['split']]+=1
  byshard[(r['split'],int(k[:16],16)%4)].append(k)
 grouporder=[(x['split'],int(x['file'].split('-')[1].split('.')[0]))for x in manifest]
 need(len(grouporder)==len(set(grouporder))==len(manifest),'manifest exact unique groups')
 group_counts=[len(byshard[t])for t in grouporder]
 group_ok=set(byshard)==set(grouporder) and group_counts==[x['rows']for x in manifest]
 grouped=[k for t in grouporder for k in byshard[t]]
 good_order=[];ret=set();retrows=0;novel=dup=equal=changed=0;split=collections.Counter();fields=collections.Counter();novel_schema=0
 for r in filtered:
  guard();retrows+=1
  if type(r)is not dict or not hx(r.get('position_id')):novel+=1;novel_schema+=1;continue
  k=r['position_id']
  if k not in old:novel+=1;continue
  if k in ret:dup+=1;continue
  ret.add(k);good_order.append(k);src=old[k][1];split[src['split']]+=1
  if canon(r)==canon(src):equal+=1
  else:
   changed+=1
   for f in set(src)|set(r):
    if f not in src or f not in r or canon(src[f])!=canon(r[f]):
     need(type(f)is str and len(f)<=96 and all(32<=ord(c)<127 for c in f),'unexpected field name')
     fields[f]+=1
 expected_keep=[k for k in grouped if k in ret];expected_drop=[k for k in grouped if k not in ret]
 original_indices=[old[k][0]for k in good_order]
 original_subsequence=len(good_order)==retrows and all(a<b for a,b in zip(original_indices,original_indices[1:]))
 missing_count=collections.Counter(old[k][1]['split']for k in expected_drop)
 ex_order=[];exseen=set();exr=exnovel=exdup=exbad=0;exsplit=collections.Counter();reasons=collections.Counter();tiers=collections.Counter();schema_mismatches=0
 for e in excluded:
  guard();exr+=1
  if type(e)is not dict or set(e)!=KEYS:schema_mismatches+=1;exbad+=1;continue
  k=e['position_id']
  if not hx(k)or k not in old:exnovel+=1;continue
  if k in exseen:exdup+=1;continue
  exseen.add(k);ex_order.append(k);src=old[k][1];exsplit[src['split']]+=1
  reasonok=e['reason']=='partial_holdout_A_or_B';reasons['partial_holdout_A_or_B'if reasonok else'OTHER']+=1
  typed=type(e['tier_A'])is bool and type(e['tier_B'])is bool
  if typed:tiers[str(int(e['tier_A']))+str(int(e['tier_B']))]+=1
  same=all(canon(e[f])==canon(src[f])for f in KEYS-{'reason','tier_A','tier_B'})
  if not(same and reasonok and typed and (e['tier_A']or e['tier_B'])and k not in ret):exbad+=1
 order_ok=good_order==expected_keep and len(good_order)==retrows
 exorder_ok=ex_order==expected_drop and len(ex_order)==exr
 exset_ok=exseen==set(expected_drop)
 pass_=all((group_ok,len(old)==expected['original'],dict(oldsplit)==expected['original_split'],retrows==expected['filtered'],equal==retrows,not novel,not dup,not changed,dict(split)==expected['filtered_split'],len(expected_drop)==expected['exclusions'],dict(missing_count)==expected['complement_split'],order_ok,exr==expected['exclusions'],not exnovel,not exdup,not exbad,exorder_ok,exset_ok,dict(exsplit)==expected['complement_split'],reasons=={'partial_holdout_A_or_B':expected['exclusions']}))
 def order_digest(ids):return sha(canon([old[k][0]for k in ids]))
 return dict(original_rows=len(old),filtered_rows=retrows,archived_exclusion_rows=exr,original_split=dict(oldsplit),filtered_split=dict(split),complement_split=dict(missing_count),archived_exclusion_split=dict(exsplit),original_group_counts=group_counts,original_group_counts_exact=group_ok,filtered_exact_full_row_matches=equal,filtered_changed_full_rows=changed,filtered_novel_identity_rows=novel,filtered_duplicate_identity_rows=dup,filtered_unrecognized_identity_schema_rows=novel_schema,filtered_differing_field_name_counts=dict(fields),original_global_order_subsequence=original_subsequence,source_manifest_group_order_exact=order_ok,archived_complement_group_order_exact=exorder_ok,archived_complement_exact_set=exset_ok,archived_identity_novel=exnovel,archived_identity_duplicate=exdup,archived_field_reason_or_tier_mismatch=exbad,archived_schema_mismatch=schema_mismatches,archived_reason_counts=dict(reasons),archived_tier_bool_pair_counts=dict(tiers),filtered_actual_source_ordinal_sequence_sha256=order_digest(good_order),filtered_expected_grouped_source_ordinal_sequence_sha256=order_digest(expected_keep),exclusion_actual_source_ordinal_sequence_sha256=order_digest(ex_order),exclusion_expected_grouped_source_ordinal_sequence_sha256=order_digest(expected_drop),exact_source_transform_all_checks=pass_)
def review_doc(runner):
 return dict(schema='AG07_E125_SOURCE_TRANSFORM_DIAGNOSTIC_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,plan_sha256=PLAN,prior_failure_helper_sha256=HELPER,source_filter_code_sha256='6f23fb5da08a1212aa332fc1c8d8cadc411ebafd3d2ea10913332617d4fa9687',source_pack_manifest_sha256='8e3ae70be7ae4800ccb1a2b3a685c7a3c74be093550cb86364d1f75fb9ea63ae',distinct_transform_prereg_after_original_order_failure=True,exact_unchanged_full_rows_and_manifest_order_reviewed=True,archived_exclusion_identity_reason_tier_schema_reviewed=True,no_holdout_recomputation=True,no_pack_body_reads=True,no_raw_values_output=True,no_actual_row_parse_yet=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(bind,cpu,lo,hi,lease_id):
 return dict(schema='AG05_E125_SOURCE_TRANSFORM_DIAGNOSTIC_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bind,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=CAP,max_rss_bytes=256*2**20,exact_input_file_count=3,max_input_bytes=13898347,exclusive_source_transform_diagnostic_only=True,no_other_heavy_jobs=True,actual_row_parsing_authorized=True,actual_legal_replay_authorized=False,holdout_recomputation_authorized=False,derived_pack_reads_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def main():
 m=helper();b9=m.helper();h=b9.h;a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent;pins=[];stats={}
 def load(f,pin,parse=True):
  q=h.path(root,str(f.relative_to(root)));raw=q.read_bytes();need(hx(pin)and sha(raw)==pin,'exact pin '+q.name);pins.append((q,raw));return read_json(raw)if parse else raw
 plan=load(folder/'E125-ORDER-DIAGNOSTIC-PLAN.json',PLAN);p=load(folder/'B8-B9-PREFIX-LINKAGE-PLAN.json',m.PLAN)
 need(plan['inputs']==p['inputs']and plan['source_filter_metadata_refs']==p['source_filter_metadata_refs']and plan['prior_failed_runner_sha256']==HELPER and plan['prior_failed_exit']==1 and plan['diagnostic_only']is True,'distinct fixed diagnostic scope')
 log=load(folder/'E125-PREFIX-ACTUAL.log',plan['prior_failed_log_sha256'],False)
 need(b'too many missing/misordered/novel filtered rows'in log,'exact original fail')
 need(load(folder/'E125-PREFIX-EXIT.txt',plan['prior_failed_exit_sha256'],False)==b'1\n'and not(folder/'E125-PREFIX-ACTUAL.json').exists(),'original failed receipt remains absent')
 load(folder/'ROOT-E125-LINKAGE-LEASE.json',plan['prior_failed_lease_sha256'])
 for r in [plan['source_filter_code'],plan['source_pack_manifest_metadata']]+plan['source_filter_metadata_refs']:
  q=h.path(root,r['path']);ident=tuple(r[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));need(h.identity(q.stat())==ident,'source metadata stat');stats[r['path']]=ident
  d=load(q,r['sha256'],r!=plan['source_filter_code'])
  if r==plan['source_pack_manifest_metadata']:need([dict(file=z['file'],split=z['split'],rows=z['rows'])for z in d['files']]==plan['source_pack_manifest_order'],'exact source pack manifest metadata order')
 # Exact earlier proof receipts and exit files. No broad inventory/pack body read.
 for f,pin in [('E122-B8-ACTUAL.json',b9.B8P),('E122-AG07-ACTUAL.json',b9.B8I),('E124-B9-ACTUAL.json',m.B9P),('E124-AG07-ACTUAL.json',m.B9I)]:load(folder/f,pin)
 for f,pin in [('E115-EARLY-PREFIX-ACTUAL.json',b9.E115P),('E115-AG07-ACTUAL.json',b9.E115I)]:load(folder.parent/'agent04-early-prefix-proof'/f,pin)
 for f in [folder/'E122-B8-EXIT.txt',folder/'E122-AG07-EXIT.txt',folder/'E124-B9-EXIT.txt',folder/'E124-AG07-EXIT.txt',folder.parent/'agent04-early-prefix-proof/E115-EARLY-PREFIX-EXIT.txt',folder.parent/'agent04-early-prefix-proof/E115-AG07-EXIT.txt']:
  raw=f.read_bytes();need(raw==b'0\n','prior terminal exits');pins.append((f,raw))
 runner=sha(P(__file__).read_bytes());rv=h.path(root,x.review);rb=rv.read_bytes();need(canon(read_json(rb))==canon(review_doc(runner)),'exact independent static review')
 lf=h.path(root,x.lease);lb=lf.read_bytes();l=read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=PLAN,prior_failure_helper_sha256=HELPER,source_filter_code_sha256=plan['source_filter_code']['sha256'],source_pack_manifest_sha256=plan['source_pack_manifest_metadata']['sha256'],e125_failed_log_sha256=plan['prior_failed_log_sha256'],e115_producer_sha256=b9.E115P,e115_independent_sha256=b9.E115I,b8_producer_sha256=b9.B8P,b8_independent_sha256=b9.B8I,b9_producer_sha256=m.B9P,b9_independent_sha256=m.B9I,static_review_sha256=sha(rb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id'])and canon(l)==canon(lease_template(bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-utc()).total_seconds()
 def guard():
  need(utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output')
 inputs=plan['inputs'];need(sum(v['bytes']for v in inputs)==13898347,'exact input bytes')
 expected=dict(original=14176,filtered=14126,exclusions=50,original_split=p['original_split'],filtered_split=p['filtered_split'],complement_split=p['complement_split'])
 terminal={};start=time.monotonic();res=diagnose(*(m.stream_rows(root,v,h,guard,terminal)for v in inputs),plan['source_pack_manifest_order'],expected,guard,m.source_row);need(len(terminal)==3,'all input stream digest checks complete')
 rec=dict(schema='AG05_E125_SOURCE_TRANSFORM_DIAGNOSTIC_RECEIPT_V1',status='EXACT_SOURCE_TRANSFORM_REVIEW_PENDING_HOLDOUT_BLOCK'if res['exact_source_transform_all_checks']else'SOURCE_TRANSFORM_DIAGNOSTIC_BLOCK',source_run=RUN,scope_id=SCOPE,bindings=bind,root_lease_sha256=sha(lb),**res,actual_input_bytes=13898347,original_e125_failure_preserved=True,original_order_gate_relaxed=False,no_raw_values_output=True,original_full_histories_previously_independently_replayed_e115=True,actual_legal_replay=False,old_filter_decision_recomputed=False,teacher_recomputed=False,derived_pack_body_reads=False,unknown_missing_holdout_categories=8,historical_holdout_status='PARTIAL_COMMITTED_ONLY_LOCAL_MISSING',all_prior_coverage_complete=False,global_historical_clearance=False,no_alias_dedupe_authorized=True,no_source=True,no_labels=True,no_training=True,wall_seconds=time.monotonic()-start)
 raw=canon(rec);need(len(raw)<=CAP,'receipt cap')
 guard()
 with out.open('xb')as q:q.write(raw);q.flush();os.fsync(q.fileno())
 need(out.read_bytes()==raw,'receipt readback')
 for p,v in {**terminal,**stats}.items():need(h.identity(h.path(root,p).stat())==v,'terminal full stat drift')
 for q,old in pins+[(lf,lb),(rv,rb)]:need(q.read_bytes()==old,'terminal control pin drift')
 guard();print(sha(raw),rec['status'])
if __name__=='__main__':main()
