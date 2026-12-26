#!/usr/bin/env python3
"""Independent full-row ordered subset/complement linkage of exact previously hashed historical data."""
import argparse,collections as C,datetime as dt,hashlib,os,pathlib,re,resource,time
import verify_zip1 as v
import verify_hash_b9 as nine
P=pathlib.Path
RUN=v.RUN;SCOPE='B8_B9_E115_RETAINED_SUBSEQUENCE_LINKAGE'
PINS={'plan':'d92ac6fa5666dcd67f4f1422f5aab3182870ecf44b86e2d65424b4b4271cc6bb','runner':'4f3e21af178873124f45a349f2d7d337bb4625ece0c36bf094d97136a6fcebb3','review':'6190531013bf2212774dee9512e7c389f19b47b96638a7138e4c1b74ec0293ee','e115_producer':nine.PINS['e115_producer'],'e115_independent':nine.PINS['e115_independent'],'b8_producer':nine.PINS['b8_producer'],'b8_independent':nine.PINS['b8_independent'],'b9_producer':'08dcd40711b82ce390ec8c9f39ab04af6af0515f4647d6f653a387ca6833416c','b9_independent':'99a3988d7a04614f938ed3b0d70a221153e6cefa96a4a9c49df9f6339d1e0818','b9_plan':nine.PINS['plan'],'prior':nine.PINS['prior'],'additive':nine.PINS['additive']}
HELPER='f05e5ec455a6c1ebc51edb8fe2e057c1df034fa1fe5960aaa97aa4c759e601fd';ZIP_HELPER=nine.HELPER
req=v.req;sha=v.digest;canon=v.canon
KEYS={'ply','fen','position_id','score_cp','mate','bestmove','game_index','split','result_stm','phase','network_symmetry_sha256','source_score_cp','source_bestmove','teacher_actual_nodes','teacher_depth','teacher_requested_nodes'}
def rowcheck(x):
 req(type(x)is dict and set(x)==KEYS and all(type(x[k])is str and re.fullmatch('[a-f0-9]{64}',x[k])for k in ('position_id','network_symmetry_sha256'))and type(x['game_index'])is int and 0<=x['game_index']<2000 and type(x['ply'])is int and x['ply']>=0 and x['split']in ('train','validation') and type(x['fen'])is str and len(x['fen'].split())==6,'exact original E115 retained row schema')
def reconcile(original,filtered,excluded,counts,guard):
 # Independently index original rows, then walk filtered order by increasing source ordinal.
 bynet={};bypos={};gp=set();source=[];old_count=C.Counter();new_count=C.Counter();old_digest=hashlib.sha256();new_digest=hashlib.sha256();ordered=hashlib.sha256()
 for j,x in enumerate(original):
  guard();rowcheck(x);k=x['network_symmetry_sha256'];p=x['position_id'];g=(x['game_index'],x['ply']);req(k not in bynet and p not in bypos and g not in gp,'source duplicate')
  bynet[k]=j;bypos[p]=j;gp.add(g);d=sha(canon(x));source.append((x,d));old_count[x['split']]+=1;old_digest.update(bytes.fromhex(d))
 selected=set();last=-1;new_n=0
 for j,x in enumerate(filtered):
  guard();rowcheck(x);k=x['network_symmetry_sha256'];req(k in bynet,'novel filtered row');o=bynet[k];req(o>last and o not in selected and canon(source[o][0])==canon(x),'filtered full-row/order drift');last=o;selected.add(o);d=source[o][1];new_count[x['split']]+=1;new_digest.update(bytes.fromhex(d));ordered.update(canon([o,j,d]));new_n+=1
 miss=set(range(len(source)))-selected;miss_count=C.Counter(source[o][0]['split']for o in miss)
 req((len(source),new_n,len(miss))==(counts['original'],counts['filtered'],counts['missing']) and dict(old_count)==counts['original_split']and dict(new_count)==counts['filtered_split']and dict(miss_count)==counts['missing_split'],'exact subset and complement counts')
 seen=set();arch=[];unknown=set();schemas=C.Counter()
 for ix,x in enumerate(excluded):
  guard();req(type(x)is dict and x.get('split')in ('train','validation')and x.get('reason')=='partial_holdout_A_or_B','archived reason/split schema');ident=[]
  if 'network_symmetry_sha256'in x:req(x['network_symmetry_sha256']in bynet,'unknown archived network identity');ident.append(bynet[x['network_symmetry_sha256']])
  if 'position_id'in x:req(x['position_id']in bypos,'unknown archived position identity');ident.append(bypos[x['position_id']])
  req(ident and len(set(ident))==1 and ident[0]in miss and ident[0]not in seen,'archived exact single complement identity');o=ident[0];r,d=source[o]
  req(x['split']==r['split']and all(canon(x[k])==canon(r[k])for k in set(x)&KEYS),'archived original field drift')
  seen.add(o);unknown.update(set(x)-KEYS-{'reason'});schemas[','.join(sorted(x))]+=1
  arch.append(dict(archived_ordinal=ix,source_ordinal=o,source_row_sha256=d,archived_row_sha256=sha(canon(x)),split=x['split'],archived_reason=x['reason']))
 req(seen==miss and len(arch)==counts['missing'],'exact archived complement equality')
 return dict(original_rows=len(source),filtered_rows=new_n,complement_rows=len(miss),original_split=dict(old_count),filtered_split=dict(new_count),complement_split=dict(miss_count),original_ordered_full_row_digest_sha256=old_digest.hexdigest(),filtered_ordered_full_row_digest_sha256=new_digest.hexdigest(),ordered_subsequence_link_sha256=ordered.hexdigest(),archived_exclusion_links=arch,archived_exclusion_links_sha256=sha(canon(arch)),archived_schema_counts=dict(schemas),archived_nonidentity_fields_uninterpreted=sorted(unknown),all_archived_exclusion_identities_exact=True)
def stream(root,ref,guard,stamps):
 p=v.path(root,ref['path']);s=tuple(ref[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));fd,identity=v.open_checked(p,ref['bytes']);req(s==identity,'exact planned stat');h=hashlib.sha256();n=size=0
 with fd:
  while True:
   guard();b=fd.readline(8193)
   if not b:break
   n+=1;size+=len(b);req(len(b)<=8192 and b.endswith(b'\n')and n<=ref['rows']and size<=ref['bytes'],'bounded row stream');h.update(b);yield v.decode(b)
  req(v.ident(os.fstat(fd.fileno()))==s,'input fd drift')
 req(v.ident(p.stat())==s and n==ref['rows']and size==ref['bytes']and h.hexdigest()==ref['sha256'],'exact input SHA/count');stamps[ref['path']]=s
def lease_doc(l,b):
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent row linkage lease')
 expected=dict(schema='AG07_B8_B9_PREFIX_LINKAGE_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=b,producer_exit=0,no_active_prefix_linkage_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_rss_bytes=256*2**20,exact_input_file_count=3,max_input_bytes=13898347,exclusive_prefix_linkage_only=True,actual_row_parsing_authorized=True,actual_legal_replay_authorized=False,old_holdout_recomputation_authorized=False,derived_pack_reads_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return hi
def main():
 a=argparse.ArgumentParser()
 for k in ('root','plan','runner','review','e115-producer','e115-independent','b8-producer','b8-independent','b9-producer','b9-independent','b9-plan','prior','additive','producer-lease','producer-receipt','verification-lease','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names=[*PINS,'producer_lease','producer_receipt','verification_lease'];raw={k:v.path(root,getattr(q,k)).read_bytes()for k in names}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact pin '+k)
 req(sha(P(nine.__file__).read_bytes())==HELPER and sha(P(v.__file__).read_bytes())==ZIP_HELPER,'own exact metadata helper')
 b={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};b['verifier_sha256']=sha(P(__file__).read_bytes());b['independent_b9_helper_sha256']=HELPER;b['independent_hash_helper_sha256']=ZIP_HELPER
 l=v.decode(raw['verification_lease']);expiry=lease_doc(l,b);req(len(os.sched_getaffinity(0))==1,'one CPU');resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(expiry-v.now()).total_seconds()
 def guard():
  req(v.now()<expiry and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan,ep,ei,bp,bi,p9,i9,b9plan,prior,add=(v.decode(raw[k])for k in ('plan','e115_producer','e115_independent','b8_producer','b8_independent','b9_producer','b9_independent','b9_plan','prior','additive'));prod=v.decode(raw['producer_receipt']);pl=v.decode(raw['producer_lease'])
 folder=v.path(root,q.plan).parent;early=v.path(root,q.e115_producer).parent
 for n in ('E122-B8-EXIT.txt','E122-AG07-EXIT.txt','E124-B9-EXIT.txt','E124-AG07-EXIT.txt'):req((folder/n).read_bytes()==b'0\n','actual prior external exit')
 for n in ('E115-EARLY-PREFIX-EXIT.txt','E115-AG07-EXIT.txt'):req((early/n).read_bytes()==b'0\n','actual prior external exit')
 metadata={};docs=[]
 for r in plan['source_filter_metadata_refs']:
  f=v.path(root,r['path']);s=tuple(r[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));req(v.ident(f.stat())==s,'exact source metadata stat');x=f.read_bytes();req(len(x)==r['bytes']and sha(x)==r['sha256']and v.ident(f.stat())==s,'source metadata pin');metadata[r['path']]=(s,x);docs.append(v.decode(x))
 f=nine.validate(b9plan,*docs,ep,ei,bp,bi,prior,add)
 req(i9['producer_receipt_sha256']==PINS['b9_producer']and i9['independent_exact_file_digest_equality']is True and p9['files']==i9['files']==[dict(path=f['path'],sha256=f['expected_sha256'],bytes=f['bytes'],matched_previous_pin=True)] and p9['files_sha256']==i9['files_sha256']==sha(canon(p9['files'])) and p9['actual_row_parsing']is i9['actual_row_parsing']is False and p9['unknown_missing_holdout_categories']==i9['unknown_missing_holdout_categories']==8,'actual B9 byte proof')
 refs=plan['inputs'];req([x['rows']for x in refs]==[14176,14126,50]and sum(x['bytes']for x in refs)==13898347 and refs[0]['sha256']==docs[0]['source_candidate_sha256']and refs[1]['sha256']==bp['files'][0]['sha256']and refs[2]['sha256']==f['expected_sha256'],'exact input scope')
 pbnd=dict(runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],b9_helper_sha256='5250f874465c1f5acbabe166bbb57915ace1631eb9a7d512762c7603b1b987f0',e115_producer_sha256=PINS['e115_producer'],e115_independent_sha256=PINS['e115_independent'],b8_producer_sha256=PINS['b8_producer'],b8_independent_sha256=PINS['b8_independent'],b9_producer_sha256=PINS['b9_producer'],b9_independent_sha256=PINS['b9_independent'],static_review_sha256=PINS['review'])
 req(prod['schema']=='AG05_B8_B9_PREFIX_LINKAGE_RECEIPT_V1' and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']=='SCOPED_EXACT_ORDERED_PREFIX_AND_ARCHIVED_COMPLEMENT_REVIEW_PENDING_HOLDOUT_BLOCK' and prod['bindings']==pbnd==pl['bindings']and prod['root_lease_sha256']==b['producer_lease_sha256']and prod['input_refs']==refs,'exact producer receipt')
 for k in ('actual_legal_replay','old_filter_decision_recomputed','teacher_recomputed','derived_pack_reads','all_prior_coverage_complete','global_historical_clearance'):req(prod[k]is False,'producer scope '+k)
 for k in ('original_full_histories_previously_independently_replayed_e115','no_alias_dedupe_authorized','no_source','no_labels','no_training'):req(prod[k]is True,'producer scope '+k)
 req(prod['unknown_missing_holdout_categories']==8 and prod['historical_holdout_status']=='PARTIAL_COMMITTED_ONLY_LOCAL_MISSING','historical unknowns retained')
 counts=dict(original=14176,filtered=14126,missing=50,original_split=plan['original_split'],filtered_split=plan['filtered_split'],missing_split=plan['complement_split']);stamps={}
 result=reconcile(*(stream(root,x,guard,stamps)for x in refs),counts,guard)
 req(len(stamps)==3 and all(prod[k]==x for k,x in result.items()),'independent exact full linkage and complement equality')
 def terminal():
  guard()
  for n,s in stamps.items():req(v.ident(v.path(root,n).stat())==s,'terminal input identity drift')
  for n,(s,x) in metadata.items():p=v.path(root,n);req(v.ident(p.stat())==s and p.read_bytes()==x,'terminal metadata drift')
  for k in names:req(v.path(root,getattr(q,k)).read_bytes()==raw[k],'terminal control drift')
  guard()
 terminal();out=root/q.out;req(out.parent==folder and not out.exists(),'fresh receipt')
 compact={k:x for k,x in result.items()if k!='archived_exclusion_links'}
 receipt=dict(schema='AG07_B8_B9_PREFIX_LINKAGE_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='SCOPED_EXACT_PREFIX_COMPLEMENT_INDEPENDENT_HOLDOUT_BLOCK',bindings=b,producer_receipt_sha256=b['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],**compact,exact_independent_full_subsequence_and_complement_equality=True,actual_input_bytes=13898347,original_full_histories_previously_independently_replayed_e115=True,actual_legal_replay=False,old_filter_decision_recomputed=False,teacher_recomputed=False,derived_pack_reads=False,unknown_missing_holdout_categories=8,historical_holdout_status='PARTIAL_COMMITTED_ONLY_LOCAL_MISSING',all_prior_coverage_complete=False,global_historical_clearance=False,no_alias_dedupe_authorized=True,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=65536,'receipt cap')
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
