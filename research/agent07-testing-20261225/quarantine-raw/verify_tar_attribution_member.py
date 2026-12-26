#!/usr/bin/env python3
"""Independent bounded byte-only attribution tar proof. No extraction, model load or semantic parse."""
import argparse,datetime as dt,hashlib,os,pathlib,re,resource,time,zlib
import verify_zip1 as v
P=pathlib.Path;req=v.req;sha=v.digest;canon=v.canon
RUN=v.RUN;SCOPE='TAR_ATTRIBUTION_SMALLEST_TYPED';FOLDER='day25-expansion/agent05-quarantine-outer-inventory/'
PINS={'plan':'7f83c6934e236ee64b735c1ad4b413373480231d71db24ceb384d0f23aafebc1','runner':'41f7480a37b22a5957670c5f4048cd34b7cd506756a09b1e2792da26571d03e1','groups':'f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01','prior_ledger':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','additive_ledger':'83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac'}
FILES={'plan':'TAR-ATTRIBUTION-MEMBER-PLAN.json','runner':'tar_attribution_member.py','groups':'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json','prior_ledger':'OUTER-B1-B5-INTEGRATED-LEDGER.json','additive_ledger':'OUTER-ADDITIVE-MANDATORY-LEDGER.json'}
HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f';PROD_HELPER='ca5960cc291ebac4373def89cc23f217acf89ed5f98bb979b0e950f70877ccb2'
CAP=2**20
def review_doc():
 return dict(schema='AG07_TAR_ATTRIBUTION_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],first_member_helper_sha256=PROD_HELPER,exact_single_archive_expected_10_refs_reviewed=True,single_gzip_bounded_tar_parser_reviewed=True,unknown_nested_nonregular_explicit_block=True,no_extraction_or_deserialization=True,all_prior_prefix_roles_retained=True,no_actual_archive_listing_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def inflate(b,cap=CAP):
 # One bounded independent decompression. No disk output or second gzip member.
 z=zlib.decompressobj(wbits=31);d=z.decompress(b,cap+1)
 req(len(d)<=cap and z.eof and z.unused_data==z.unconsumed_tail==b'','gzip CRC/trailer, bounded single stream')
 return d
def octal(b):
 t=b.strip(b'\x00 ');req(t and all(c in b'01234567'for c in t),'ordinary octal only');return int(t,8)
def tar_rows(d,refs,guard):
 expected={r['name']:r for r in refs};req(len(expected)==len(refs),'unique expected names')
 pos=0;rows=[];seen=set();exact_names=set();payload=0
 while True:
  guard();req(pos+512<=len(d),'truncated header');h=d[pos:pos+512];pos+=512
  if not any(h):
   req(pos+512<=len(d)and not any(d[pos:]),'two zero terminal blocks and zero tail');break
  req(len(rows)<64 and octal(h[148:156])==sum(h[:148]+b' '*8+h[156:]),'entry cap and header checksum')
  n=h[:100].partition(b'\x00')[0];m=h[257:263];req(m in (b'ustar\x00',b'ustar '),'ustar magic')
  if m==b'ustar\x00':
   pref=h[345:500].partition(b'\x00')[0]
   if pref:n=pref+b'/'+n
  rawname=n.hex();issues=[]
  try:
   name=n.decode('ascii');name=name[2:]if name.startswith('./')else name
   if not name or name.startswith(('/','\\'))or '\\'in name or any(ord(x)<32 or ord(x)==127 for x in name)or any(x in ('','.','..')for x in name.rstrip('/').split('/')):name=None;issues.append('UNSAFE_FILENAME')
   elif any(x.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst'))for x in name.split('/')):issues.append('NESTED_CONTAINER_UNRESOLVED')
  except UnicodeError:name=None;issues.append('UNSAFE_FILENAME_ENCODING')
  typ=h[156:157];size=octal(h[124:136]);req(0<=size<=CAP and pos+size<=len(d),'member cap/truncated payload')
  if typ not in (b'0',b'\x00'):issues.append('NONREGULAR_OR_EXTENSION_ENTRY_UNRESOLVED')
  if name in seen:issues.append('DUPLICATE_MEMBER_NAME')
  if name is not None:seen.add(name)
  if name not in expected:issues.append('UNEXPECTED_MEMBER')
  dig=sha(d[pos:pos+size]);payload+=size;pos+=size;pad=(-size)%512
  req(pos+pad<=len(d)and not any(d[pos:pos+pad]),'exact zero padding');pos+=pad
  ref=expected.get(name)
  if ref and (size!=ref['bytes']or dig!=ref['expected_sha256']):issues.append('EXPECTED_LOCAL_SHA_OR_SIZE_MISMATCH')
  if not issues:exact_names.add(name)
  rows.append(dict(name=name,raw_name_hex=rawname,typeflag_hex=typ.hex(),bytes=size,sha256=dig,role='UNRESOLVED_MEMBER_BLOCK'if issues else ref['role'],issues=issues))
 return rows,sorted(set(expected)-exact_names),payload,len(d)
def checksums(b):
 out={}
 for line in b.decode('ascii','strict').splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9._-]+)',line);req(m and m[2] not in out,'typed checksum row');out[m[2]]=m[1]
 return out
def main():
 a=argparse.ArgumentParser()
 for k in ('root','review','producer-lease','producer-receipt','producer-exit','verification-lease','verification-lease-sha256','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names={k:FOLDER+n for k,n in FILES.items()};names.update(review=q.review,producer_lease=q.producer_lease,producer_receipt=q.producer_receipt,producer_exit=q.producer_exit,verification_lease=q.verification_lease)
 raw={k:v.path(root,n).read_bytes()for k,n in names.items()}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact static pin '+k)
 req(canon(v.decode(raw['review']))==canon(review_doc()) and raw['producer_exit']==b'0\n'and sha(raw['verification_lease'])==q.verification_lease_sha256 and sha(P(v.__file__).read_bytes())==HELPER,'exact static review/actual producer exit/helper')
 pins={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};pins.update(verifier_sha256=sha(P(__file__).read_bytes()),independent_zip_helper_sha256=HELPER)
 l=v.decode(raw['verification_lease']);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 expected=dict(schema='AG07_TAR_ATTRIBUTION_MEMBER_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=pins,producer_exit=0,no_active_member_hash_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=16384,max_rss_bytes=256*2**20,max_decoded_tar_bytes=CAP,max_member_bytes=CAP,max_entries=64,exclusive_tar_member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and len(os.sched_getaffinity(0))==1,'exact current independent lease')
 resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(hi-v.now()).total_seconds()
 def guard():
  req(v.now()<hi and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan,groups,prior,add,prod,pl=(v.decode(raw[k])for k in ('plan','groups','prior_ledger','additive_ledger','producer_receipt','producer_lease'))
 g=plan['archive_group'];refs=plan['expected_member_refs'];req(g in groups['groups'] and g['format']=='NON_ZIP_ARCHIVE'and len(g['paths'])==1 and g['bytes']==119444 and plan['expected_member_count']==len(refs)==10 and sum(r['bytes']for r in refs)==541341,'exact fixed tar')
 old={x['path']:x for x in prior['files']+add['files']};req(len(old)==13946,'exact prior inventory')
 for r in refs:
  if r['prior_role']is not None:
   z=old[r['path']];req((z['sha256'],z['bytes'],z['proposed_role'])==(r['expected_sha256'],r['bytes'],r['prior_role'])and z['independent_exact_file_digest_equality']is True,'exact prior prefix obligations')
 pb=dict(runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],first_member_helper_sha256=PROD_HELPER,container_groups_sha256=PINS['groups'],prior_ledger_sha256=PINS['prior_ledger'],additive_ledger_sha256=PINS['additive_ledger'],static_review_sha256=pins['review_sha256'])
 req(prod['schema']=='AG05_TAR_ATTRIBUTION_MEMBER_RECEIPT_V1'and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['bindings']==pl['bindings']==pb and prod['root_lease_sha256']==pins['producer_lease_sha256']and prod['container_sha256']==g['sha256']and prod['all_container_path_refs_retained']==g['paths'],'exact producer receipt')
 for k in ('actual_legal_replay','all_prior_coverage_complete','global_historical_clearance'):req(prod[k]is False,'producer scope '+k)
 for k in ('checksum_manifest_exact','all_prior_prefix_roles_retained','no_report_semantic_parse','no_model_deserialization','no_extraction','no_source','no_labels','no_training'):req(prod[k]is True,'producer scope '+k)
 ledger={}
 def stamp(x):return tuple(x[k] for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'))
 def verify(r,h):
  f=v.path(root,r['path']);req(v.ident(f.stat())==stamp(r),'exact file stat');v.read_hash(root,dict(path=r['path'],sha256=h,bytes=r['bytes']),hi,ledger);return f
 sr=plan['checksum_metadata_ref'];f=verify(sr,sr['sha256']);b=f.read_bytes();req(sha(b)==sr['sha256'] and checksums(b)=={P(g['representative']).name:g['sha256'],**{r['name']:r['expected_sha256']for r in refs}},'exact checksum manifest')
 for r in refs:verify(r,r['expected_sha256'])
 f=verify(dict(path=g['representative'],**plan['archive_stat']),g['sha256']);fd,st=v.open_checked(f,g['bytes'])
 with fd:
  req(st==ledger[g['representative']],'archive exact fd');b=fd.read(g['bytes']+1);req(len(b)==g['bytes']and sha(b)==g['sha256']and v.ident(os.fstat(fd.fileno()))==st,'exact bounded input')
 rows,missing,payload,decoded=tar_rows(inflate(b),refs,guard);ok=not missing and len(rows)==10 and not any(r['issues']for r in rows)and payload==541341
 req(canon(rows)==canon(prod['member_rows'])and sha(canon(rows))==prod['member_rows_sha256']and missing==prod['missing_or_unverified_expected_names']and payload==prod['actual_member_payload_bytes']and decoded==prod['actual_decoded_tar_bytes']and len(rows)==prod['actual_tar_entries']and ok is prod['all_expected_members_exact']and prod['status']==('SCOPED_EXACT_MEMBER_BYTES_REVIEW_PENDING_SEMANTIC_BLOCK'if ok else'TAR_MEMBER_IDENTITY_BLOCK'),'exact actual member ledger including BLOCK')
 def terminal():
  guard()
  for name,s in ledger.items():req(v.ident(v.path(root,name).stat())==s,'terminal identity drift')
  for k in names:req(v.path(root,names[k]).read_bytes()==raw[k],'terminal control drift')
  guard()
 terminal();out=root/q.out;req(out.parent==root/FOLDER and not out.exists()and not out.is_symlink(),'fresh scoped output')
 receipt=dict(schema='AG07_TAR_ATTRIBUTION_MEMBER_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='SCOPED_EXACT_MEMBER_BYTES_INDEPENDENT_SEMANTIC_BLOCK'if ok else'TAR_MEMBER_IDENTITY_BLOCK_INDEPENDENT',bindings=pins,producer_receipt_sha256=pins['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],container_sha256=g['sha256'],all_container_path_refs_retained=g['paths'],actual_tar_entries=len(rows),actual_member_payload_bytes=payload,actual_decoded_tar_bytes=decoded,member_rows_sha256=sha(canon(rows)),exact_member_row_equality=True,missing_or_unverified_expected_names=missing,all_expected_members_exact=ok,checksum_manifest_exact=True,all_prior_prefix_roles_retained=True,no_report_semantic_parse=True,no_model_deserialization=True,no_extraction=True,actual_legal_replay=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=16384,'receipt cap')
 with out.open('xb')as f:f.write(bb);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
