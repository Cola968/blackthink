#!/usr/bin/env python3
"""Independent exact B5 companion telemetry metadata only. Never read a game body."""
import argparse,collections,datetime as dt,hashlib,json,math,os,pathlib,stat,time
P=pathlib.Path
D='day25-expansion/agent05-quarantine-outer-inventory';DRAFT='5069fd7a023e522efb38b0d49d8484be3e78e7703b7fe0b813b8d1306205d96f';B5P='1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10';B5I='339cd764d45a6f1efc14f1acd73756c7b981cda80e9c2e4331eeca86134c0ac2'
sha=lambda b:hashlib.sha256(b).hexdigest();canon=lambda a:json.dumps(a,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n';now=lambda:dt.datetime.now(dt.timezone.utc)
def need(ok,msg):
 if not ok:raise ValueError(msg)
def pairs(xs):
 d={}
 for k,v in xs:need(k not in d,'duplicate JSON field '+k);d[k]=v
 return d
def bad(x):raise ValueError('bad number '+x)
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def sig(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def read(p,expected):
 b=p.read_bytes();need(sha(b)==expected,'exact control digest');return parse(b)
NATIVE={'game_seconds','generator','how','index','native_over','nodes_are_real','nodes_fast','nodes_sampled','plies','samples','searches_fast','searches_sampled','seconds_fast','seconds_sampled'}
FALLBACK={'game_seconds','generator','how','index','plies','samples'}
TERMINATIONS={'checkmate','threefold-next','insufficient','50claim','stalemate','ply-limit'}
def classify(z,index):
 need(type(z)is dict and type(z['index'])is int and z['index']==index and type(z['plies'])is int and 0<=z['plies']<=300 and type(z['samples'])is int and z['samples']>=0 and type(z['game_seconds'])is float and math.isfinite(z['game_seconds'])and z['game_seconds']>=0,'strict stats numeric telemetry/index')
 if set(z)==NATIVE:
  need(z['generator']=='native'and z['how']=='native'and z['native_over']in TERMINATIONS and z['nodes_are_real']is True and all(type(z[k])is int and z[k]>=0 for k in ('nodes_fast','nodes_sampled','searches_fast','searches_sampled'))and all(type(z[k])is float and math.isfinite(z[k])and z[k]>=0 for k in ('seconds_fast','seconds_sampled')),'exact native telemetry schema');return 'native_telemetry'
 need(set(z)==FALLBACK and z['generator']=='python'and z['how']=='python-fallback (native tool did not return the game)','exact six-field Python fallback telemetry');return 'python_fallback_telemetry'
def current(doc):
 lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=now()<hi and 0<(hi-lo).total_seconds()<=300,'current bounded telemetry lease');return hi
def run(root,lease,lease_sha,out):
 folder=root/D;l=read(lease,lease_sha);need(l==dict(schema='RAM_E110_TELEMETRY_INDEPENDENT_METADATA_LEASE_V1',lease=l.get('lease'),issued_utc=l.get('issued_utc'),expires_utc=l.get('expires_utc'),draft_sha256=DRAFT,maximum_cpu_threads=1,maximum_files=2384,maximum_input_bytes=657525,maximum_output_bytes=1048576,metadata_only=True,actual_raw_game_body_read_authorized=False,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)and type(l['lease'])is str and l['lease'].startswith('DOT-')and all(type(l[k])is int for k in ('maximum_cpu_threads','maximum_files','maximum_input_bytes','maximum_output_bytes','budget_eur'))and all(l[k]is True for k in ('metadata_only','pc_off'))and all(l[k]is False for k in ('actual_raw_game_body_read_authorized','actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'typed root bounded metadata-only lease');hi=current(l)
 draft=folder/'B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json';x=read(draft,DRAFT);p=read(folder/'E110-B5-ACTUAL.json',B5P);i=read(folder/'E110-B5-AG07-ACTUAL.json',B5I);need(i['producer_receipt_sha256']==B5P and i['files_sha256']==p['files_sha256']==sha(canon(p['files']))and i['independent_exact_file_digest_equality']is True and x['b5_files_sha256']==i['files_sha256'],'exact actual B5 byte ledger, no game body read');raw={z['path']:z for z in p['files']};rows=x['files'];names=[z['path']for z in rows]
 need(len(rows)==2384 and names==sorted(set(names))and sha(canon(rows))==x['files_sha256']and sum(z['bytes']for z in rows)==657525 and {z['game_raw_path']for z in rows}==set(raw),'exact telemetry candidate refs')
 sums={str(P('bt-feature-audit/dot-40k-candidate-01')/n):h for h,n in (ln.split()for ln in (root/'bt-feature-audit/dot-40k-candidate-01/SHA256SUMS').read_text().splitlines())};parents={str(P(z['path']).parent)for z in rows};found={str(f.relative_to(root))for parent in parents for f in (root/parent).iterdir()if f.is_file()};need(found==set(names),'exact metadata-only stats file namespace')
 need(not out.exists()and not out.is_symlink()and out.parent.resolve()==folder,'fresh exact aggregate proof output')
 checked=[];stamps={};keys=collections.Counter();fallback=[];bytes_=0;start=time.monotonic()
 for row in rows:
  need(now()<hi and len(checked)<2384,'stats-only lease/current count');name=row['path'];f=root/name;need(f.resolve()==f and f.is_file()and not f.is_symlink()and P(name).parent.name=='stats','exact metadata path');g=str(P(name).parent.parent/'games'/f.name);need(g==row['game_raw_path']and g in raw and raw[g]['sha256']==row['game_raw_sha256']and raw[g]['bytes']==row['game_raw_bytes'],'exact same-index B5 raw digest link')
  s=sig(f.stat());need(stat.S_ISREG(s[2])and s[3]==row['bytes']and bytes_+s[3]<=657525,'stats byte cap');fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
  with os.fdopen(fd,'rb')as stream:
   need(sig(os.fstat(stream.fileno()))==s,'stats fd identity');b=stream.read(s[3]);need(len(b)==s[3]and sig(os.fstat(stream.fileno()))==s,'stats exact byte count/identity')
  need(sig(f.stat())==s and sha(b)==row['sha256'],'stats byte identity');bytes_+=len(b);stamps[name]=s;z=parse(b);kind=classify(z,int(f.stem));need(kind==row['schema_type']and z['index']==row['game_index'],'exact stats schema/index linked');keys[kind]+=1
  if kind=='python_fallback_telemetry':fallback.append(g)
  h=sums.get(name);need((h is not None)==row['existing_checksum_match']and (h is None or h==sha(b))and row['proposed_role']=='SUPPORT_METADATA','previous metadata checksum / support role');checked.append(row)
 need(bytes_==657525 and checked==rows and len(fallback)==1 and fallback[0].endswith('000001938.json') and all(sig((root/k).stat())==s for k,s in stamps.items())and now()<hi and keys=={'native_telemetry':2383,'python_fallback_telemetry':1}and fallback==x['fallback_raw_game_paths'],'complete exact metadata stats terminal')
 y=dict(schema='AG07_B5_COMPANION_TELEMETRY_INDEPENDENT_SUPPORT_V1',source_run=x['source_run'],agent='AG07',status='METADATA_SUPPORT_ROLE_ONLY_VERIFIED',draft_sha256=DRAFT,b5_producer_receipt_sha256=B5P,b5_independent_receipt_sha256=B5I,b5_file_ledger_sha256=i['files_sha256'],coordinator_metadata_lease_sha256=lease_sha,exclusive_metadata_lease=l['lease'],verifier_sha256=sha(P(__file__).read_bytes()),stats_files=len(rows),actual_stats_bytes_read=bytes_,stats_files_sha256=sha(canon(checked)),existing_checksums_matched=sum(row['existing_checksum_match']for row in rows),new_metadata_digests=sum(not row['existing_checksum_match']for row in rows),native_telemetry=keys['native_telemetry'],python_fallback_telemetry=keys['python_fallback_telemetry'],all_stats_byte_sha_equal=True,all_raw_game_digest_links_exact=True,all_game_raw_paths_retained=True,no_raw_move_fen_pgn_history_fields=True,actual_raw_game_body_read=False,actual_legal_history_replayed=False,archive_members_decompressed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start)
 b=canon(y);need(len(b)<=1048576,'output cap')
 with out.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==b and now()<hi,'terminal lease/readback');print(sha(b),flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--root',required=True,type=P);a.add_argument('--lease',required=True,type=P);a.add_argument('--lease-sha',required=True);a.add_argument('--out',required=True,type=P);x=a.parse_args();run(x.root.resolve(strict=True),x.lease,x.lease_sha,x.out.resolve())
