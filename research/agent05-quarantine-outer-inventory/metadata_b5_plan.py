import json,pathlib,hashlib,collections,re,stat
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-HASH-COMPOSITION-INDEPENDENT.json').read_bytes();assert sha(raw)=='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5';old=json.loads(raw);known={x['path']for x in old['files']}
b4=(D/'HASH-B4-PLAN.json').read_bytes();assert sha(b4)=='b0188f2a22ba75f1d5ed229048f09cd73b03f37c725931e676a897aa89e92b4a';known|={z['path']for z in json.loads(b4)['files']}
base='bt-feature-audit/dot-40k-candidate-01';hardware='bt-feature-audit/dot-hardware-bench'
def ref(k):
 f=R/k;data=f.read_bytes();assert len(data)<2**20
 return dict(path=k,sha256=sha(data),bytes=len(data))
sumfile=R/base/'SHA256SUMS';checks={}
for line in sumfile.read_text().splitlines():
 h,n=line.split(None,1);n=n.strip()
 if n.startswith('./games/games/')and n.endswith('.json'):checks[base+'/'+n[2:]]=h
assert len(checks)==2000
selection=json.loads((R/base/'selection.json').read_bytes());prior=selection['protected_sources_sha256']
for k,h in prior.items():
 if k.startswith('dot-hardware-bench/bench-selfplay-')and '/games/' in k and k.endswith('.json'):checks['bt-feature-audit/'+k]=h
assert len(checks)==2096
dirs=[(base+'/games',2000,2026122507,'candidate-source')]+[(f'{hardware}/bench-selfplay-{w}-{i}',48,26231201+i,'hardware-benchmark')for w in (1,2,4,8)for i in range(2)]
files=[];scopes=[];companions=[];seen=set()
for directory,n,seed,kind in dirs:
 d=R/directory;rawdir=d/'games';names={f.name for f in rawdir.iterdir()if f.is_file()};assert names=={f'{i:09d}.json'for i in range(n)},(directory,len(names))
 cfg=json.loads((d/'config.json').read_bytes());assert cfg['seed']==seed and cfg['max_plies']==300
 src=[ref('kaggle-pilot-source/tools/nnue_data.py'),ref('kaggle-pilot-source/tools/nnue_datagen_native.py'),ref(base+'/prepare.py'if kind=='candidate-source'else hardware+'/run.py'),ref(directory+'/config.json'),ref(directory+'/native.json')]
 if kind=='candidate-source':src.append(ref(base+'/SHA256SUMS'));src.append(ref(base+'/selection.json'))
 else:src.append(ref(base+'/selection.json'))
 stats={f.name:f for f in (d/'stats').glob('*.json')};assert set(stats)==names
 companions.append(dict(directory=directory+'/stats',count=len(stats),bytes=sum(f.stat().st_size for f in stats.values()),classification='companion per-game telemetry only, producer code says stats fields; not part of B5 legal-history payload, separate schema proof required if used'))
 scopes.append(dict(directory=directory,raw_directory=directory+'/games',raw_count=n,seed=seed,kind=kind,static_source_evidence=src,source_schema='nnue_datagen_native writes per-game record moves/samples/result; validate_game in nnue_data replays moves; actual per-file legal replay pending'))
 for name in sorted(names):
  f=rawdir/name;k=str(f.relative_to(R));st=f.lstat();assert k not in known and k not in seen and f.resolve()==f and stat.S_ISREG(st.st_mode)
  seen.add(k);h=checks.get(k)
  files.append(dict(path=k,bytes=st.st_size,mtime_ns=st.st_mtime_ns,dev=st.st_dev,inode=st.st_ino,mode=st.st_mode,ctime_ns=st.st_ctime_ns,expected_sha256=h,sha_origin='existing candidate SHA256SUMS'if kind=='candidate-source'else('existing selection protected_sources_sha256'if h else None),proposed_role='REPLAY_REQUIRED',scope_directory=directory))
files.sort(key=lambda x:x['path']);assert len(files)==2384 and sum(x['expected_sha256']is not None for x in files)==2096
further=[]
for name in ('candidates.jsonl','uniform40k-candidate.jsonl','selection.json','REPORT.json','FINAL-AUDIT.json'):
 f=R/base/name
 if str(f.relative_to(R))not in known:
  further.append(dict(path=str(f.relative_to(R)),bytes=f.stat().st_size,reason='explicit sampled identity/selection/support not whole-game raw, separate path-link proof required'))
for f in sorted((R/base).glob('labels-*.tsv')):
 if str(f.relative_to(R))not in known:further.append(dict(path=str(f.relative_to(R)),bytes=f.stat().st_size,reason='label telemetry prefix linkage, not raw game record'))
p=dict(schema='AG05_QUARANTINE_HASH_BATCH_PLAN_V1',source_run=old['source_run'],status='DRAFT_ROOT_LEASE_REQUIRED',batch_id='E104_HASH_B5_EARLY_NUMERIC_RAW_GAMES',original_8869_composition_sha256=sha(raw),original_8869_files_sha256=old['files_sha256'],b4_plan_sha256=sha(b4),scope='exact numbered per-game raw JSON under nine code-proven native selfplay game directories, no dedup or inferred legality',scopes=scopes,companion_stats_not_b5_raw=companions,further_known_linkage_candidates=further,files=files,file_count=len(files),bytes=sum(x['bytes']for x in files),previous_pin_count=2096,ordered_path_list_sha256=sha(canon([x['path']for x in files])),actual_content_hashes_computed=False,actual_legal_paths_replayed=False,archive_members_decompressed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,all_prior_coverage_complete=False)
(D/'HASH-B5-PLAN.json').write_bytes(canon(p));print(sha(canon(p)),len(canon(p)),p['file_count'],p['bytes'],p['ordered_path_list_sha256'],len(further),sum(x['bytes']for x in further))

