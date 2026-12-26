#!/usr/bin/env python3
"""Lease-gated exact ZIP central directory preflight ONLY. Never ZipFile.open/read member bytes."""
import argparse,collections,datetime as dt,hashlib,json,os,pathlib,re,resource,stat,struct,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='ZIP_REPORT_BACKED_REMAINING_423_CENTRAL_ONLY'
REQUEST_SHA='04cd19b892765fb1b9d72d3532a662d8f6c2727f9f18e35e0ce484c2c76b724e'
SCHEDULE_SHA='0a2dbd4a27fb6738a78e902b4d726e9eb096d455b087d8e67734c9dbc92ffd08'
GROUP_SHA='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01'
PRIOR_SHA='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09'
B3_PLAN_SHA='0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1'
EOCD=struct.Struct('<4s4H2IH');CD=struct.Struct('<4s6H3I5H2I')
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
def stamp(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def safe_member(n):return type(n)is str and n and not n.startswith(('/','\\'))and '\\' not in n and P(n).as_posix()==n and all(x not in ('','.','..')for x in n.split('/'))and not any(ord(c)<32 or ord(c)==127 for c in n)and not any(x.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst'))for x in n.split('/'))
def central_only(f,expected,guard,meter=None):
 """Read exactly 22-byte EOCD and its bounded central directory. No member/local headers or data."""
 guard();a=f.stat();x=(expected['dev'],expected['inode'],expected['mode'],expected['bytes'],expected['mtime_ns'],expected['ctime_ns']);need(stamp(a)==x and stat.S_ISREG(a.st_mode)and a.st_size>=EOCD.size,'B3 full stat identity drift')
 if meter is not None:meter['attempted'].append(str(f))
 fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb',buffering=0)as stream:
  need(stamp(os.fstat(stream.fileno()))==x,'archive fd identity')
  stream.seek(a.st_size-EOCD.size);tail=stream.read(EOCD.size)
  if meter is not None:meter['bytes']+=len(tail)
  need(len(tail)==EOCD.size,'EOCD truncated')
  sig,disk,cd_disk,on_disk,count,cd_size,cd_offset,comment=EOCD.unpack(tail)
  need(sig==b'PK\x05\x06'and disk==cd_disk==comment==0 and on_disk==count and 0<count<=512 and 0<cd_size<=2**20 and cd_offset+cd_size==a.st_size-EOCD.size,'exact standard no-comment single-disk central directory required; unknown ZIP variant BLOCK')
  stream.seek(cd_offset);central=stream.read(cd_size)
  if meter is not None:meter['bytes']+=len(central)
  need(len(central)==cd_size and stamp(os.fstat(stream.fileno()))==x,'central bytes or fd identity drift')
 need(stamp(f.stat())==x,'archive postread stat drift')
 pos=0;rows=[];offsets=set()
 while pos<len(central):
  guard();need(pos+CD.size<=len(central),'central record truncation')
  fields=CD.unpack_from(central,pos);sig,made,needed,flags,method,mt,md,crc,cs,us,nl,el,cl,disk_start,ia,ea,offset=fields
  end=pos+CD.size+nl+el+cl
  need(sig==b'PK\x01\x02'and end<=len(central)and 0<nl<=1024 and el==cl==disk_start==0 and flags==0 and method==8 and offset<cd_offset and offset not in offsets and offset+30+nl+cs<=cd_offset and cs<=cd_offset and us<=16*2**20,'safe typed central record only; unknown ZIP feature BLOCK')
  name=central[pos+CD.size:pos+CD.size+nl].decode('ascii','strict');typ=stat.S_IFMT(ea>>16)
  need(safe_member(name)and typ in (0,stat.S_IFREG)and not name.endswith('/'),'unsafe/nested/nonregular member BLOCK')
  offsets.add(offset);rows.append(dict(name=name,size=us,compressed=cs,crc=crc,method=method,flag_bits=flags,external_attr=ea,create_system=made>>8,is_dir=False));pos=end
 need(pos==len(central)and len(rows)==count==len({r['name']for r in rows})==len({r['name'].casefold()for r in rows}),'central exact count/duplicate member')
 if meter is not None:meter['parsed'].append(str(f));meter['entries']+=len(rows)
 return rows,EOCD.size+len(central),x
def review_doc(runner):
 return dict(schema='AG07_ZIP_SEQUENCE_CENTRAL_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,request_sha256=REQUEST_SHA,runner_sha256=runner,schedule_sha256=SCHEDULE_SHA,container_groups_sha256=GROUP_SHA,exact_423_groups_848_paths_reviewed=True,central_only_parser_reviewed=True,no_member_payload_reads=True,no_archive_decode=True,all_unknown_groups_fail_closed=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_doc(doc,binding):
 lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc'])
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=300,'current exclusive central-only lease')
 expected=dict(schema='AG05_ZIP_SEQUENCE_CENTRAL_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=binding,cpu=doc.get('cpu'),max_cpu_threads=1,max_receipt_bytes=8*2**20,max_rss_bytes=256*2**20,exclusive_central_metadata_only=True,no_other_heavy_jobs=True,member_payload_read_authorized=False,archive_decode_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(canon(doc)==canon(expected)and str(doc.get('lease_id','')).startswith('DOT-')and type(doc.get('cpu'))is int and doc['cpu']in os.sched_getaffinity(0),'exact actual root central lease')
 os.sched_setaffinity(0,{doc['cpu']});return hi
def load(root,folder,name,h):
 f=pth(root,str((folder/name).relative_to(root)));b=f.read_bytes();need(sha(b)==h,'exact metadata pin '+name);return read_json(b)
def plan_group(root,grp,entry,old,b3stats,source,guard,meter):
 name=grp['representative'];stem=P(name).stem.removeprefix('GEN17-Independent-');base='gen17-night/'+stem
 rpath=base+'/REPORT.json';rv=old[rpath];rep=pth(root,rpath).read_bytes();need(len(rep)==rv['bytes']and sha(rep)==rv['sha256']==entry['report_source_sha256'],'exact independently hashed report');q=read_json(rep);need(q.get('training_authorized')is False,'prior report no training authorization')
 mm=None;read_bytes=0;checks=[]
 for k in grp['paths']:
  rows,n,st=central_only(pth(root,k),b3stats[k],guard,meter);read_bytes+=n;checks.append((k,st));need(mm is None or rows==mm,'same container SHA copies central metadata mismatch');mm=rows
 need(len(mm)==entry['all_entry_count_metadata'],'exact representative all entry count')
 expected_raw={'raw/'+n for n in q['files']}|{'raw/REPORT.json'};need({x['name']for x in mm if x['name'].startswith('raw/')}==expected_raw,'exact report-backed raw member names')
 st=[x for x in mm if not x['name'].startswith('raw/')];need(len(st)==4 and {x['name']for x in st if x['name']in ('README.txt','MANIFEST-SHA256.json')}=={'README.txt','MANIFEST-SHA256.json'},'exact four static/manifest entries')
 pn=[x['name']for x in st if x['name'].endswith('.py')];dn=[x['name']for x in st if x['name'].endswith('.cpp')];need(len(pn)==len(dn)==1,'exact source/driver member schema')
 static={pn[0]:source[q['producer_sha256']],dn[0]:source[q['engine_source_sha256']],'README.txt':source['README']}
 for x in mm:
  n=x['name']
  if n.startswith('raw/'):
   k=base+'/'+n[4:]
   if n.endswith('.stderr'):
    need(x['size']==0 and q['files'][n[4:]]==sha(b''),'nonempty stderr needs independent typed proof; BLOCK')
    x.update(proposed_role='EMPTY_TELEMETRY_SUPPORT',expected_sha256=sha(b''),verified_local_ref=None)
   else:
    v=old[k];need(v['independent_exact_file_digest_equality']is True and v['bytes']==x['size']and (n=='raw/REPORT.json'or q['files'][n[4:]]==v['sha256']),'exact independently verified local raw ref and report digest equality')
    x.update(proposed_role='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH',expected_sha256=v['sha256'],verified_local_ref={j:v[j]for j in ('path','sha256','bytes')},underlying_role=v['proposed_role'])
  elif n in static:
   v=static[n];need(v['bytes']==x['size'],'exact static metadata member size')
   x.update(proposed_role='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW',expected_sha256=v['sha256'],static_metadata_ref=v)
  elif n=='MANIFEST-SHA256.json':x.update(proposed_role='TYPED_MEMBER_MANIFEST_PENDING_PARSE',expected_sha256=None)
  else:raise ValueError('unexpected member role')
 total=sum(x['size']for x in mm);need(total<=32*2**20 and total<=entry['provisional_decoded_upper_bytes'],'exact group decoded cap')
 for k,st in checks:need(stamp(pth(root,k).stat())==st,'central terminal archive stat drift')
 keys=('name','size','compressed','crc','method','flag_bits','external_attr','create_system','is_dir')
 return dict(scope_id=stem,status='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING',container_group=grp,central_metadata_sha256=sha(canon([{k:v for k,v in x.items()if k in keys}for x in mm])),member_count=len(mm),declared_uncompressed_bytes=total,member_size_cap=16*2**20,decoded_group_cap=32*2**20,static_member_refs=static,report_ref={k:rv[k]for k in ('path','sha256','bytes')},members=mm,actual_central_bytes_read=read_bytes)
def estimate(groups):
 # Conservative exact serialized worst-case member rows + explicit unresolved record for every entry,
 # group hashes/metadata overhead, outer receipt overhead and separate independent receipt max16KiB.
 rows=0
 for g in groups:
  if g.get('status')!='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING':continue
  rows+=4096+len(canon(g['container_group']['paths']))
  for m in g['members']:
   row=dict(name=m['name'],sha256='f'*64,bytes=m['size'],role='INDEPENDENTLY_STATIC_REVIEWED_NONPATH_METADATA_BYTE_ALIAS',expected_ref=m.get('verified_local_ref'),static_metadata_ref=m.get('static_metadata_ref'))
   rows+=len(canon(row))+len(canon(dict(name=m['name'],reason='x'*256)))+8
 return rows+16384,16384
def prior_zip_receipts(root,folder):
 pins={'E113-ZIP1-ACTUAL.json':'00f3b8a71d78ff475767b2395cbc8eaf5512055f0a801b73362dce4eb868160b','E113-ZIP1-AG07-ACTUAL.json':'ed6190baaf4c982c8d2dce5799fd648fb972bbc8d68062e66a115e3d52143ca8','E114-ZIP-BATCH2-ACTUAL.json':'ea4cf517b00e4f624cfbdc46946eb4c17b0ff81e7c9c906a446a9d2f637f848c','E114-ZIP-BATCH2-AG07-ACTUAL.json':'7472a9615059b4faa0003ab52eaa96d1b3583a5f4299105b3e77671a1e76005e'}
 docs={k:load(root,folder,k,h)for k,h in pins.items()}
 for n in ('E113-ZIP1-EXIT.txt','E113-ZIP1-AG07-EXIT.txt','E114-ZIP-BATCH2-EXIT.txt','E114-ZIP-BATCH2-AG07-EXIT.txt'):
  need(pth(root,str((folder/n).relative_to(root))).read_text().strip()=='0','prior actual ZIP producer/independent terminal exit')
 p=docs['E113-ZIP1-ACTUAL.json'];i=docs['E113-ZIP1-AG07-ACTUAL.json']
 need(p['schema']=='AG05_ZIP_MEMBER_PROOF_RECEIPT_V1'and p['status']=='SCOPED_MEMBER_PROOF_REVIEW_PENDING'and p['all_members_exact_classified']is True and not p['unresolved'] and i['schema']=='AG07_ZIP_MEMBER_TERMINAL_INDEPENDENT_V1'and i['bindings']['producer_receipt_sha256']==pins['E113-ZIP1-ACTUAL.json'] and i['exact_member_row_equality']is True and i['member_rows_sha256']==p['member_rows_sha256']==sha(canon(p['member_rows'])) and i['actual_legal_replay']is False and i['no_alias_dedupe_authorized']is True and i['all_container_path_refs_retained']==p['all_container_path_refs_retained'],'exact earlier ZIP1 actual receipt pair')
 p2=docs['E114-ZIP-BATCH2-ACTUAL.json'];i2=docs['E114-ZIP-BATCH2-AG07-ACTUAL.json']
 need(p2['schema']=='AG05_ZIP_BATCH2_MEMBER_PROOF_RECEIPT_V1'and p2['status']=='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING'and p2['all_members_exact_classified']is True and p2['unresolved_count']==0 and i2['bindings']['producer_receipt_sha256']==pins['E114-ZIP-BATCH2-ACTUAL.json'] and i2['exact_member_row_equality']is True and i2['groups_sha256']==p2['groups_sha256']==sha(canon(p2['groups']))and i2['actual_legal_replay']is False and i2['no_alias_dedupe_authorized']is True and p2['group_count']==i2['group_count']==8,'exact earlier ZIP2 actual receipt pair')
 paths=set(p['all_container_path_refs_retained']);need(len(paths)==3,'ZIP1 refs')
 for z in p2['groups']:
  need(not(paths&set(z['all_container_path_refs_retained']))and z['all_members_exact_classified']is True,'earlier group overlap')
  paths.update(z['all_container_path_refs_retained'])
 need(len(paths)==20,'exact earlier nine groups container path refs')
 return paths,sum((folder/n).stat().st_size for n in pins)

def main():
 a=argparse.ArgumentParser();a.add_argument('--root',required=True);a.add_argument('--request',required=True);a.add_argument('--independent-review',required=True);a.add_argument('--lease',required=True);a.add_argument('--out',required=True);x=a.parse_args();root=P(x.root).resolve()
 reqf=pth(root,x.request);raw=reqf.read_bytes();need(sha(raw)==REQUEST_SHA,'exact fixed central request');req=read_json(raw);need(req['schema']=='AG05_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_REQUEST_V1'and req['member_payload_read_authorized']is False and req['group_count']==423 and req['container_path_count']==848,'exact scope')
 runner=sha(P(__file__).read_bytes());review_raw=pth(root,x.independent_review).read_bytes();need(canon(read_json(review_raw))==canon(review_doc(runner)),'exact independent AG07 static review required')
 lr=pth(root,x.lease).read_bytes();binding=dict(request_sha256=REQUEST_SHA,runner_sha256=runner,static_review_sha256=sha(review_raw),schedule_sha256=SCHEDULE_SHA,container_groups_sha256=GROUP_SHA)
 expiry=lease_doc(read_json(lr),binding);resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(expiry-utc()).total_seconds()
 def guard():need(utc()<expiry and time.monotonic()<deadline,'central-only deadline')
 out=root/x.out;need(out.parent.resolve()==out.parent and out.parent==reqf.parent and not out.exists(),'fresh exact receipt output')
 sv=os.statvfs(out.parent);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+8*2**20,'preserve future source/storage floor')
 folder=reqf.parent;schedule=load(root,folder,'ZIP-REMAINING-CANDIDATE-SEQUENCE-DRAFT.json',SCHEDULE_SHA);groups=load(root,folder,'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json',GROUP_SHA);prior=load(root,folder,'OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR_SHA);b3=load(root,folder,'HASH-B3-PLAN.json',B3_PLAN_SHA)
 past_paths,previous_receipts=prior_zip_receipts(root,folder)
 old={z['path']:z for z in prior['files']};b3stats={z['path']:z for z in b3['files']};gm={z['representative']:z for z in groups['groups']}
 source={}
 for f in sorted(list((root/'gen17-night').glob('produce*.py'))+list((root/'gen17-night').glob('selfplay*.cpp'))+[root/'gen17-recovery/selfplay_gen17.cpp']):
  if f.is_file():
   guard();b=f.read_bytes();source[sha(b)]=dict(path=str(f.relative_to(root)),sha256=sha(b),bytes=len(b),metadata_role='SOURCE_PRODUCER_CODE'if f.suffix=='.py'else'SOURCE_GAME_DRIVER_CODE')
 f=root/'gen17-night/README.txt';b=f.read_bytes();source['README']=dict(path='gen17-night/README.txt',sha256=sha(b),bytes=len(b),metadata_role='SOURCE_PACKAGE_DOCUMENTATION')
 results=[];blocked=[];allpaths=set();meter=dict(bytes=0,attempted=[],parsed=[],entries=0);start=time.monotonic();est_total=0
 for batch in schedule['batches']:
  pp=[]
  for entry in batch['groups']:
   guard();grp=gm[entry['representative']];need(not(set(grp['paths'])&(allpaths|past_paths)),'duplicate or previously proven container path scope');allpaths.update(grp['paths'])
   try:
    r=plan_group(root,grp,entry,old,b3stats,source,guard,meter);pp.append(r)
   except (ValueError,KeyError,OSError)as e:
    r=dict(scope_id=entry['representative'],status='CENTRAL_GROUP_BLOCK',container_group=grp,reason=str(e)[:256]);blocked.append(r);pp.append(r)
  total=sum(z.get('declared_uncompressed_bytes',0)for z in pp);est,ind=estimate(pp);budget_ok=total<=128*2**20 and est<=512*2**10
  if not budget_ok:blocked.append(dict(scope_id='batch'+str(batch['batch_index']),status='CENTRAL_BATCH_BUDGET_BLOCK',reason='decoded/receipt budget'));est_total+=est+ind
  else:est_total+=est+ind
  results.append(dict(batch_index=batch['batch_index'],group_count=len(pp),status='CENTRAL_BATCH_PLAN_REVIEW_PENDING'if budget_ok and all(g['status']=='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING'for g in pp)else'CENTRAL_BATCH_BLOCK',groups=pp,actual_declared_decoded_bytes=total,producer_receipt_upper_bytes=est,independent_receipt_upper_bytes=ind,decoded_batch_cap=128*2**20))
 need(len(results)==27 and sum(x['group_count']for x in results)==423 and len(allpaths)==848,'exact all preflight scope, no skip')
 for k in sorted(allpaths):
  guard();z=b3stats[k];need(stamp(pth(root,k).stat())==(z['dev'],z['inode'],z['mode'],z['bytes'],z['mtime_ns'],z['ctime_ns']),'terminal all-copy archive identity drift')
 if not blocked:need(len(meter['attempted'])==len(meter['parsed'])==848 and meter['entries']==20096 and sum(g['member_count']for b in results for g in b['groups'])==10023,'exact all representative/copy central entry coverage')
 need(prior_zip_receipts(root,folder)==(past_paths,previous_receipts),'previous actual ZIP terminal drift')
 receipt=dict(schema='AG05_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_RECEIPT_V1',source_run=RUN,scope_id=SCOPE,status='CENTRAL_PREFLIGHT_REVIEW_PENDING'if not blocked else'CENTRAL_PREFLIGHT_BLOCK',bindings=binding,root_lease_sha256=sha(lr),group_count=423,container_path_count=848,actual_central_metadata_bytes_read=meter['bytes'],actual_central_paths_attempted=len(meter['attempted']),actual_central_paths_parsed=len(meter['parsed']),actual_all_copy_central_entries_parsed=meter['entries'],unparsed_container_paths=sorted(set(allpaths)-{str(P(a).relative_to(root))for a in meter['parsed']}),member_payload_bytes_read=0,actual_member_decode=False,batches=results,batches_sha256=sha(canon(results)),blocked_groups=blocked,estimated_future_all_batch_receipts_upper_bytes=est_total,previous_actual_archive_receipt_bytes=previous_receipts,max_combined_archive_receipt_bytes=16*2**20,max_independent_central_receipt_bytes=65536,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,wall_seconds=time.monotonic()-start)
 payload=canon(receipt);need(len(payload)<=8*2**20,'preflight receipt cap')
 if len(payload)+est_total+previous_receipts+65536>16*2**20:
  receipt['status']='CENTRAL_PREFLIGHT_BLOCK';receipt['blocked_groups'].append(dict(scope_id='combined_receipt_budget',status='CENTRAL_RECEIPT_BUDGET_BLOCK',reason='estimated archive proof receipts exceed combined16MiB cap'));payload=canon(receipt)
 guard();need(len(payload)<=8*2**20,'final preflight receipt cap')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload,'receipt readback')
 for k in sorted(allpaths):
  guard();z=b3stats[k];need(stamp(pth(root,k).stat())==(z['dev'],z['inode'],z['mode'],z['bytes'],z['mtime_ns'],z['ctime_ns']),'late terminal all-copy identity drift')
 for z in results:
  for grp in z['groups']:
   if grp.get('status')!='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING':continue
   for ref in [grp['report_ref']]+list(grp['static_member_refs'].values()):
    guard();f=pth(root,ref['path']);v=f.read_bytes();need(len(v)==ref['bytes']and sha(v)==ref['sha256'],'late report/static source evidence drift')
 for n,h in (('ZIP-REMAINING-CANDIDATE-SEQUENCE-DRAFT.json',SCHEDULE_SHA),('ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json',GROUP_SHA),('OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR_SHA),('HASH-B3-PLAN.json',B3_PLAN_SHA)):need(sha((folder/n).read_bytes())==h,'late central metadata pin drift')
 need(prior_zip_receipts(root,folder)==(past_paths,previous_receipts)and pth(root,x.request).read_bytes()==raw and pth(root,x.independent_review).read_bytes()==review_raw and pth(root,x.lease).read_bytes()==lr,'late exact root/review/prior receipt drift');guard();print(json.dumps(dict(receipt_sha256=sha(payload),status=receipt['status'],groups=423,paths=848,blocked=len(receipt['blocked_groups']),central_bytes=meter['bytes'],receipt_bytes=len(payload),future_receipts_upper=est_total,wall_s=receipt['wall_seconds'])))
 if receipt['status']=='CENTRAL_PREFLIGHT_BLOCK':raise SystemExit(2)
if __name__=='__main__':main()

