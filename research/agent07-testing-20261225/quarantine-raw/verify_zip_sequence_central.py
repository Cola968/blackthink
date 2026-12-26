#!/usr/bin/env python3
"""Independent central-only ZIP sequence verification, using explicit unbuffered pread.
Never opens ZipFile, local header, member stream or data payload.
"""
import argparse,datetime as dt,hashlib,json,os,pathlib,re,resource,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='ZIP_REPORT_BACKED_REMAINING_423_CENTRAL_ONLY'
PRODUCER='d78ac704c3604d06726bd553ddda715c47c731bdc8a019cee3f56b30107db285'
PAST={'E113-ZIP1-ACTUAL.json':'00f3b8a71d78ff475767b2395cbc8eaf5512055f0a801b73362dce4eb868160b','E113-ZIP1-AG07-ACTUAL.json':'ed6190baaf4c982c8d2dce5799fd648fb972bbc8d68062e66a115e3d52143ca8','E114-ZIP-BATCH2-ACTUAL.json':'ea4cf517b00e4f624cfbdc46946eb4c17b0ff81e7c9c906a446a9d2f637f848c','E114-ZIP-BATCH2-AG07-ACTUAL.json':'7472a9615059b4faa0003ab52eaa96d1b3583a5f4299105b3e77671a1e76005e'}
PINS={'request':'04cd19b892765fb1b9d72d3532a662d8f6c2727f9f18e35e0ce484c2c76b724e','schedule':'0a2dbd4a27fb6738a78e902b4d726e9eb096d455b087d8e67734c9dbc92ffd08','groups':'f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01','prior':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','b3_plan':'0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1'}
# Exact producer runner/review pins are externally bound by the eventual root verification lease.
def req(x,m):
 if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
def parse(b):
 def hook(items):
  x={}
  for k,v in items:req(k not in x,'duplicate JSON');x[k]=v
  return x
 def bad(x):raise ValueError('nonfinite JSON')
 return json.loads(b,object_pairs_hook=hook,parse_constant=bad)
def now():return dt.datetime.now(dt.timezone.utc)
def stamp(s):return(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def path(root,n):
 req(type(n)is str and n and not P(n).is_absolute() and '..' not in P(n).parts,'relative path');p=root/n;req(p.resolve()==p and p.is_file(),'regular immutable path');return p
def u(b,o,n):return int.from_bytes(b[o:o+n],'little')
def safe(n):
 return bool(n) and all(32<=ord(c)<127 for c in n) and not n.startswith('/') and '\\' not in n and all(x not in ('','.','..') for x in n.split('/')) and not any(x.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst')) for x in n.split('/'))
def central(p,expected,guard):
 guard();a=stamp(p.stat());b=(expected['dev'],expected['inode'],expected['mode'],expected['bytes'],expected['mtime_ns'],expected['ctime_ns']);req(a==b and stat.S_ISREG(a[2]) and a[3]>=22,'B3 archive identity')
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  req(stamp(os.fstat(fd))==a,'fd identity')
  tail=os.pread(fd,22,a[3]-22);req(len(tail)==22 and tail[:4]==b'PK\x05\x06','exact EOCD')
  n=u(tail,10,2);length=u(tail,12,4);offset=u(tail,16,4)
  req(u(tail,4,2)==u(tail,6,2)==u(tail,20,2)==0 and u(tail,8,2)==n and 0<n<=512 and 0<length<=2**20 and offset+length==a[3]-22,'standard no-comment central directory')
  raw=os.pread(fd,length,offset);req(len(raw)==length and stamp(os.fstat(fd))==a,'central exact bytes')
 finally:os.close(fd)
 req(stamp(p.stat())==a,'archive identity drift');i=0;rows=[];local_offsets=set()
 while i<len(raw):
  guard();req(i+46<=len(raw) and raw[i:i+4]==b'PK\x01\x02','central fixed header')
  h=raw[i:i+46];nlen=u(h,28,2);extra=u(h,30,2);comment=u(h,32,2);loc=u(h,42,4);cs=u(h,20,4);us=u(h,24,4)
  req(0<nlen<=1024 and extra==comment==u(h,34,2)==u(h,8,2)==0 and u(h,10,2)==8 and us<=16*2**20 and loc not in local_offsets and loc+30+nlen+cs<=offset and i+46+nlen<=len(raw),'typed central geometry');local_offsets.add(loc)
  name=raw[i+46:i+46+nlen].decode('ascii','strict');ea=u(h,38,4)
  req(safe(name) and stat.S_IFMT(ea>>16) in (0,stat.S_IFREG),'safe regular member')
  rows.append(dict(name=name,size=us,compressed=cs,crc=u(h,16,4),method=8,flag_bits=0,external_attr=ea,create_system=h[5],is_dir=False));i+=46+nlen
 req(i==len(raw) and len(rows)==n==len({x['name'].casefold() for x in rows}),'exact count/duplicate member')
 return rows,22+len(raw),a
def lease_doc(l,b):
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0) and lo<=now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent central lease')
 expected=dict(schema='AG07_ZIP_SEQUENCE_CENTRAL_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=b,producer_exit=0,no_active_central_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_rss_bytes=256*2**20,exclusive_central_metadata_only=True,member_payload_read_authorized=False,archive_decode_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return hi
def main():
 a=argparse.ArgumentParser()
 for k in ['root','request','schedule','groups','prior','b3-plan','runner','review','producer-lease','preflight-receipt','verification-lease','out']:a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names=[*PINS,'runner','review','producer_lease','preflight_receipt','verification_lease'];raw={k:path(root,getattr(q,k)).read_bytes() for k in names}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact metadata pin '+k)
 req(sha(raw['runner'])==PRODUCER,'exact final central producer')
 binds={k+'_sha256':sha(raw[k]) for k in names if k!='verification_lease'};binds['verifier_sha256']=sha(P(__file__).read_bytes())
 l=parse(raw['verification_lease']);expiry=lease_doc(l,binds);req(len(os.sched_getaffinity(0))==1,'one CPU');resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(expiry-now()).total_seconds()
 def guard():req(now()<expiry and time.monotonic()<deadline,'central deadline')
 p=parse(raw['preflight_receipt']);pl=parse(raw['producer_lease']);review=parse(raw['review']);sc=parse(raw['schedule']);gg=parse(raw['groups']);old=parse(raw['prior']);b3=parse(raw['b3_plan'])
 pb=dict(request_sha256=PINS['request'],runner_sha256=binds['runner_sha256'],static_review_sha256=binds['review_sha256'],schedule_sha256=PINS['schedule'],container_groups_sha256=PINS['groups'])
 req(p['schema']=='AG05_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_RECEIPT_V1' and p['source_run']==RUN and p['scope_id']==SCOPE and p['status']=='CENTRAL_PREFLIGHT_REVIEW_PENDING' and p['bindings']==pb==pl['bindings'] and p['root_lease_sha256']==binds['producer_lease_sha256'],'actual producer receipt')
 req(review['schema']=='AG07_ZIP_SEQUENCE_CENTRAL_STATIC_REVIEW_V1' and review['runner_sha256']==binds['runner_sha256'] and review['request_sha256']==PINS['request'] and review['no_member_payload_reads']is True and review['no_archive_decode']is True,'actual reviewed exact central code')
 req(p['blocked_groups']==[] and p['unparsed_container_paths']==[] and p['member_payload_bytes_read']==0 and p['actual_member_decode']is False and p['all_prior_coverage_complete']is False and p['global_historical_clearance']is False and p['no_source']is True and p['no_labels']is True and p['no_training']is True,'metadata only scope')
 req(len(p['batches'])==len(sc['batches'])==27 and p['batches_sha256']==sha(canon(p['batches'])),'exact ordered batch ledger')
 folder=path(root,q.request).parent
 past={};past_bytes=0
 for n,h in PAST.items():
  b=(folder/n).read_bytes();req(sha(b)==h,'exact prior ZIP terminal');past[n]=parse(b);past_bytes+=len(b)
 for n in ('E113-ZIP1-EXIT.txt','E113-ZIP1-AG07-EXIT.txt','E114-ZIP-BATCH2-EXIT.txt','E114-ZIP-BATCH2-AG07-EXIT.txt'):req((folder/n).read_text().strip()=='0','prior actual ZIP exit')
 a,b=past['E113-ZIP1-ACTUAL.json'],past['E113-ZIP1-AG07-ACTUAL.json'];c,d=past['E114-ZIP-BATCH2-ACTUAL.json'],past['E114-ZIP-BATCH2-AG07-ACTUAL.json']
 req(b['exact_member_row_equality'] is True and b['member_rows_sha256']==a['member_rows_sha256'] and d['exact_member_row_equality'] is True and d['groups_sha256']==c['groups_sha256'] and a['all_members_exact_classified'] is True and c['all_members_exact_classified'] is True,'exact prior ZIP proof pairs')
 past_paths=set(a['all_container_path_refs_retained'])
 for x in c['groups']:req(not(past_paths&set(x['all_container_path_refs_retained'])),'prior group overlap');past_paths.update(x['all_container_path_refs_retained'])
 req(len(past_paths)==20 and past_bytes==p['previous_actual_archive_receipt_bytes'] and p['max_independent_central_receipt_bytes']==65536,'prior exact groups and budget')
 evidence={}
 gd={x['representative']:x for x in gg['groups']};st={x['path']:x for x in b3['files']};od={x['path']:x for x in old['files']};seen={};count=entries=representative_entries=total=0;group_rows=[]
 for actual,planned in zip(p['batches'],sc['batches']):
  req(actual['batch_index']==planned['batch_index'] and actual['status']=='CENTRAL_BATCH_PLAN_REVIEW_PENDING' and len(actual['groups'])==len(planned['groups'])==actual['group_count'],'batch exact plan')
  for g,s in zip(actual['groups'],planned['groups']):
   grp=gd[s['representative']];req(g['container_group']==grp and g['status']=='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING','group exact')
   ref=g['report_ref'];o=od[ref['path']];req((o['sha256'],o['bytes'])==(ref['sha256'],ref['bytes']) and ref['sha256']==s['report_source_sha256'],'report actual prior')
   r=path(root,ref['path']).read_bytes();req(len(r)==ref['bytes'] and sha(r)==ref['sha256'],'report SHA');evidence[ref['path']]=(ref['sha256'],ref['bytes']);report=parse(r);req(report['training_authorized']is False,'report scope')
   mm=None;group_bytes=0
   for n in grp['paths']:
    req(n not in seen and n not in past_paths,'duplicate or previously proven container ref');x,sz,identity=central(path(root,n),st[n],guard);seen[n]=identity;group_bytes+=sz;entries+=len(x)
    req(mm is None or mm==x,'copy central row mismatch');mm=x
   req(len(mm)==g['member_count']==s['all_entry_count_metadata'] and g['central_metadata_sha256']==sha(canon(mm)) and mm==[{k:y[k] for k in x} for x,y in zip(mm,g['members'])] and len(mm)==len(g['members']) and group_bytes==g['actual_central_bytes_read'],'independent central row exact equality')
   req({x['name'][4:] for x in mm if x['name'].startswith('raw/')}==set(report['files'])|{'REPORT.json'},'exact report member names')
   for m in g['members']:
    role=m['proposed_role'];n=m['name']
    if role=='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH':
     v=m['verified_local_ref'];o=od[v['path']];req((o['sha256'],o['bytes'])==(v['sha256'],v['bytes']) and o['independent_exact_file_digest_equality']is True and m['expected_sha256']==v['sha256'] and (n=='raw/REPORT.json' or report['files'][n[4:]]==v['sha256']),'prior alias/report SHA exact')
    elif role=='EMPTY_TELEMETRY_SUPPORT':req(n.endswith('.stderr') and m['size']==0 and report['files'][n[4:]]==sha(b''),'empty telemetry exact')
    elif role=='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW':
     v=m['static_metadata_ref'];b=path(root,v['path']).read_bytes();req(len(b)==v['bytes']==m['size'] and sha(b)==v['sha256']==m['expected_sha256'],'static source exact');evidence[v['path']]=(v['sha256'],v['bytes'])
     if v['metadata_role']=='SOURCE_PRODUCER_CODE':req(v['sha256']==report['producer_sha256'],'producer code report')
     elif v['metadata_role']=='SOURCE_GAME_DRIVER_CODE':req(v['sha256']==report['engine_source_sha256'],'driver code report')
     else:req(v['metadata_role']=='SOURCE_PACKAGE_DOCUMENTATION' and n=='README.txt','README role')
    else:req(role=='TYPED_MEMBER_MANIFEST_PENDING_PARSE' and n=='MANIFEST-SHA256.json','typed manifest only')
   req(sum(x['size'] for x in mm)==g['declared_uncompressed_bytes']<=32*2**20,'declared group cap')
   group_rows.append([g['scope_id'],g['central_metadata_sha256'],group_bytes]);count+=1;representative_entries+=len(mm);total+=group_bytes
 req((count,len(seen),entries,representative_entries)==(423,848,20096,10023) and total==p['actual_central_metadata_bytes_read'] and p['actual_central_paths_attempted']==p['actual_central_paths_parsed']==848 and p['actual_all_copy_central_entries_parsed']==entries,'all central metadata coverage')
 def terminal():
  guard()
  for n,s in seen.items():req(stamp(path(root,n).stat())==s,'terminal archive identity drift')
  for k in names:req(path(root,getattr(q,k)).read_bytes()==raw[k],'terminal metadata input drift')
  for n,(h,z) in evidence.items():
   b=path(root,n).read_bytes();req(len(b)==z and sha(b)==h,'terminal static metadata drift')
  for n,h in PAST.items():req(sha((folder/n).read_bytes())==h,'terminal prior ZIP proof drift')
  guard()
 terminal();out=root/q.out;req(out.parent==path(root,q.request).parent and not out.exists(),'fresh root output')
 receipt=dict(schema='AG07_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='CENTRAL_PREFLIGHT_INDEPENDENT_VERIFIED_REVIEW_PENDING',bindings=binds,preflight_receipt_sha256=binds['preflight_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],batches_sha256=p['batches_sha256'],all_group_central_rows_exact=True,actual_central_group_count=count,actual_central_path_count=len(seen),actual_all_copy_central_entries=entries,actual_representative_entries=representative_entries,actual_central_metadata_bytes_read=total,ordered_group_metadata_sha256=sha(canon(group_rows)),member_payload_bytes_read=0,actual_member_decode=False,global_historical_clearance=False,all_prior_coverage_complete=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 b=canon(receipt);req(len(b)<=65536,'independent receipt cap');req(len(b)+len(raw['preflight_receipt'])+p['estimated_future_all_batch_receipts_upper_bytes']+p['previous_actual_archive_receipt_bytes']<=16*2**20,'combined receipts cap')
 with out.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==b,'readback');terminal();print(sha(b))
if __name__=='__main__':main()
