#!/usr/bin/env python3
"""Read only exact B8/B9 and E115 retained JSONL under a later root linkage lease.
No chess engine, no re-search, no old holdout recomputation, no pack reads.
"""
import argparse,collections,datetime as dt,hashlib,importlib.util,json,os,pathlib,re,resource,time
P=pathlib.Path
PLAN='d92ac6fa5666dcd67f4f1422f5aab3182870ecf44b86e2d65424b4b4271cc6bb'
B9_HELPER='5250f874465c1f5acbabe166bbb57915ace1631eb9a7d512762c7603b1b987f0'
B9P='08dcd40711b82ce390ec8c9f39ab04af6af0515f4647d6f653a387ca6833416c';B9I='99a3988d7a04614f938ed3b0d70a221153e6cefa96a4a9c49df9f6339d1e0818'
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='B8_B9_E115_RETAINED_SUBSEQUENCE_LINKAGE';CAP=65536
KEYS={'ply','fen','position_id','score_cp','mate','bestmove','game_index','split','result_stm','phase','network_symmetry_sha256','source_score_cp','source_bestmove','teacher_actual_nodes','teacher_depth','teacher_requested_nodes'}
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
 p=P(__file__).with_name('hash_b9.py');need(sha(p.read_bytes())==B9_HELPER,'exact B9 reviewed helper')
 spec=importlib.util.spec_from_file_location('hash_b9_helper',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def source_row(x):
 need(type(x)is dict and set(x)==KEYS and hx(x['position_id'])and hx(x['network_symmetry_sha256'])and type(x['game_index'])is int and 0<=x['game_index']<2000 and type(x['ply'])is int and x['ply']>=0 and x['split']in ('train','validation') and type(x['fen'])is str and len(x['fen'].split())==6,'exact original E115 retained row schema')
 return x
def row_key(x):return x['network_symmetry_sha256']
def reconcile(original,filtered,excluded,counts,guard):
 """Ordered full canonical object equality. Keep complement and archived row hashes only."""
 old_count=collections.Counter();new_count=collections.Counter();miss_count=collections.Counter()
 seen_net=set();seen_pos=set();seen_gp=set();miss=[];ordered=hashlib.sha256();old_digest=hashlib.sha256();new_digest=hashlib.sha256()
 next_filtered=next(filtered,None);filtered_ordinal=0;source_n=0
 for ordinal,row in enumerate(original):
  guard();source_n+=1;row=source_row(row);k=row_key(row);p=row['position_id'];gp=(row['game_index'],row['ply']);need(k not in seen_net and p not in seen_pos and gp not in seen_gp,'source identity duplicate')
  seen_net.add(k);seen_pos.add(p);seen_gp.add(gp);old_count[row['split']]+=1;rd=sha(canon(row));old_digest.update(bytes.fromhex(rd))
  if next_filtered is not None and row_key(source_row(next_filtered))==k:
   need(canon(row)==canon(next_filtered),'filtered changed full original row')
   new_count[row['split']]+=1;new_digest.update(bytes.fromhex(rd));ordered.update(canon([ordinal,filtered_ordinal,rd]));filtered_ordinal+=1;next_filtered=next(filtered,None)
  else:
   miss_count[row['split']]+=1;miss.append((ordinal,row,rd));need(len(miss)<=counts['missing'],'too many missing/misordered/novel filtered rows')
 need(next_filtered is None and source_n==counts['original'] and filtered_ordinal==counts['filtered']and len(miss)==counts['missing'] and dict(old_count)==counts['original_split']and dict(new_count)==counts['filtered_split']and dict(miss_count)==counts['missing_split'],'exact ordered filtered subsequence and complement counts')
 by_net={row_key(x):(o,x,d)for o,x,d in miss};by_pos={x['position_id']:(o,x,d)for o,x,d in miss};seen=set();arch=[];unknown=set();schemas=collections.Counter()
 for ix,e in enumerate(excluded):
  guard();need(type(e)is dict and e.get('split')in ('train','validation')and e.get('reason')=='partial_holdout_A_or_B','archived reason/split schema')
  matches=[]
  if 'network_symmetry_sha256'in e:need(hx(e['network_symmetry_sha256'])and e['network_symmetry_sha256']in by_net,'archived network identity mismatch');matches.append(by_net[e['network_symmetry_sha256']])
  if 'position_id'in e:need(hx(e['position_id']) and e['position_id']in by_pos,'archived position identity mismatch');matches.append(by_pos[e['position_id']])
  need(matches and all(x[0]==matches[0][0]for x in matches),'no unique archived exact original identity')
  o,orig,d=matches[0];need(o not in seen and e['split']==orig['split'],'archived duplicate/split mismatch')
  for k in set(e)&KEYS:need(canon(e[k])==canon(orig[k]),'archived field differs from exact E115 row: '+k)
  seen.add(o);unknown.update(set(e)-KEYS-{'reason'});schemas[','.join(sorted(e))]+=1
  arch.append(dict(archived_ordinal=ix,source_ordinal=o,source_row_sha256=d,archived_row_sha256=sha(canon(e)),split=e['split'],archived_reason=e['reason']))
 need(len(arch)==counts['missing'] and seen=={o for o,_,_ in miss},'exact archived exclusion identity complement')
 return dict(original_rows=source_n,filtered_rows=filtered_ordinal,complement_rows=len(miss),original_split=dict(old_count),filtered_split=dict(new_count),complement_split=dict(miss_count),original_ordered_full_row_digest_sha256=old_digest.hexdigest(),filtered_ordered_full_row_digest_sha256=new_digest.hexdigest(),ordered_subsequence_link_sha256=ordered.hexdigest(),archived_exclusion_links=arch,archived_exclusion_links_sha256=sha(canon(arch)),archived_schema_counts=dict(schemas),archived_nonidentity_fields_uninterpreted=sorted(unknown),all_archived_exclusion_identities_exact=True)
def stream_rows(root,ref,h,guard,terminal):
 p=h.path(root,ref['path']);ident=tuple(ref[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));need(h.identity(p.stat())==ident,'full initial stat pin')
 total=n=0;md=hashlib.sha256();fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as f:
  need(h.identity(os.fstat(f.fileno()))==ident,'opened file identity')
  while True:
   guard();raw=f.readline(8193)
   if not raw:break
   total+=len(raw);n+=1;need(len(raw)<=8192 and raw.endswith(b'\n')and total<=ref['bytes']and n<=ref['rows'],'bounded exact JSONL')
   md.update(raw);yield read_json(raw)
  need(h.identity(os.fstat(f.fileno()))==ident,'open input changed')
 need(h.identity(p.stat())==ident and total==ref['bytes']and n==ref['rows']and md.hexdigest()==ref['sha256'],'exact input byte digest and row count')
 terminal[ref['path']]=ident
def review_doc(runner):
 return dict(schema='AG07_B8_B9_PREFIX_LINKAGE_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,plan_sha256=PLAN,b9_helper_sha256=B9_HELPER,b9_producer_sha256=B9P,b9_independent_sha256=B9I,exact_ordered_full_row_subsequence_reviewed=True,exact_archived_complement_reason_identity_reviewed=True,existing_e115_full_history_proof_not_recomputed=True,old_holdout_filter_not_recomputed=True,unknown_missing_holdout_categories=8,no_actual_row_parse_yet=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(bind,cpu,lo,hi,lease_id):
 return dict(schema='AG05_B8_B9_PREFIX_LINKAGE_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bind,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=CAP,max_rss_bytes=256*2**20,exact_input_file_count=3,max_input_bytes=13898347,exclusive_prefix_linkage_only=True,no_other_heavy_jobs=True,actual_row_parsing_authorized=True,actual_legal_replay_authorized=False,old_holdout_recomputation_authorized=False,derived_pack_reads_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def main():
 b9=helper();h=b9.h;a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent;pins=[]
 def load(f,pin):
  q=h.path(root,str(f.relative_to(root)));raw=q.read_bytes();need(hx(pin)and sha(raw)==pin,'exact pin '+q.name);pins.append((q,raw));return read_json(raw)
 plan=load(folder/'B8-B9-PREFIX-LINKAGE-PLAN.json',PLAN);ep=load(folder.parent/'agent04-early-prefix-proof/E115-EARLY-PREFIX-ACTUAL.json',b9.E115P);ei=load(folder.parent/'agent04-early-prefix-proof/E115-AG07-ACTUAL.json',b9.E115I)
 bp=load(folder/'E122-B8-ACTUAL.json',b9.B8P);bi=load(folder/'E122-AG07-ACTUAL.json',b9.B8I);b9plan=load(folder/'HASH-B9-EXPLICIT-EXCLUSIONS-PLAN.json',b9.PLAN)
 b9p=load(folder/'E124-B9-ACTUAL.json',B9P);b9i=load(folder/'E124-AG07-ACTUAL.json',B9I)
 for f in (folder/'E122-B8-EXIT.txt',folder/'E122-AG07-EXIT.txt',folder.parent/'agent04-early-prefix-proof/E115-EARLY-PREFIX-EXIT.txt',folder.parent/'agent04-early-prefix-proof/E115-AG07-EXIT.txt',folder/'E124-B9-EXIT.txt',folder/'E124-AG07-EXIT.txt'):
  raw=f.read_bytes();need(raw==b'0\n','actual terminal exit');pins.append((f,raw))
 docs=[];meta_stats={}
 for r in plan['source_filter_metadata_refs']:
  q=h.path(root,r['path']);ident=tuple(r[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));need(h.identity(q.stat())==ident,'source doc stat')
  docs.append(load(q,r['sha256']));meta_stats[r['path']]=ident
 f=b9.validate(b9plan,*docs,ep,ei,bp,bi)
 need(b9p['schema']=='AG05_B9_HASH_ONLY_RECEIPT_V1' and b9i['schema']=='AG07_B9_HASH_ONLY_TERMINAL_INDEPENDENT_V1'and b9i['producer_receipt_sha256']==B9P and b9i['independent_exact_file_digest_equality']is True and b9p['files']==b9i['files']==[dict(path=f['path'],sha256=f['expected_sha256'],bytes=f['bytes'],matched_previous_pin=True)] and b9p['files_sha256']==b9i['files_sha256']==sha(canon(b9p['files'])) and b9p['actual_row_parsing']is b9i['actual_row_parsing']is False and b9p['actual_bytes_hashed']==b9i['actual_bytes_hashed']==14132 and b9p['source_metadata_refs']==b9i['source_metadata_refs']==plan['source_filter_metadata_refs'] and b9p['unknown_missing_holdout_categories']==b9i['unknown_missing_holdout_categories']==8,'exact B9 independent byte proof')
 inputs=plan['inputs'];need([v['rows']for v in inputs]==[14176,14126,50]and sum(v['bytes']for v in inputs)==13898347 and inputs[0]['sha256']==docs[0]['source_candidate_sha256'] and inputs[1]['sha256']==bp['files'][0]['sha256'] and inputs[2]['sha256']==f['expected_sha256'],'fixed exact input scope')
 runner=sha(P(__file__).read_bytes());rv=h.path(root,x.review);rb=rv.read_bytes();need(canon(read_json(rb))==canon(review_doc(runner)),'exact independent static review')
 lf=h.path(root,x.lease);lb=lf.read_bytes();l=read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=PLAN,b9_helper_sha256=B9_HELPER,e115_producer_sha256=b9.E115P,e115_independent_sha256=b9.E115I,b8_producer_sha256=b9.B8P,b8_independent_sha256=b9.B8I,b9_producer_sha256=B9P,b9_independent_sha256=B9I,static_review_sha256=sha(rb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id'])and canon(l)==canon(lease_template(bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-utc()).total_seconds()
 def guard():
  need(utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output')
 counts=dict(original=14176,filtered=14126,missing=50,original_split=plan['original_split'],filtered_split=plan['filtered_split'],missing_split=plan['complement_split'])
 terminal={};start=time.monotonic();res=reconcile(*(stream_rows(root,v,h,guard,terminal)for v in inputs),counts,guard);need(len(terminal)==3,'all input stream digest checks complete')
 rec=dict(schema='AG05_B8_B9_PREFIX_LINKAGE_RECEIPT_V1',status='SCOPED_EXACT_ORDERED_PREFIX_AND_ARCHIVED_COMPLEMENT_REVIEW_PENDING_HOLDOUT_BLOCK',source_run=RUN,scope_id=SCOPE,bindings=bind,root_lease_sha256=sha(lb),input_refs=inputs,**res,actual_input_bytes=13898347,original_full_histories_previously_independently_replayed_e115=True,actual_legal_replay=False,old_filter_decision_recomputed=False,teacher_recomputed=False,derived_pack_reads=False,unknown_missing_holdout_categories=8,historical_holdout_status='PARTIAL_COMMITTED_ONLY_LOCAL_MISSING',all_prior_coverage_complete=False,global_historical_clearance=False,no_alias_dedupe_authorized=True,no_source=True,no_labels=True,no_training=True,wall_seconds=time.monotonic()-start)
 raw=canon(rec);need(len(raw)<=CAP,'receipt cap')
 guard()
 with out.open('xb')as q:q.write(raw);q.flush();os.fsync(q.fileno())
 need(out.read_bytes()==raw,'receipt readback')
 for p,v in {**terminal,**meta_stats}.items():need(h.identity(h.path(root,p).stat())==v,'terminal full stat drift')
 for q,old in pins+[(lf,lb),(rv,rb)]:need(q.read_bytes()==old,'terminal control pin drift')
 guard();print(sha(raw),res['filtered_rows'],res['complement_rows'])
if __name__=='__main__':main()
