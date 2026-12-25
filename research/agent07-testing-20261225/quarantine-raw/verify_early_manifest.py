#!/usr/bin/env python3
"""One exact early game-manifest metadata file only; no actual game body, replay or alias dedupe."""
import argparse,datetime as dt,hashlib,json,os,pathlib,re,stat,time
P=pathlib.Path
BASE='bt-feature-audit/dot-40k-candidate-01';MANIFEST=BASE+'/games-manifest.jsonl';MSHA='bf1891668fcc980b9f4338b956257010d9dff93b027d9f7df8add4e691ed23e2';BYTES=434425
D='day25-expansion/agent05-quarantine-outer-inventory';DRAFT='8ed9392a349db19607638c6fd85ece458a543b4ccec096fca1c6b3177b6f617e';B5P='1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10';B5I='339cd764d45a6f1efc14f1acd73756c7b981cda80e9c2e4331eeca86134c0ac2';STATS='5069fd7a023e522efb38b0d49d8484be3e78e7703b7fe0b813b8d1306205d96f';STATS_I='c30f1612330bc6f9695d21e152dc356d26fabd8c6fb2d7cad13c15a375484915'
sha=lambda b:hashlib.sha256(b).hexdigest();canon=lambda a:json.dumps(a,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n';now=lambda:dt.datetime.now(dt.timezone.utc)
def need(ok,msg):
 if not ok:raise ValueError(msg)
def pairs(xs):
 d={}
 for k,v in xs:need(k not in d,'duplicate JSON field '+k);d[k]=v
 return d
def bad(x):raise ValueError('invalid JSON '+x)
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def sig(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def read(p,expected):
 b=p.read_bytes();need(sha(b)==expected,'exact control digest');return parse(b)
def check_rows(raw,games,stats):
 need(raw.endswith(b'\n'),'complete manifest final line');seen=set();rows=[]
 for b in raw.splitlines():
  z=parse(b);need(set(z)=={'index','sha256','stats_sha256','result','termination'}and type(z['index'])is int and 0<=z['index']<2000 and z['index']not in seen and z['result']in ('1-0','0-1','1/2-1/2','*')and type(z['termination'])is str and len(z['termination'])<=40,'exact manifest row schema/index')
  k=z['index'];gp=f'{BASE}/games/games/{k:09d}.json';sp=f'{BASE}/games/stats/{k:09d}.json';need(games[gp]['sha256']==z['sha256']and stats[sp]['sha256']==z['stats_sha256']and stats[sp]['schema_type']=='native_telemetry'and stats[sp]['game_index']==k and stats[sp]['game_raw_path']==gp and stats[sp]['game_raw_sha256']==games[gp]['sha256'],'exact manifest to independently hashed game/stat identity')
  seen.add(k);rows.append(dict(index=k,game_path=gp,game_sha256=z['sha256'],stats_path=sp,stats_sha256=z['stats_sha256']))
 need(len(rows)==1999 and seen==set(range(2000))-{1938},'exact 1999 manifest indices, only fallback absent')
 gp=f'{BASE}/games/games/000001938.json';sp=f'{BASE}/games/stats/000001938.json';need(gp in games and sp in stats and stats[sp]['schema_type']=='python_fallback_telemetry'and stats[sp]['game_index']==1938 and stats[sp]['game_raw_path']==gp and stats[sp]['game_raw_sha256']==games[gp]['sha256'],'sole fallback raw game retained independently hashed');return rows

def run(root,lease,lease_sha,out):
 folder=root/D;l=read(lease,lease_sha);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 expected=dict(schema='RAM_E110_EARLY_MANIFEST_INDEPENDENT_METADATA_LEASE_V1',lease=l.get('lease'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),manifest_path=MANIFEST,manifest_sha256=MSHA,draft_sha256=DRAFT,maximum_cpu_threads=1,maximum_files=1,maximum_input_bytes=BYTES,maximum_output_bytes=1048576,metadata_only=True,actual_raw_game_body_read_authorized=False,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(l==expected and type(l['lease'])is str and l['lease'].startswith('DOT-')and lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=now()<hi and 0<(hi-lo).total_seconds()<=300 and all(type(l[k])is int for k in ('maximum_cpu_threads','maximum_files','maximum_input_bytes','maximum_output_bytes','budget_eur'))and all(l[k]is True for k in ('metadata_only','pc_off'))and all(l[k]is False for k in ('actual_raw_game_body_read_authorized','actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'typed current one-file manifest metadata-only lease')
 d=read(folder/'EARLY-GAME-MANIFEST-ALIAS-LINK-DRAFT.json',DRAFT);bp=read(folder/'E110-B5-ACTUAL.json',B5P);bi=read(folder/'E110-B5-AG07-ACTUAL.json',B5I);sp=read(folder/'B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json',STATS);si=read(folder/'E110-TELEMETRY-AG07-RETRY-ACTUAL.json',STATS_I)
 need(bi['producer_receipt_sha256']==B5P and bi['independent_exact_file_digest_equality']is True and bi['files_sha256']==bp['files_sha256']==sha(canon(bp['files']))and si['b5_independent_receipt_sha256']==B5I and si['draft_sha256']==STATS and si['all_stats_byte_sha_equal']is True and si['stats_files_sha256']==sp['files_sha256']==sha(canon(sp['files'])),'exact independent B5 game digest + telemetry proof')
 games={x['path']:x for x in bp['files']if x['path'].startswith(BASE+'/games/games/')};stats={x['path']:x for x in sp['files']if x['path'].startswith(BASE+'/games/stats/')};need(len(games)==len(stats)==2000,'exact 2000 raw/stats identities, no body read')
 f=root/MANIFEST;need(f.resolve()==f and f.is_file()and not f.is_symlink()and not out.exists()and not out.is_symlink()and out.parent.resolve()==folder,'exact manifest input and new receipt output');s=sig(f.stat());need(stat.S_ISREG(s[2])and s[3]==BYTES,'exact metadata byte cap');start=time.monotonic();fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as stream:
  need(sig(os.fstat(stream.fileno()))==s,'manifest fd identity');raw=stream.read(BYTES);need(len(raw)==BYTES and sig(os.fstat(stream.fileno()))==s,'exact bounded manifest read')
 need(sig(f.stat())==s and sha(raw)==MSHA,'manifest immutable SHA');rows=check_rows(raw,games,stats);need(rows==d['rows']and sha(canon(rows))==d['rows_sha256']and now()<hi,'exact independent manifest digest/index equality')
 y=dict(schema='AG07_EARLY_GAME_MANIFEST_INDEPENDENT_ALIAS_LINK_V1',source_run=d['source_run'],agent='AG07',status='METADATA_DIGEST_LINK_ONLY_VERIFIED',manifest_path=MANIFEST,manifest_sha256=MSHA,actual_manifest_bytes_read=BYTES,draft_sha256=DRAFT,b5_producer_receipt_sha256=B5P,b5_independent_receipt_sha256=B5I,telemetry_independent_receipt_sha256=STATS_I,coordinator_metadata_lease_sha256=lease_sha,exclusive_metadata_lease=l['lease'],verifier_sha256=sha(P(__file__).read_bytes()),manifest_rows=1999,manifest_rows_sha256=sha(canon(rows)),all_manifest_game_stats_digest_index_equal=True,absent_fallback_raw_index=1938,absent_fallback_raw_retained=True,all_2000_raw_games_retained=True,no_alias_dedupe_authorized=True,actual_raw_game_body_read=False,actual_legal_history_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start)
 b=canon(y);need(len(b)<=1048576,'output cap')
 with out.open('xb')as w:w.write(b);w.flush();os.fsync(w.fileno())
 need(out.read_bytes()==b and now()<hi,'terminal lease/readback');print(sha(b),flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--root',required=True,type=P);a.add_argument('--lease',required=True,type=P);a.add_argument('--lease-sha',required=True);a.add_argument('--out',required=True,type=P);x=a.parse_args();run(x.root.resolve(strict=True),x.lease,x.lease_sha,x.out.resolve())
