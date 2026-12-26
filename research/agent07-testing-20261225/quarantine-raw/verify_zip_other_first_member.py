#!/usr/bin/env python3
"""Independent four static adaptive-code ZIP members, retain explicit external history gap."""
import argparse,datetime as dt,os,pathlib,re,resource,time,zipfile
import verify_zip1 as v
import verify_zip_other_central as oc
P=pathlib.Path
RUN=v.RUN;SCOPE='ZIP_OTHER_FIRST_ADAPTIVE_CODE_TYPED'
PINS={'plan':'79c0ebd4e079618637b8855f4901eccce4d191680acdacd266a8d9dc5a501e4d','central':'eca7880db2e34d4bb9f0dd4b61335ef0c1b0ad624c743057a82e5c8ff17f2936','independent_central':'62e06e9554c97593a5693903bc642c597385590e0beaa7f8a66328dae5e92b96','runner':'ca5960cc291ebac4373def89cc23f217acf89ed5f98bb979b0e950f70877ccb2','review':'0475249f13a5d1f8d003125d6c043a30552c271b9ac13c4b58a29f15456bcc97','groups':v.PINS['groups'],'b3_plan':'0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1'}
CENTRAL_HELPER='b2e6a7da8fa4b644c33757489d89a98f9335fbd8e82591d5141f36aa72a6a826';ZIP_HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f'
req=v.req;sha=v.digest;canon=v.canon
def sums(b):
 req(b.endswith(b'\n'),'checksum LF');d={}
 for row in b.decode('ascii','strict').splitlines():
  x=row.split('  ');req(len(x)==2 and re.fullmatch('[a-f0-9]{64}',x[0]) and x[1] in ('adaptive.py','nnue_probe.cpp','README.md')and x[1]not in d,'checksum entry');d[x[1]]=x[0]
 req(set(d)=={'adaptive.py','nnue_probe.cpp','README.md'},'three exact checksum entries');return d
def stream(z,central,refs,guard,decoded_cap=14200):
 infos=z.infolist();req(len(infos)==len(central)==len(refs)==4,'exact member count');result=[];total=0;manifest=None
 for x,m,r in zip(infos,central,refs):
  req(x.filename==x.orig_filename==m['name']==r['name'] and x.file_size==m['decoded']==r['bytes'] and x.compress_size==m['compressed'] and x.CRC==m['crc'] and x.compress_type==m['method']==8 and x.flag_bits==m['flags']==0 and x.external_attr==m['external_attr'] and x.header_offset==m['local_header_offset'] and m['issues']==[] and not x.is_dir(),'exact prior central tuple')
  import hashlib
  h=hashlib.sha256();n=0;buf=bytearray()if x.filename=='SHA256SUMS'else None
  with z.open(x)as f:
   for b in iter(lambda:f.read(2048),b''):
    guard();n+=len(b);total+=len(b);req(n<=r['bytes'] and total<=decoded_cap,'decoded cap');h.update(b)
    if buf is not None:buf.extend(b)
  d=h.hexdigest();req(n==r['bytes']and d==r['sha256'],'exact local alias mismatch')
  if buf is not None:manifest=sums(bytes(buf))
  result.append(dict(name=x.filename,bytes=n,sha256=d,local_static_ref=r,role=r['proposed_role']))
 req(total==decoded_cap and manifest=={r['name']:r['sha256']for r in result if r['name']!='SHA256SUMS'},'exact typed manifest')
 return result,total
def lease_doc(l,b):
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent lease')
 expected=dict(schema='AG07_ZIP_OTHER_FIRST_MEMBER_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=b,producer_exit=0,no_active_member_hash_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=16384,max_rss_bytes=256*2**20,decoded_cap=14200,exclusive_member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return hi
def main():
 a=argparse.ArgumentParser()
 for k in ('root','plan','central','independent-central','runner','review','groups','b3-plan','producer-lease','producer-receipt','verification-lease','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names=[*PINS,'producer_lease','producer_receipt','verification_lease'];raw={k:v.path(root,getattr(q,k)).read_bytes()for k in names}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact static pin '+k)
 req(sha(P(v.__file__).read_bytes())==ZIP_HELPER and sha(P(oc.__file__).read_bytes())==CENTRAL_HELPER,'own exact independent helper')
 pins={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};pins['verifier_sha256']=sha(P(__file__).read_bytes());pins['independent_central_helper_sha256']=CENTRAL_HELPER;pins['independent_zip_helper_sha256']=ZIP_HELPER
 l=v.decode(raw['verification_lease']);expiry=lease_doc(l,pins);req(len(os.sched_getaffinity(0))==1,'one CPU');resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(expiry-v.now()).total_seconds()
 def guard():
  req(v.now()<expiry and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan=v.decode(raw['plan']);cent=v.decode(raw['central']);ind=v.decode(raw['independent_central']);gg=v.decode(raw['groups']);b3=v.decode(raw['b3_plan']);prod=v.decode(raw['producer_receipt']);pl=v.decode(raw['producer_lease'])
 req(ind['producer_receipt_sha256']==PINS['central'] and ind['groups_sha256']==cent['groups_sha256']==sha(canon(cent['groups'])) and ind['exact_all_copy_metadata_and_blocked_disposition_equality']is True and ind['member_payload_bytes_read']==0 and ind['all_member_roles_unresolved']is True,'exact prior E119')
 folder=v.path(root,q.plan).parent
 for n in ('E119-CENTRAL-EXIT.txt','E119-AG07-EXIT.txt'):req((folder/n).read_bytes()==b'0\n','actual prior exit')
 pb=dict(runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],central_receipt_sha256=PINS['central'],independent_central_receipt_sha256=PINS['independent_central'],central_helper_sha256='32e66a47aa7a9f95780b8686fb0db239029068761193d1c948a6639ba981e54d',static_review_sha256=PINS['review'])
 req(prod['schema']=='AG05_ZIP_OTHER_FIRST_TYPED_MEMBER_RECEIPT_V1' and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']=='SCOPED_EXACT_MEMBER_BYTES_REVIEW_PENDING_DIRECT_REFERENCE_BLOCK'and prod['bindings']==pb==pl['bindings']and prod['root_lease_sha256']==pins['producer_lease_sha256'],'exact producer receipt')
 for k in ('all_prior_coverage_complete','global_historical_clearance','actual_legal_replay'):req(prod[k]is False,'producer scope '+k)
 for k in ('all_members_exact_local_byte_alias','typed_checksum_manifest_exact','all_other_63_groups_unresolved','no_extraction','no_alias_dedupe_authorized','no_source','no_labels','no_training'):req(prod[k]is True,'producer scope '+k)
 g=min((x for x in cent['groups']if x['status']=='CENTRAL_TUPLES_EXACT_MEMBER_PROOF_PENDING'),key=lambda x:(x['representative_central']['declared_decoded_bytes'],x['container_sha256']));req(g==plan['group'] and len(g['paths'])==2 and plan['member_count']==4 and plan['decoded_bytes']==14200,'exact smallest group')
 orig=next(x for x in gg['groups']if x['sha256']==g['container_sha256']);req(orig['paths']==g['paths']==prod['all_container_path_refs_retained'] and orig['format']=='ZIP' and prod['container_sha256']==orig['sha256'],'exact group')
 stats={x['path']:x for x in b3['files']};ledger={};meter=[0]
 def stamp(x):return tuple(x[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'))
 for n in g['paths']:
  f=v.path(root,n);req(v.ident(f.stat())==stamp(stats[n]),'exact B3 stat');v.read_hash(root,dict(path=n,sha256=orig['sha256'],bytes=orig['bytes']),expiry,ledger);req(oc.read_meta(f,stamp(stats[n]),guard,meter)==g['representative_central'],'independently renewed central metadata')
 refs=plan['local_static_refs']
 for r in refs:
  f=v.path(root,r['path']);req(v.ident(f.stat())==stamp(r['stat']),'exact local static stat');v.read_hash(root,r,expiry,ledger)
 f=v.path(root,g['paths'][0]);fd,st=v.open_checked(f,orig['bytes'])
 with fd:
  req(st==ledger[g['paths'][0]],'representative fd')
  with zipfile.ZipFile(fd)as z:rows,total=stream(z,g['representative_central']['rows'],refs,guard)
  req(v.ident(os.fstat(fd.fileno()))==st,'representative drift')
 req(rows==prod['member_rows'] and sha(canon(rows))==prod['member_rows_sha256'] and total==prod['actual_decoded_bytes']==14200 and prod['actual_member_count']==4,'exact whole member ledger')
 gap=plan['direct_historical_reference_gap'];req(gap==prod['direct_historical_reference_gap'] and gap['status']=='EXTANT_EXPLICIT_README_LINK_UNVERIFIED_OUTSIDE_FROZEN_LEDGER_NO_HASH','exact direct gap preserved')
 # Only stat the external historical ref. Never open/hash its bytes.
 def terminal():
  guard()
  for n,s in ledger.items():req(v.ident(v.path(root,n).stat())==s,'terminal input identity drift')
  req(v.ident(v.path(root,gap['path']).stat())==stamp(gap['stat']),'external gap stat drift')
  for k in names:req(v.path(root,getattr(q,k)).read_bytes()==raw[k],'terminal control drift')
  guard()
 terminal();out=root/q.out;req(out.parent==folder and not out.exists(),'fresh receipt')
 receipt=dict(schema='AG07_ZIP_OTHER_FIRST_MEMBER_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='SCOPED_EXACT_MEMBER_BYTES_INDEPENDENT_DIRECT_REFERENCE_BLOCK',bindings=pins,producer_receipt_sha256=pins['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],container_sha256=orig['sha256'],all_container_path_refs_retained=g['paths'],actual_member_count=4,actual_decoded_bytes=14200,member_rows_sha256=sha(canon(rows)),exact_member_row_equality=True,typed_checksum_manifest_exact=True,all_members_exact_local_byte_alias=True,direct_historical_reference_gap=gap,readme_sha256=next(r['sha256']for r in rows if r['name']=='README.md'),external_direct_reference_content_hashed=False,all_other_63_groups_unresolved=True,actual_legal_replay=False,no_extraction=True,no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=16384,'receipt cap')
 with out.open('xb')as f:f.write(bb);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
