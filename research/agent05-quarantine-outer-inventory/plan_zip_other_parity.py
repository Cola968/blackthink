"""Finite two separate parity archive plans; source/receipt metadata only."""
import hashlib,json,pathlib
P=pathlib.Path
def sha(x):return hashlib.sha256(x).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def load(n,h):
 b=P(n).read_bytes();assert sha(b)==h;return json.loads(b)
def main():
 root=P('.').resolve().parents[1]
 c=load('E119-CENTRAL-ACTUAL.json','eca7880db2e34d4bb9f0dd4b61335ef0c1b0ad624c743057a82e5c8ff17f2936')
 i=load('E119-AG07-ACTUAL.json','62e06e9554c97593a5693903bc642c597385590e0beaa7f8a66328dae5e92b96')
 assert i['groups_sha256']==c['groups_sha256']==sha(canon(c['groups']))and i['exact_all_copy_metadata_and_blocked_disposition_equality']is True
 a=load('OUTER-B1-B5-INTEGRATED-LEDGER.json','369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09')
 b=load('OUTER-ADDITIVE-MANDATORY-LEDGER.json','83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac')
 old={r['path']:r for r in a['files']+b['files']};assert len(old)==13946
 def stat(p):
  f=root/p;s=f.stat();assert f.resolve()==f and f.is_file()and not f.is_symlink();return dict(dev=s.st_dev,inode=s.st_ino,mode=s.st_mode,bytes=s.st_size,mtime_ns=s.st_mtime_ns,ctime_ns=s.st_ctime_ns)
 def prior(p):
  r=old[p];return dict(path=p,sha256=r['sha256'],bytes=r['bytes'],prior_role=r['proposed_role'])
 scopes=[('SCOUT','2efc13a8e5e0e8c63fb3622cd62f4340b651c4c36a9ecfef35c52bfab733ac02',9,70526,'scout-parity-receipt.json'),('REALIZED','cf0f5fb3e605829e962ded733346ff47f77b53ae1ffe80bed1ae22e26a05ec95',8,351874,'realized-parity-receipt.json')]
 for label,gsha,count,decoded,report_name in scopes:
  g=next(x for x in c['groups']if x['container_sha256']==gsha);assert g['status']=='CENTRAL_TUPLES_EXACT_MEMBER_PROOF_PENDING'and g['representative_central']['declared_decoded_bytes']==decoded and g['representative_central']['row_count']==count and len(g['paths'])==2
  rows=[]
  for r in g['representative_central']['rows']:
   n=r['name'];p='gen17-night/'+n
   if n=='MANIFEST-SHA256.json':rows.append(dict(name=n,bytes=r['decoded'],proposed_role='TYPED_EXACT_MEMBER_DIGEST_MANIFEST_PENDING',expected_ref=None));continue
   st=stat(p);assert st['bytes']==r['decoded']
   if p in old:
    ref=prior(p);assert ref['bytes']==r['decoded'];kind='EXACT_PRIOR_BYTE_ALIAS_PENDING_MEMBER_HASH'
   elif n==report_name or n.endswith(('.py','.cpp')):
    # Only known source code or small typed report metadata; do not read raw/keys.
    raw=(root/p).read_bytes();assert len(raw)==r['decoded'];ref=dict(path=p,sha256=sha(raw),bytes=len(raw),prior_role=None);kind='LOCAL_TYPED_REPORT_BYTE_ALIAS_PENDING'if n==report_name else'LOCAL_SOURCE_CODE_BYTE_ALIAS_ONLY_PENDING'
   else:raise ValueError('unsupported new member')
   rows.append(dict(name=n,bytes=r['decoded'],proposed_role=kind,expected_ref=ref,stat=st))
  by={r['name']:r for r in rows};report=json.loads((root/('gen17-night/'+report_name)).read_bytes())
  if label=='SCOUT':
   external=[prior('gen17-night/equalgame-parity-paths.json'),prior('gen17-night/shard-244503640-1200-20000/jobs.json')]
   fields={'raw_sha256':by['scout-parity-raw.jsonl']['expected_ref']['sha256'],'source_sha256':by['selfplay_equalgame_scout.cpp']['expected_ref']['sha256'],'control_sha256':external[0]['sha256'],'attempted':24,'accepted_identical_transcripts':9,'rejected_before_gameplay':15}
  else:
   external=[]
   fields={'raw_sha256':by['realized-parity-raw.json']['expected_ref']['sha256'],'keys_sha256':by['realized-parity-tech-keys.txt']['expected_ref']['sha256'],'source_sha256':by['selfplay_equalgame_scout_realized.cpp']['expected_ref']['sha256'],'attempted':48,'accepted':14,'terminal':10,'censored':4,'teacher_on_off_identical':48,'prospective_claims':0,'keys_count':2842,'training_authorized':False}
  assert all(report[k]==v for k,v in fields.items())
  d=dict(schema='AG05_ZIP_OTHER_PARITY_TYPED_MEMBER_PLAN_V1',source_run=c['source_run'],scope_id='ZIP_OTHER_'+label+'_PARITY_TYPED',status='PROSPECTIVE_EXACT_MEMBER_BYTE_PROOF_REVIEW_PENDING',central_receipt_sha256=i['producer_receipt_sha256'],independent_central_receipt_sha256='62e06e9554c97593a5693903bc642c597385590e0beaa7f8a66328dae5e92b96',group=g,member_count=count,decoded_bytes=decoded,member_plan=rows,report_name=report_name,report_exact_fields=fields,external_prior_refs=external,all_source_code_semantic_path_obligations_retained=True,all_prior_raw_and_prefix_roles_retained=True,report_claims_not_recomputed=True,equalgame_package_py_size_mismatch_unresolved={'archive_member_bytes':1316,'current_local_bytes':1349},actual_archive_payload_read=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
  raw=canon(d);n='ZIP-OTHER-'+label+'-PARITY-MEMBER-PLAN.json'
  with P(n).open('xb')as f:f.write(raw)
  print(n,sha(raw),len(raw))
if __name__=='__main__':main()
