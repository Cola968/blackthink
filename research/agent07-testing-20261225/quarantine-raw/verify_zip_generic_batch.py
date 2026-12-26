#!/usr/bin/env python3
"""Independent sequential ZIP member verifier. Exactly one frozen batch per root lease."""
import argparse, datetime as dt, os,pathlib,resource,time,zipfile
import verify_zip1 as v
import verify_zip_batch2 as streamlib
P=pathlib.Path
RUN=v.RUN;SCOPE='ZIP_REPORT_BACKED_GENERIC_SEQUENCE'
PREFLIGHT='e75cb5d4042d6067a318298294779c875b9db21aa9d91b08e13c70bf2b40bd7f'
INDEPENDENT='37a43efe2a28dfa57b70c7de0a1ea3542973ec612557e64e4c63dc3f90dae5b8'
RUNNER='63e0f5f86d3068a57d69335ac6d8398ff2e70b6a19daf228435f6e2a13097795'
REVIEW='fcf2e708501b27e8756b949d4ed6f07bc49c7d9fdc0abd623d55cfb2ce5d91bc'
STREAM='9d4d59ea6ba10daa333566f603761c60eead9de7e85f5bc4965e35f7a4919fc4'
HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f'
PRIOR=v.PINS['prior'];GROUPS=v.PINS['groups'];SCHEDULE='0a2dbd4a27fb6738a78e902b4d726e9eb096d455b087d8e67734c9dbc92ffd08'
req=v.req;sha=v.digest;canon=v.canon
PINS={'preflight':PREFLIGHT,'independent_central':INDEPENDENT,'runner':RUNNER,'review':REVIEW,'prior':PRIOR,'groups':GROUPS,'schedule':SCHEDULE}
def receipt_bind(batch,chain):
 return dict(runner_sha256=RUNNER,static_review_sha256=REVIEW,central_preflight_receipt_sha256=PREFLIGHT,independent_central_receipt_sha256=INDEPENDENT,batch_sha256=sha(canon(batch)),previous_receipt_chain_sha256=sha(canon(chain)))
def check_producer(p,b,chain):
 req(p['schema']=='AG05_ZIP_GENERIC_BATCH_MEMBER_PROOF_RECEIPT_V1' and p['source_run']==RUN and p['scope_id']==SCOPE and p['status']=='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING' and p['batch_index']==b['batch_index'] and p['batch_sha256']==sha(canon(b)) and p['bindings']==receipt_bind(b,chain),'producer exact batch binding')
 req(p['unresolved_count']==0 and p['all_members_exact_classified']is True and p['all_members_classified_or_explicitly_unresolved']is True and p['no_global_dedupe_authorized']is True and p['no_extraction_to_disk']is True,'producer typed closure')
 for k in ('actual_raw_legal_history_replayed','all_prior_coverage_complete','global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized'):req(p[k]is False,'producer scope '+k)
 req(len(p['groups'])==p['group_count']==b['group_count'] and p['actual_decoded_bytes']==b['actual_declared_decoded_bytes'] and p['groups_sha256']==sha(canon(p['groups'])),'producer group ledger')
 req(p['container_path_count']==sum(len(g['container_group']['paths'])for g in b['groups']) and p['actual_member_count']==sum(g['member_count']for g in b['groups']),'producer exact group/path/member totals')
 for a,g in zip(p['groups'],b['groups']):
  req(a['scope_id']==g['scope_id'] and a['container_sha256']==g['container_group']['sha256'] and a['all_container_path_refs_retained']==g['container_group']['paths'] and a['actual_member_count']==g['member_count']==len(a['member_rows']) and a['actual_decoded_bytes']==g['declared_uncompressed_bytes'] and a['member_rows_sha256']==sha(canon(a['member_rows'])) and a['all_members_exact_classified']is True and a['unresolved']==[],'producer exact group rows')
  for x,m in zip(a['member_rows'],g['members']):
   req(x['name']==m['name'] and x['bytes']==m['size'] and (m['expected_sha256']is None or x['sha256']==m['expected_sha256']) and x['role']!='UNRESOLVED','producer member identities')
def chain_doc(folder,batches,current):
 chain=[];size=0
 for n in range(3,current):
  pp=folder/f'ZIP-SEQUENCE-BATCH-{n:03d}-PRODUCER.json';ip=folder/f'ZIP-SEQUENCE-BATCH-{n:03d}-AG07.json'
  req(pp.is_file()and ip.is_file()and not pp.is_symlink()and not ip.is_symlink(),'prior terminal receipts missing')
  pb=pp.read_bytes();ib=ip.read_bytes();p=v.decode(pb);i=v.decode(ib);b=batches[n];check_producer(p,b,chain)
  for x in ('PRODUCER','AG07'):
   e=folder/f'ZIP-SEQUENCE-BATCH-{n:03d}-{x}-EXIT.txt';req(e.is_file()and not e.is_symlink()and e.read_bytes()==b'0\n','actual prior external terminal exit')
  req(i['schema']=='AG07_ZIP_GENERIC_BATCH_MEMBER_INDEPENDENT_V1' and i['agent']=='AG07' and i['batch_index']==n and i['batch_sha256']==sha(canon(b)) and i['central_preflight_receipt_sha256']==PREFLIGHT and i['independent_central_receipt_sha256']==INDEPENDENT and i['previous_receipt_chain_sha256']==sha(canon(chain)) and i['producer_receipt_sha256']==sha(pb) and i['groups_sha256']==p['groups_sha256'] and i['exact_group_member_rows_equality']is True and type(i['producer_exit'])is int and i['producer_exit']==0 and i['no_active_producer_process']is True and i['all_members_exact_classified']is True and i['actual_raw_legal_history_replayed']is False and i['no_alias_dedupe_authorized']is True and i['global_historical_clearance']is False,'prior independent exact terminal')
  req(len(pb)<=b['producer_receipt_upper_bytes']and len(ib)<=b['independent_receipt_upper_bytes'],'prior receipt cap')
  chain.append(dict(batch_index=n,producer_receipt_sha256=sha(pb),independent_receipt_sha256=sha(ib),groups_sha256=p['groups_sha256']));size+=len(pb)+len(ib)
 return chain,size
def lease_doc(l,b,pins):
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0) and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent batch lease')
 expected=dict(schema='AG07_ZIP_GENERIC_BATCH_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,batch_index=b['batch_index'],lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=pins,producer_exit=0,no_active_producer_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=b['independent_receipt_upper_bytes'],decoded_batch_cap=128*2**20,exclusive_member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return hi
def main():
 a=argparse.ArgumentParser()
 for k in ['root','preflight','independent-central','runner','review','prior','groups','schedule','producer-lease','producer-receipt','verification-lease','out']:a.add_argument('--'+k,required=True)
 a.add_argument('--batch-index',type=int,required=True);q=a.parse_args();root=P(q.root).resolve()
 names=[*PINS,'producer_lease','producer_receipt','verification_lease'];raw={k:v.path(root,getattr(q,k)).read_bytes() for k in names}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact frozen input '+k)
 req(sha(P(streamlib.__file__).read_bytes())==STREAM and sha(P(v.__file__).read_bytes())==HELPER,'own exact independent helper code')
 p=v.decode(raw['preflight']);i=v.decode(raw['independent_central']);s=v.decode(raw['schedule']);gg=v.decode(raw['groups']);o=v.decode(raw['prior']);prod=v.decode(raw['producer_receipt']);pl=v.decode(raw['producer_lease']);l=v.decode(raw['verification_lease'])
 req(p['status']=='CENTRAL_PREFLIGHT_REVIEW_PENDING' and p['blocked_groups']==[] and p['member_payload_bytes_read']==0 and p['actual_member_decode']is False and p['batches_sha256']==i['batches_sha256']==sha(canon(p['batches'])) and i['all_group_central_rows_exact']is True and i['preflight_receipt_sha256']==PREFLIGHT,'actual frozen central gate')
 batches={b['batch_index']:b for b in p['batches']};req(list(batches)==list(range(3,30)) and q.batch_index in batches,'fixed ordered sequence');b=batches[q.batch_index]
 folder=v.path(root,q.preflight).parent;producer_exit=folder/f'ZIP-SEQUENCE-BATCH-{q.batch_index:03d}-PRODUCER-EXIT.txt';req(producer_exit.is_file() and not producer_exit.is_symlink() and producer_exit.read_bytes()==b'0\n','actual current external producer exit');chain,oldsize=chain_doc(folder,batches,q.batch_index);check_producer(prod,b,chain);req(prod['root_lease_sha256']==sha(raw['producer_lease']) and pl['bindings']==prod['bindings'] and pl['batch_index']==q.batch_index,'actual producer lease')
 bindings=dict(**receipt_bind(b,chain),producer_receipt_sha256=sha(raw['producer_receipt']),producer_lease_sha256=sha(raw['producer_lease']),producer_exit_sha256=sha(b'0\n'),verifier_sha256=sha(P(__file__).read_bytes()),independent_stream_helper_sha256=STREAM,independent_zip1_helper_sha256=HELPER)
 expiry=lease_doc(l,b,bindings);req(len(os.sched_getaffinity(0))==1,'one CPU');resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(expiry-v.now()).total_seconds()
 def guard():req(v.now()<expiry and time.monotonic()<deadline,'deadline')
 remaining=sum(x['producer_receipt_upper_bytes']+x['independent_receipt_upper_bytes']for n,x in batches.items()if n>=q.batch_index);req(len(raw['preflight'])+len(raw['independent_central'])+p['previous_actual_archive_receipt_bytes']+oldsize+remaining<=16*2**20,'combined receipts cap')
 ledger={};seen={};od={x['path']:x for x in o['files']};gd={x['representative']:x for x in gg['groups']};results=[];budget=[0];paths=set()
 def check(ref):
  guard();n=ref['path'];k=(ref['sha256'],ref['bytes'])
  if n not in seen:v.read_hash(root,ref,expiry,ledger);seen[n]=k
  else:req(seen[n]==k and v.ident(v.path(root,n).stat())==ledger[n],'repeat reference drift')
 planned={x['batch_index']:x for x in s['batches']}[q.batch_index]
 req(b['group_count']==len(b['groups'])==len(planned['groups']) and b['producer_receipt_upper_bytes']<=512*2**10 and b['independent_receipt_upper_bytes']==16384,'batch group/receipt bound')
 for g,entry in zip(b['groups'],planned['groups']):
  grp=g['container_group'];req(grp==gd[entry['representative']] and not(paths&set(grp['paths']))and g['member_count']==entry['all_entry_count_metadata'] and g['status']=='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING','exact frozen group')
  paths.update(grp['paths'])
  for n in grp['paths']:check(dict(path=n,sha256=grp['sha256'],bytes=grp['bytes']))
  check(g['report_ref']);r=v.decode(v.path(root,g['report_ref']['path']).read_bytes());req(r['training_authorized']is False,'report scope')
  for n,x in g['static_member_refs'].items():
   check(x)
   if x['metadata_role']=='SOURCE_PRODUCER_CODE':req(x['sha256']==r['producer_sha256'],'source producer pin')
   elif x['metadata_role']=='SOURCE_GAME_DRIVER_CODE':req(x['sha256']==r['engine_source_sha256'],'source driver pin')
   else:req(x['metadata_role']=='SOURCE_PACKAGE_DOCUMENTATION' and n=='README.txt','README role')
  for m in g['members']:
   x=m.get('verified_local_ref')
   if x is not None:
    y=od[x['path']];req(y['independent_exact_file_digest_equality']is True and (y['sha256'],y['bytes'])==(x['sha256'],x['bytes']) and (m['name']=='raw/REPORT.json' or r['files'][m['name'][4:]]==x['sha256']),'exact independently verified local alias and report');check(x)
  f=v.path(root,grp['representative']);fd,st=v.open_checked(f,grp['bytes'])
  with fd:
   req(st==ledger[grp['representative']],'representative drift')
   with zipfile.ZipFile(fd)as z:rows,n=streamlib.stream(z,g,expiry,budget)
   req(v.ident(os.fstat(fd.fileno()))==st,'archive fd drift')
  results.append(dict(scope_id=g['scope_id'],container_sha256=grp['sha256'],all_container_path_refs_retained=grp['paths'],actual_member_count=len(rows),actual_decoded_bytes=n,member_rows=rows,member_rows_sha256=sha(canon(rows)),unresolved=[],all_members_exact_classified=True))
 req(results==prod['groups'] and sha(canon(results))==prod['groups_sha256'] and len(paths)==prod['container_path_count'] and budget[0]==prod['actual_decoded_bytes']<=128*2**20,'exact independent whole member equality')
 def terminal():
  guard()
  for n,s in ledger.items():req(v.ident(v.path(root,n).stat())==s,'terminal identity drift')
  for k in names:req(v.path(root,getattr(q,k)).read_bytes()==raw[k],'terminal exact control drift')
  req(producer_exit.read_bytes()==b'0\n' and chain_doc(folder,batches,q.batch_index)==(chain,oldsize),'actual external exit/prior terminal chain drift');guard()
 terminal();out=root/q.out;req(out.parent==folder and out.name==f'ZIP-SEQUENCE-BATCH-{q.batch_index:03d}-AG07.json' and not out.exists(),'fresh exact sequence output')
 receipt=dict(schema='AG07_ZIP_GENERIC_BATCH_MEMBER_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='SCOPED_BATCH_MEMBER_BYTE_EQUALITY_REVIEW_PENDING',batch_index=q.batch_index,batch_sha256=bindings['batch_sha256'],central_preflight_receipt_sha256=PREFLIGHT,independent_central_receipt_sha256=INDEPENDENT,previous_receipt_chain_sha256=bindings['previous_receipt_chain_sha256'],producer_receipt_sha256=bindings['producer_receipt_sha256'],producer_lease_sha256=bindings['producer_lease_sha256'],producer_exit_sha256=bindings['producer_exit_sha256'],verifier_sha256=bindings['verifier_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],groups_sha256=sha(canon(results)),group_count=len(results),container_path_count=len(paths),actual_member_count=sum(z['actual_member_count']for z in results),actual_decoded_bytes=budget[0],exact_group_member_rows_equality=True,producer_exit=0,no_active_producer_process=True,all_members_exact_classified=True,actual_raw_legal_history_replayed=False,no_alias_dedupe_authorized=True,no_extraction=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=b['independent_receipt_upper_bytes'],'independent receipt cap')
 with out.open('xb')as f:f.write(bb);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
