"""Compose only actual existing receipt/control metadata, never open archives."""
import collections,hashlib,json,pathlib
P=pathlib.Path
def sha(x):return hashlib.sha256(x).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def need(x): 
 if not x:raise ValueError('exact role proof mismatch')
def read(p,pin=None):
 b=P(p).read_bytes();h=sha(b);need(pin is None or pin==h);return json.loads(b),{'path':p,'sha256':h,'bytes':len(b)}
def main():
 d,dr=read('ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json','f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01')
 ctl,cr=read('ZIP-SEQUENCE-ROOT-CONTROLLER-TERMINAL.json','ae6a2872135725965398ed5ac5b3eb90ba7f954fe3cabc515bc1ec6c4f5991e9')
 need(sha(canon(ctl['chain']))==ctl['chain_sha256'] and sha(canon(ctl['root_terminal_witness_chain']))==ctl['root_terminal_witness_chain_sha256'])
 bysha={g['sha256']:g for g in d['groups']};need(len(bysha)==542)
 proved=[];pairs=[];roles=collections.Counter()
 def group(g,proof):
  h=g['container_sha256'];orig=bysha[h];need(g['all_container_path_refs_retained']==orig['paths'] and orig['format']=='ZIP')
  rows=g['member_rows'];need(len(rows)==g['actual_member_count'] and sum(x['bytes'] for x in rows)==g['actual_decoded_bytes'])
  rc=collections.Counter(x['role'] for x in rows);roles.update(rc)
  proved.append(dict(container_sha256=h,container_bytes=orig['bytes'],paths=orig['paths'],proof_pair=proof,member_rows_sha256=sha(canon(rows)),member_count=len(rows),decoded_bytes=g['actual_decoded_bytes'],member_role_counts=dict(rc)))
 def old(stem,index,ps,is_):
  q,qr=read(stem+'-ACTUAL.json',ps);i,ir=read(stem+'-AG07-ACTUAL.json',is_);need(i['exact_member_row_equality'] is True and q['actual_member_count']==i['actual_member_count'] and q['actual_decoded_bytes']==i['actual_decoded_bytes'])
  ex=stem+'-EXIT.txt';ix=stem+'-AG07-EXIT.txt';need(P(ex).read_bytes()==P(ix).read_bytes()==b'0\n')
  pairs.append(dict(index=index,producer=qr,independent=ir,exit_paths=[ex,ix]))
  if index==1:
   need(q['member_rows_sha256']==i['member_rows_sha256']==sha(canon(q['member_rows'])))
   group(q,index)
  else:
   need(q['groups_sha256']==i['groups_sha256']==sha(canon(q['groups'])))
   for g in q['groups']:group(g,index)
 old('E113-ZIP1',1,'00f3b8a71d78ff475767b2395cbc8eaf5512055f0a801b73362dce4eb868160b','ed6190baaf4c982c8d2dce5799fd648fb972bbc8d68062e66a115e3d52143ca8')
 old('E114-ZIP-BATCH2',2,'ea4cf517b00e4f624cfbdc46946eb4c17b0ff81e7c9c906a446a9d2f637f848c','7472a9615059b4faa0003ab52eaa96d1b3583a5f4299105b3e77671a1e76005e')
 for r,w in zip(ctl['chain'],ctl['root_terminal_witness_chain']):
  n=r['batch_index'];need(n==w['batch_index']==len(pairs)+1)
  s=f'ZIP-SEQUENCE-BATCH-{n:03d}';q,qr=read(s+'-PRODUCER.json',r['producer_receipt_sha256']);i,ir=read(s+'-AG07.json',r['independent_receipt_sha256']);need(q['groups_sha256']==i['groups_sha256']==r['groups_sha256']==sha(canon(q['groups'])) and i['exact_group_member_rows_equality'] is True and q['unresolved_count']==0 and q['actual_member_count']==i['actual_member_count'] and q['actual_decoded_bytes']==i['actual_decoded_bytes'])
  refs=[]
  for arm,wh,eh in [('PRODUCER','producer_witness_sha256','producer_exit_sha256'),('AG07','independent_witness_sha256','independent_exit_sha256')]:
   v,vr=read(s+'-'+arm+'-TERMINAL.json',w[wh]);e=s+'-'+arm+'-EXIT.txt';need(v['actual_exit']==0 and v['terminal_block_reason'] is None and v['no_active_process_group'] is True and P(e).read_bytes()==b'0\n'and sha(P(e).read_bytes())==w[eh]);refs.append(dict(witness=vr,exit_path=e,exit_sha256=w[eh]))
  pairs.append(dict(index=n,producer=qr,independent=ir,terminals=refs))
  for g in q['groups']:group(g,n)
 ids={g['container_sha256'] for g in proved};need(len(ids)==len(proved)==432 and sum(len(g['paths'])for g in proved)==868 and sum(g['member_count'] for g in proved)==10236 and sum(g['decoded_bytes']for g in proved)==2739257012)
 rest=[g for g in d['groups'] if g['sha256']not in ids];need(collections.Counter(g['format']for g in rest)=={'ZIP':64,'NON_ZIP_ARCHIVE':46})
 result=dict(schema='AG05_REPORT_BACKED_ARCHIVE_MEMBER_ROLE_COMPONENT_V1',status='SCOPED_EXACT_BYTE_MEMBER_PROOF_INDEPENDENT_AGGREGATE_REVIEW_PENDING',source_run=d['source_run'],container_group_manifest=dr,controller_terminal=cr,actual_pairs=pairs,proved_groups=proved,proved_groups_sha256=sha(canon(proved)),actual_group_count=432,actual_container_path_count=868,actual_member_count=10236,actual_decoded_bytes_per_arm=2739257012,member_role_counts=dict(roles),all_local_alias_targets_require_underlying_roles_and_legal_proofs=True,all_container_path_refs_retained=True,no_alias_dedupe_authorized=True,actual_legal_replay=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 remaining=dict(schema='AG05_REMAINING_CONTAINER_SCOPE_PLAN_V1',status='BLOCK_ALL_MEMBER_PROOFS_PENDING',source_run=d['source_run'],container_group_manifest=dr,proved_group_sha256=sha(canon(proved)),remaining_unique_groups=110,remaining_path_refs=sum(len(g['paths'])for g in rest),remaining_unique_bytes=sum(g['bytes']for g in rest),groups=[dict(container_sha256=g['sha256'],bytes=g['bytes'],paths=g['paths'],format=g['format'],representative=g['representative'],status='UNRESOLVED_MEMBER_SCOPE',next_stage=('CENTRAL_METADATA_ONLY' if g['format']=='ZIP' else 'SEPARATE_TYPED_STREAMING_FORMAT_REVIEW_REQUIRED'))for g in rest],no_actual_archive_reads=True,no_extraction=True,no_deduplication=True,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 for name,obj in [('REPORT-BACKED-ZIP-ROLE-COMPONENT.json',result),('REMAINING-110-CONTAINER-SCOPE-PLAN.json',remaining)]:
  b=canon(obj);need(len(b)<2**20)
  with P(name).open('xb') as f:f.write(b)
  print(name,len(b),sha(b))
 print(dict(roles),remaining['remaining_path_refs'],remaining['remaining_unique_bytes'])
if __name__=='__main__':main()
