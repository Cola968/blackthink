import json,pathlib,hashlib,collections,math
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'HASH-B5-PLAN.json').read_bytes();assert sha(raw)=='1bc897f02f3bb30b1c16445794a1636288f2e6875cce1c94f04be2053f41d8fe';p=json.loads(raw)
pr=(D/'E110-B5-ACTUAL.json').read_bytes();assert sha(pr)=='1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10';b=json.loads(pr);assert b['schema']=='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1'and b['file_count']==2384 and b['actual_legal_paths_replayed']is False and b['files_sha256']==sha(canon(b['files']));game={z['path']:z for z in b['files']}
base='bt-feature-audit/dot-40k-candidate-01';sf=R/base/'SHA256SUMS';checks={}
for line in sf.read_text().splitlines():
 h,n=line.split(None,1);n=n.strip()
 if n.startswith('./games/stats/')and n.endswith('.json'):checks[base+'/'+n[2:]]=h
assert len(checks)==2000
native={'game_seconds','generator','how','index','native_over','nodes_are_real','nodes_fast','nodes_sampled','plies','samples','searches_fast','searches_sampled','seconds_fast','seconds_sampled'};fallback={'game_seconds','generator','how','index','plies','samples'};allowed_termination={'checkmate','threefold-next','insufficient','50claim','stalemate','ply-limit'}
rows=[];counts=collections.Counter();fallback_paths=[]
for scope in p['scopes']:
 d=R/scope['directory'];stats=d/'stats';names={f.name for f in stats.glob('*.json')};assert names=={str(i).zfill(9)+'.json'for i in range(scope['raw_count'])}
 for name in sorted(names):
  f=stats/name;k=str(f.relative_to(R));g=str((d/'games'/name).relative_to(R));assert g in game
  a=f.stat();v=f.read_bytes();s=json.loads(v);assert f.stat().st_size==a.st_size==len(v)and f.stat().st_mtime_ns==a.st_mtime_ns and (s.keys()==native or s.keys()==fallback)
  assert type(s['index'])is int and s['index']==int(f.stem) and type(s['plies'])is int and 0<=s['plies']<=300 and type(s['samples'])is int and s['samples']>=0 and type(s['game_seconds'])is float and math.isfinite(s['game_seconds'])and s['game_seconds']>=0
  if s.keys()==native:
   assert s['generator']=='native' and s['how']=='native'and s['native_over']in allowed_termination and s['nodes_are_real']is True and all(type(s[x])is int and s[x]>=0 for x in ('nodes_fast','nodes_sampled','searches_fast','searches_sampled'))and all(type(s[x])is float and math.isfinite(s[x])and s[x]>=0 for x in ('seconds_fast','seconds_sampled'))
   counts['native']+=1
  else:
   assert s['generator']=='python'and s['how']=='python-fallback (native tool did not return the game)'
   counts['python_fallback']+=1;fallback_paths.append(g)
  h=sha(v);assert k not in checks or checks[k]==h
  rows.append(dict(path=k,sha256=h,bytes=len(v),game_raw_path=g,game_raw_sha256=game[g]['sha256'],game_raw_bytes=game[g]['bytes'],game_index=s['index'],schema_type='native_telemetry'if s.keys()==native else'python_fallback_telemetry',existing_checksum_match=k in checks,proposed_role='SUPPORT_METADATA'))
assert len(rows)==2384 and sum(x['bytes']for x in rows)==657525 and counts=={'native':2383,'python_fallback':1}and sum(x['existing_checksum_match']for x in rows)==2000
out=dict(schema='AG05_B5_COMPANION_TELEMETRY_SUPPORT_DRAFT_V1',source_run=p['source_run'],status='ACTUAL_SMALL_TELEMETRY_METADATA_VERIFIED_AG07_ROLE_REVIEW_PENDING',b5_plan_sha256=sha(raw),b5_producer_receipt_sha256=sha(pr),b5_files_sha256=b['files_sha256'],stats_files=2384,stats_bytes=657525,existing_checksums_matched=2000,new_metadata_digests=384,telemetry_schema_counts=dict(counts),fallback_raw_game_paths=fallback_paths,all_stats_exact_game_index_path_link=True,no_raw_move_fen_pgn_or_history_fields=True,all_raw_game_paths_retained_in_b5=True,actual_legal_history_replayed=False,global_historical_clearance=False,all_prior_coverage_complete=False,independent_stats_role_review_pending=True,files=rows,files_sha256=sha(canon(rows)))
(D/'B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),out['files_sha256'],fallback_paths)

