#!/usr/bin/env python3
"""Generic sequential report-backed ZIP member proof, fixed independently reviewed central plan only."""
import argparse,datetime as dt,hashlib,importlib.util,json,os,pathlib,resource,time,zipfile
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='ZIP_REPORT_BACKED_GENERIC_SEQUENCE'
REQUEST_SHA='04cd19b892765fb1b9d72d3532a662d8f6c2727f9f18e35e0ce484c2c76b724e'
CENTRAL_RUNNER_SHA='d78ac704c3604d06726bd553ddda715c47c731bdc8a019cee3f56b30107db285'
SCHEDULE_SHA='0a2dbd4a27fb6738a78e902b4d726e9eb096d455b087d8e67734c9dbc92ffd08'
ZIP2_HELPER_SHA='da93f461c8d4f795073e8b40c369246d65184aa6589398a4ef452aa9296e5b94'
ZIP1_HELPER_SHA='a2a8ffcd07014b4d0aa9ec4afb7c7320ba418180e4002a208b5dcb14f98b8ea6'
GROUP_SHA='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01'
PRIOR_SHA='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09'
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(x):return hashlib.sha256(x).hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc)
def read_json(raw):
 def unique(pairs):
  d={}
  for k,v in pairs:need(k not in d,'duplicate JSON field');d[k]=v
  return d
 def reject(k):raise ValueError('nonfinite JSON constant')
 return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
def pth(root,rel):
 need(type(rel)is str and not P(rel).is_absolute()and '..'not in P(rel).parts,'relative path')
 f=root/rel;need(f.resolve()==f and f.is_file()and not f.is_symlink(),'regular immutable path')
 return f
def helper(name,digest):
 f=P(__file__).resolve().with_name(name);need(sha(f.read_bytes())==digest,'exact reviewed helper '+name)
 spec=importlib.util.spec_from_file_location('_zip_generic_'+name,f);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def review_doc(runner,preflight_sha,independent_sha):
 return dict(schema='AG07_ZIP_GENERIC_BATCH_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,central_request_sha256=REQUEST_SHA,central_runner_sha256=CENTRAL_RUNNER_SHA,zip1_helper_sha256=ZIP1_HELPER_SHA,zip2_helper_sha256=ZIP2_HELPER_SHA,central_preflight_receipt_sha256=preflight_sha,independent_central_receipt_sha256=independent_sha,all_static_source_metadata_nonpath_reviewed=True,all_exact_local_alias_refs_reviewed=True,all_typed_manifests_reviewed=True,strict_batch_sequence_and_receipt_budget_reviewed=True,no_filename_only_exclusion=True,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
def lease_doc(doc,binding,batch):
 lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc'])
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=300,'current exclusive 5-minute batch lease')
 expected=dict(schema='AG05_ZIP_GENERIC_BATCH_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,batch_index=batch['batch_index'],lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=binding,cpu=doc.get('cpu'),max_cpu_threads=1,max_receipt_bytes=batch['producer_receipt_upper_bytes'],decoded_batch_cap=128*2**20,exclusive_member_hash_only=True,no_other_heavy_jobs=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(canon(doc)==canon(expected)and str(doc.get('lease_id','')).startswith('DOT-')and type(doc.get('cpu'))is int and doc['cpu']in os.sched_getaffinity(0),'exact actual root generic batch lease')
 os.sched_setaffinity(0,{doc['cpu']});return hi
def verify_sequence_shape(batches,schedule,allgroups,counts=(423,848,10023,20096)):
 need(len(batches)==len(schedule['batches']),'exact frozen schedule batch count')
 paths=set();ng=nr=ne=nc=0
 keys=('name','size','compressed','crc','method','flag_bits','external_attr','create_system','is_dir')
 for batch,planned in zip(batches,schedule['batches']):
  need(batch['batch_index']==planned['batch_index']and batch['group_count']==planned['group_count']==len(batch['groups'])==len(planned['groups']),'exact frozen batch group count')
  need(batch['actual_declared_decoded_bytes']==sum(z['declared_uncompressed_bytes']for z in batch['groups']),'exact actual declared batch total')
  for group,entry in zip(batch['groups'],planned['groups']):
   grp=group['container_group'];rep=entry['representative'];need(grp==allgroups[rep] and grp['representative']==rep and group['scope_id']==P(rep).stem.removeprefix('GEN17-Independent-') and group['status']=='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING','exact frozen group identity')
   need(not(set(grp['paths'])&paths)and len(grp['paths'])==entry['container_path_refs'],'container path coverage or duplicate');paths.update(grp['paths'])
   m=group['members'];need(group['member_count']==len(m)==entry['all_entry_count_metadata'] and len({z['name']for z in m})==len(m)and group['central_metadata_sha256']==sha(canon([{k:z[k]for k in keys}for z in m])),'exact typed all-entry central digest')
   need(group['declared_uncompressed_bytes']==sum(z['size']for z in m)and group['declared_uncompressed_bytes']<=group['decoded_group_cap']<=32*2**20 and all(z['size']<=group['member_size_cap']<=16*2**20 and z['proposed_role']in ('EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH','EMPTY_TELEMETRY_SUPPORT','STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW','TYPED_MEMBER_MANIFEST_PENDING_PARSE')for z in m),'exact member roles/size caps')
   ng+=1;nr+=len(grp['paths']);ne+=len(m);nc+=len(m)*len(grp['paths'])
 need((ng,nr,ne,nc)==counts and nr==len(paths),'exact all frozen group/path/member counts')

def verify_preflight(p,i,ps,schedule,allgroups):
 need(p['schema']=='AG05_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_RECEIPT_V1'and p['status']=='CENTRAL_PREFLIGHT_REVIEW_PENDING'and p['group_count']==423 and p['container_path_count']==848 and p['actual_central_paths_parsed']==848 and p['actual_all_copy_central_entries_parsed']==20096 and p['member_payload_bytes_read']==0 and p['actual_member_decode']is False and p['blocked_groups']==[] and p['max_independent_central_receipt_bytes']==65536 and p['batches_sha256']==sha(canon(p['batches']))and len(p['batches'])==27 and p['all_prior_coverage_complete']is False and p['global_historical_clearance']is False,'exact complete all-group central-only preflight, BLOCK if any unknown')
 need(i['schema']=='AG07_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_INDEPENDENT_V1'and i['agent']=='AG07'and i['status']=='CENTRAL_PREFLIGHT_INDEPENDENT_VERIFIED_REVIEW_PENDING'and i['preflight_receipt_sha256']==ps and i['batches_sha256']==p['batches_sha256']and i['all_group_central_rows_exact']is True and i['actual_central_group_count']==423 and i['actual_central_path_count']==848 and i['actual_all_copy_central_entries']==20096 and i['member_payload_bytes_read']==0 and i['actual_member_decode']is False and i['global_historical_clearance']is False and i['all_prior_coverage_complete']is False,'exact independent complete central metadata receipt')
 need([b['batch_index']for b in p['batches']]==list(range(3,30))and all(b['status']=='CENTRAL_BATCH_PLAN_REVIEW_PENDING'and 1<=b['group_count']<=16 and b['actual_declared_decoded_bytes']<=128*2**20 and b['producer_receipt_upper_bytes']<=512*2**10 and b['independent_receipt_upper_bytes']==16384 for b in p['batches']),'fixed bounded ordered central batch plans')
 verify_sequence_shape(p['batches'],schedule,allgroups)
 return {b['batch_index']:b for b in p['batches']}
def prior_chain(folder,batches,current,preflight_sha,independent_sha,runner_sha,review_sha):
 chain=[];total=0
 for n in range(3,current):
  pp=folder/f'ZIP-SEQUENCE-BATCH-{n:03d}-PRODUCER.json';ip=folder/f'ZIP-SEQUENCE-BATCH-{n:03d}-AG07.json'
  need(pp.is_file()and ip.is_file()and not pp.is_symlink()and not ip.is_symlink(),'previous batch terminal proof missing')
  pb=pp.read_bytes();ib=ip.read_bytes();pr=read_json(pb);ind=read_json(ib);b=batches[n]
  need(pr['schema']=='AG05_ZIP_GENERIC_BATCH_MEMBER_PROOF_RECEIPT_V1'and pr['batch_index']==n and pr['status']=='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING'and pr['unresolved_count']==0 and pr['all_members_exact_classified']is True and pr['groups_sha256']==sha(canon(pr['groups']))and pr['batch_sha256']==sha(canon(b))and pr['bindings']==dict(runner_sha256=runner_sha,static_review_sha256=review_sha,central_preflight_receipt_sha256=preflight_sha,independent_central_receipt_sha256=independent_sha,batch_sha256=sha(canon(b)),previous_receipt_chain_sha256=sha(canon(chain)))and pr['actual_raw_legal_history_replayed']is False and pr['no_global_dedupe_authorized']is True,'previous producer exact typed scoped member proof')
  need(pr['group_count']==b['group_count']and pr['actual_decoded_bytes']==b['actual_declared_decoded_bytes'] and [z['scope_id']for z in pr['groups']]==[z['scope_id']for z in b['groups']]and all(z['all_members_exact_classified']is True and z['unresolved']==[]for z in pr['groups']),'previous producer actual group coverage')
  for observed,expected in zip(pr['groups'],b['groups']):
   need(observed['container_sha256']==expected['container_group']['sha256']and observed['all_container_path_refs_retained']==expected['container_group']['paths']and observed['actual_member_count']==expected['member_count']==len(observed['member_rows'])and observed['actual_decoded_bytes']==expected['declared_uncompressed_bytes'] and observed['member_rows_sha256']==sha(canon(observed['member_rows'])),'previous group exact member ledger')
   for row,m in zip(observed['member_rows'],expected['members']):
    need(row['name']==m['name']and row['bytes']==m['size']and (m['expected_sha256']is None or row['sha256']==m['expected_sha256'])and row['role']!='UNRESOLVED','previous actual member identity')
  need(ind['schema']=='AG07_ZIP_GENERIC_BATCH_MEMBER_INDEPENDENT_V1'and ind['agent']=='AG07'and ind['batch_index']==n and ind['batch_sha256']==sha(canon(b)) and ind['central_preflight_receipt_sha256']==preflight_sha and ind['independent_central_receipt_sha256']==independent_sha and ind['previous_receipt_chain_sha256']==sha(canon(chain)) and ind['producer_receipt_sha256']==sha(pb)and ind['groups_sha256']==pr['groups_sha256']and ind['exact_group_member_rows_equality']is True and ind['producer_exit']==0 and type(ind['producer_exit'])is int and ind['no_active_producer_process']is True and ind['all_members_exact_classified']is True and ind['actual_raw_legal_history_replayed']is False and ind['no_alias_dedupe_authorized']is True and ind['global_historical_clearance']is False,'previous independent terminal proof exact, no batch skip/retry')
  need(len(pb)<=b['producer_receipt_upper_bytes']and len(ib)<=b['independent_receipt_upper_bytes'],'previous receipt exceeds frozen budget')
  chain.append(dict(batch_index=n,producer_receipt_sha256=sha(pb),independent_receipt_sha256=sha(ib),groups_sha256=pr['groups_sha256']));total+=len(pb)+len(ib)
 return chain,total
def main():
 a=argparse.ArgumentParser();a.add_argument('--root',required=True);a.add_argument('--preflight',required=True);a.add_argument('--preflight-sha',required=True);a.add_argument('--independent-central',required=True);a.add_argument('--independent-central-sha',required=True);a.add_argument('--batch-index',type=int,required=True);a.add_argument('--independent-review',required=True);a.add_argument('--lease',required=True);a.add_argument('--out',required=True);x=a.parse_args();root=P(x.root).resolve()
 pf=pth(root,x.preflight);praw=pf.read_bytes();ir=pth(root,x.independent_central).read_bytes();need(sha(praw)==x.preflight_sha and sha(ir)==x.independent_central_sha,'exact externally root-pinned central proof receipts');p=read_json(praw);i=read_json(ir);folder=pf.parent;schedule_raw=(folder/'ZIP-REMAINING-CANDIDATE-SEQUENCE-DRAFT.json').read_bytes();groups_raw=(folder/'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json').read_bytes();need(sha(schedule_raw)==SCHEDULE_SHA and sha(groups_raw)==GROUP_SHA,'exact frozen schedule and independently verified container groups');allgroups={z['representative']:z for z in read_json(groups_raw)['groups']};batches=verify_preflight(p,i,x.preflight_sha,read_json(schedule_raw),allgroups);need(x.batch_index in batches,'fixed batch sequence index');batch=batches[x.batch_index]
 out=root/x.out;need(out.parent.resolve()==out.parent and out.parent==folder and out.name==f'ZIP-SEQUENCE-BATCH-{x.batch_index:03d}-PRODUCER.json'and not out.exists(),'fresh exact sequence receipt path')
 runner=sha(P(__file__).read_bytes());review_raw=pth(root,x.independent_review).read_bytes();need(canon(read_json(review_raw))==canon(review_doc(runner,x.preflight_sha,x.independent_central_sha)),'exact independent generic static review')
 need(len(ir)<=p['max_independent_central_receipt_bytes'],'independent central receipt cap')
 chain,old_receipt_bytes=prior_chain(folder,batches,x.batch_index,x.preflight_sha,x.independent_central_sha,runner,sha(review_raw))
 # Preflight + actual previous receipts + reserved future producer/independent receipts: combined16MiB.
 remaining=sum(b['producer_receipt_upper_bytes']+b['independent_receipt_upper_bytes']for n,b in batches.items()if n>=x.batch_index)
 need(len(praw)+len(ir)+p['previous_actual_archive_receipt_bytes']+old_receipt_bytes+remaining<=16*2**20,'combined archive receipt budget BLOCK')
 lr=pth(root,x.lease).read_bytes();binding=dict(runner_sha256=runner,static_review_sha256=sha(review_raw),central_preflight_receipt_sha256=x.preflight_sha,independent_central_receipt_sha256=x.independent_central_sha,batch_sha256=sha(canon(batch)),previous_receipt_chain_sha256=sha(canon(chain)))
 expiry=lease_doc(read_json(lr),binding,batch);resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301))
 h=helper('zip1_member_proof.py',ZIP1_HELPER_SHA);v=helper('zip_batch2_member_proof.py',ZIP2_HELPER_SHA)
 sv=os.statvfs(out.parent);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+batch['producer_receipt_upper_bytes'],'preserve source/cushion/storage floor')
 prior_raw=(folder/'OUTER-B1-B5-INTEGRATED-LEDGER.json').read_bytes();need(sha(prior_raw)==PRIOR_SHA,'exact independently verified prior alias refs');old={z['path']:z for z in read_json(prior_raw)['files']}
 need(sha((folder/'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json').read_bytes())==GROUP_SHA,'exact verified container groups')
 checks={};allpaths=set();budget=[0,128*2**20];results=[];start=utc();wall=time.monotonic()
 def check(ref):
  k=ref['path'];f=pth(root,k)
  if k not in checks:
   digest,st=h.hash_path(f,ref['bytes'],expiry);need(digest==ref['sha256'],'current exact container/source/local byte reference changed '+k);checks[k]=(digest,ref['bytes'],st)
  else:need(checks[k][:2]==(ref['sha256'],ref['bytes']),'conflicting byte reference')
  return f
 for group in batch['groups']:
  need(group['status']=='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING'and utc()<expiry,'exact current group plan')
  grp=group['container_group'];need(allgroups[grp['representative']]==grp and not(set(grp['paths'])&allpaths),'exact independently verified container group');allpaths.update(grp['paths'])
  for k in grp['paths']:check(dict(path=k,sha256=grp['sha256'],bytes=grp['bytes']))
  check(group['report_ref']);report=read_json(pth(root,group['report_ref']['path']).read_bytes())
  for n,ref in group['static_member_refs'].items():
   check(ref)
   if ref['metadata_role']=='SOURCE_PRODUCER_CODE':need(ref['sha256']==report['producer_sha256'],'report producer pin')
   if ref['metadata_role']=='SOURCE_GAME_DRIVER_CODE':need(ref['sha256']==report['engine_source_sha256'],'report driver pin')
  for m in group['members']:
   if m['proposed_role']=='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH':
    ref=m['verified_local_ref'];z=old[ref['path']];need(z['independent_exact_file_digest_equality']is True and z['sha256']==ref['sha256']==m['expected_sha256'] and z['bytes']==ref['bytes']==m['size'],'exact prior independent local alias');check(ref)
  f=pth(root,grp['representative']);fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
  with os.fdopen(fd,'rb')as archive:
   need(h.identity(os.fstat(archive.fileno()))==checks[grp['representative']][2],'representative fd identity')
   with zipfile.ZipFile(archive)as z:rows,unresolved,n=v.stream_members(z,group,h,expiry,budget)
   need(h.identity(os.fstat(archive.fileno()))==checks[grp['representative']][2],'representative fd changed')
  results.append(dict(scope_id=group['scope_id'],container_sha256=grp['sha256'],all_container_path_refs_retained=grp['paths'],actual_member_count=len(rows),actual_decoded_bytes=n,member_rows=rows,member_rows_sha256=sha(canon(rows)),unresolved=unresolved,all_members_exact_classified=not unresolved))
 need(len(results)==batch['group_count']and budget[0]==batch['actual_declared_decoded_bytes'],'exact complete fixed batch')
 for k,(_,_,st)in checks.items():need(h.identity(pth(root,k).stat())==st,'terminal byte reference drift')
 unresolved=sum(len(z['unresolved'])for z in results)
 receipt=dict(schema='AG05_ZIP_GENERIC_BATCH_MEMBER_PROOF_RECEIPT_V1',source_run=RUN,scope_id=SCOPE,batch_index=x.batch_index,batch_sha256=sha(canon(batch)),status='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING'if not unresolved else'ZIP_BATCH_MEMBER_PROOF_BLOCK',bindings=binding,root_lease_sha256=sha(lr),group_count=len(results),container_path_count=len(allpaths),actual_member_count=sum(z['actual_member_count']for z in results),actual_decoded_bytes=budget[0],groups=results,groups_sha256=sha(canon(results)),unresolved_count=unresolved,all_members_classified_or_explicitly_unresolved=True,all_members_exact_classified=not unresolved,actual_raw_legal_history_replayed=False,no_global_dedupe_authorized=True,no_extraction_to_disk=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-wall)
 payload=canon(receipt);need(utc()<expiry and len(payload)<=batch['producer_receipt_upper_bytes'],'terminal lease/receipt cap')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload,'receipt readback')
 for k,(_,_,st)in checks.items():need(h.identity(pth(root,k).stat())==st,'late terminal byte reference drift')
 need(sha(pth(root,x.preflight).read_bytes())==x.preflight_sha and sha(pth(root,x.independent_central).read_bytes())==x.independent_central_sha and pth(root,x.lease).read_bytes()==lr,'late exact central/lease receipt drift')
 final_chain,final_bytes=prior_chain(folder,batches,x.batch_index,x.preflight_sha,x.independent_central_sha,runner,sha(review_raw));need(final_chain==chain and final_bytes==old_receipt_bytes,'late prior terminal chain drift');need(utc()<expiry,'terminal lease expiry')
 print(json.dumps(dict(receipt_sha256=sha(payload),status=receipt['status'],batch=x.batch_index,groups=len(results),members=receipt['actual_member_count'],decoded_bytes=budget[0],unresolved=unresolved,wall_s=receipt['wall_s'])))
 if unresolved:raise SystemExit(2)
if __name__=='__main__':main()

