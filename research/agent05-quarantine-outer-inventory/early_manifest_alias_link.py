import json,pathlib,hashlib,collections
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-HASH-COMPOSITION-INDEPENDENT.json').read_bytes();assert sha(raw)=='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5';old=json.loads(raw);base='bt-feature-audit/dot-40k-candidate-01'
p=R/base/'games-manifest.jsonl';v=p.read_bytes();ref=next(z for z in old['files']if z['path']==str(p.relative_to(R)));assert sha(v)==ref['sha256']and len(v)==ref['bytes']
bp=(D/'E110-B5-ACTUAL.json').read_bytes();bi=(D/'E110-B5-AG07-ACTUAL.json').read_bytes();assert sha(bp)=='1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10' and sha(bi)=='339cd764d45a6f1efc14f1acd73756c7b981cda80e9c2e4331eeca86134c0ac2'
b=json.loads(bp);i=json.loads(bi);assert i['producer_receipt_sha256']==sha(bp)and i['independent_exact_file_digest_equality']is True and i['files_sha256']==b['files_sha256']
st=(D/'B5-COMPANION-TELEMETRY-SUPPORT-DRAFT.json').read_bytes();assert sha(st)=='5069fd7a023e522efb38b0d49d8484be3e78e7703b7fe0b813b8d1306205d96f';s=json.loads(st)
games={z['path']:z for z in b['files']if z['path'].startswith(base+'/games/games/')};stats={z['path']:z for z in s['files']if z['path'].startswith(base+'/games/stats/')};assert len(games)==len(stats)==2000
rows=[]
for line in v.splitlines():
 z=json.loads(line);assert set(z)=={'index','sha256','stats_sha256','result','termination'} and type(z['index'])is int and 0<=z['index']<2000
 gp=f"{base}/games/games/{z['index']:09d}.json";sp=f"{base}/games/stats/{z['index']:09d}.json"
 assert z['sha256']==games[gp]['sha256'] and z['stats_sha256']==stats[sp]['sha256'] and stats[sp]['schema_type']=='native_telemetry' and stats[sp]['game_raw_sha256']==z['sha256']
 rows.append(dict(index=z['index'],game_path=gp,game_sha256=z['sha256'],stats_path=sp,stats_sha256=z['stats_sha256']))
assert len(rows)==1999 and len({z['index']for z in rows})==1999 and {z['index']for z in rows}==set(range(2000))-{1938}
out=dict(schema='AG05_EARLY_GAME_MANIFEST_ALIAS_LINK_DRAFT_V1',source_run=old['source_run'],status='ACTUAL_DIGEST_INDEX_LINK_EQUALITY_AG07_REVIEW_PENDING',manifest_path=ref['path'],manifest_sha256=ref['sha256'],manifest_bytes=ref['bytes'],b5_producer_receipt_sha256=sha(bp),b5_independent_receipt_sha256=sha(bi),stats_support_draft_sha256=sha(st),exact_manifest_rows=1999,all_manifest_game_stats_digest_index_equal=True,unlisted_fallback_raw_index=1938,unlisted_fallback_raw_path=f'{base}/games/games/000001938.json',unlisted_fallback_retained_in_b5=True,all_2000_actual_raw_games_retained=True,no_alias_dedupe_authorized=True,actual_legal_history_replayed=False,global_historical_clearance=False,all_prior_coverage_complete=False,independent_role_review_pending=True,rows=rows,rows_sha256=sha(canon(rows)))
(D/'EARLY-GAME-MANIFEST-ALIAS-LINK-DRAFT.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),out['rows_sha256'])

