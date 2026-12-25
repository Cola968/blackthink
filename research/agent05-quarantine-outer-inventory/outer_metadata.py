#!/usr/bin/env python3
"""Read-only historical candidate metadata snapshot; never hash raw or extract archives."""
import collections,datetime,hashlib,json,pathlib,sys,zipfile,gzip,base64
R=pathlib.Path('.').resolve()
D=R/'day25-expansion/agent05-quarantine-outer-inventory'
F=R/'day25-expansion/agent05-quarantine-remaining-scopes/OTHER-SCOPES-METADATA.json'
sys.path.insert(0,str(R/'day25-expansion/agent05-differential-quarantine-prereg'))
import quarantine_common as q
def digest(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
floor=json.loads(F.read_bytes()); old={}; refs={}; records={}; counts=collections.Counter()
for s,group in floor['scopes'].items():
 for x in group['files']:
  rel=x['path']; old.setdefault(rel,[]).append(s)
  h=x.get('existing_manifest_sha256')
  if h:
   assert rel not in refs or refs[rel][0]==h
   refs[rel]=(h,'previous_metadata_floor_manifest_UNREVERIFIED')
def add(rel,scope,role,reason):
 f=R/rel; st=f.lstat();assert f.is_file()and not f.is_symlink(),rel
 h,origin=refs.get(rel,(None,None))
 records[rel]=dict(scope=scope,proposed_role=role,reason=reason,bytes=st.st_size,mtime_ns=st.st_mtime_ns,existing_sha256=h,sha_origin=origin,actual_content_sha256=None,metadata_floor_groups=sorted(old.get(rel,[])))
parts=set();partial=set();complete=set();report_counts=collections.Counter()
for d in sorted((R/'gen17-night').glob('shard-*')):
 if not d.is_dir():continue
 report=d/'REPORT.json';complete_scope=report.is_file()
 fs={f.name:f for f in d.iterdir()if f.is_file()}
 workers={n for n in fs if n.startswith('worker')and n.endswith('.jsonl')}
 if complete_scope:
  data=report.read_bytes();doc=json.loads(data);report_counts['report_dirs']+=1
  report_counts['worker_files']+=len(workers);report_counts['attempts']+=doc['games_attempted'];report_counts['complete_games']+=doc['valid_complete_games'];assert workers=={n for n in doc['files']if n.startswith('worker')and n.endswith('.jsonl')} and len(workers)==doc['workers']
  names=workers|{'jobs.json','games-complete.jsonl','REPORT.json'}
  for n in sorted(names):
   rel=str(fs[n].relative_to(R)); parts.add(rel);complete.add(rel)
   refs[rel]=(digest(data),'actual_small_REPORT_sha256')if n=='REPORT.json'else(doc['files'][n],'producer_REPORT_digest_UNREVERIFIED')
   add(rel,'GEN17_COMPLETE','SUPPORT_METADATA'if n=='REPORT.json'else'REPLAY_REQUIRED','exact report-backed manifest; report count is metadata, not legal replay')
 else:
  assert str(d.relative_to(R)) in {str(pathlib.Path(x).parent)for x in q.MISSING_PARTIAL_ARTIFACTS}
  names=workers|{'jobs.json'}|{n for n in fs if str(fs[n].relative_to(R))in q.PARTIAL_STDERR}
  for n in sorted(names):
   rel=str(fs[n].relative_to(R));parts.add(rel);partial.add(rel)
   if n.endswith('.stderr'):
    assert fs[n].stat().st_size==0;refs[rel]=(digest(b''),'known_empty_metadata_expected')
   add(rel,'GEN17_PARTIAL','SUPPORT_METADATA'if n.endswith('.stderr')else'REPLAY_REQUIRED','available-only extant worker or planned job; missing worker suffixes unknown')
required,mandatory,pinned=q.required_historical_candidates(R,parts)
assert len(complete)==4470 and len(partial)==31 and report_counts=={'report_dirs':432,'worker_files':3174,'attempts':528440,'complete_games':184819}
# Scope assignment uses path names / existing evidence only. Proposed class is NOT a reviewed content assertion.
def classify(rel):
 f=pathlib.Path(rel);n=f.name.lower();s=f.suffix.lower();l=rel.lower()
 if n.endswith(('.zip','.tgz','.tar.gz','.tar','.7z','.xz','.zst')):return 'ARCHIVES','ALIAS_PROOF_REQUIRED','archive members need exact member SHA equality or replay; no unpacking now'
 if n.endswith('.gz'):
  if n.endswith('.xor.gz'):return 'MODEL_SUPPORT','REVIEW_REQUIRED','model delta name, verify nonpath provenance'
  return 'COMPRESSED_PATH_OR_SUPPORT','REVIEW_REQUIRED','compressed evidence needs schema/alias review; no decompression now'
 if s in ('.u64','.btd','.epd') or ('key' in n and s in ('.txt','.tsv','.json')):return 'POSITION_IDENTITIES','PREFIX_PROOF_REQUIRED','identity/prefix linkage or independent position exclusion; not complete game membership'
 if 'gen17-gpu-prep/' in rel or 'restore-smoke-v1/' in rel or rel.startswith(('gen17-quality/','gen17-recovery/')):
  if n=='report.json' or 'proof' in n:return 'RECOVERY_AND_ALIASES','SUPPORT_METADATA','known report/proof; content still needs verification'
  return 'RECOVERY_AND_ALIASES','ALIAS_PROOF_REQUIRED','prove exact full path equality or replay independently'
 if any(rel.startswith('day25-expansion/'+x+'/')for x in ('agent05-fresh-source-small','agent05-v3-normal','agent05-v3-special')):
  if n.startswith('raw-')or n in ('jobs.jsonl','holdout.jsonl'):return 'E077_V3_NORMAL_E098','REPLAY_REQUIRED','raw/job/heldout path must legally replay or explicit prior receipt replay'
  if n=='frozen-source-rows.jsonl':return 'E077_V3_NORMAL_E098','PREFIX_PROOF_REQUIRED','known frozen prefix identity and full raw linkage'
  return 'E077_V3_NORMAL_E098','SUPPORT_METADATA','source receipts/contracts only; no raw path omission'
 if '/gworker' in rel or rel.startswith('day25-expansion/fresh-pilot/'):
  if n in ('raw.jsonl','jobs.jsonl','complete-games.jsonl'):return 'FRESH_PILOT_OR_LABEL_PREFIX','REPLAY_REQUIRED','original source raw and jobs'
  if n in ('input.txt','raw.tsv','matched-rows.jsonl','frozen-rows.jsonl','openings-plan.json'):return 'FRESH_PILOT_OR_LABEL_PREFIX','PREFIX_PROOF_REQUIRED','exact identity prefix and linkage required'
  return 'FRESH_PILOT_OR_LABEL_PREFIX','REVIEW_REQUIRED','inspect typed report/log and label linkage'
 if 'fresh80k/' in rel or any(z in l for z in ('devref200k','normal-20k','compare-40000','full40k','true20k-scale','teacher-strategy')):
  return 'LABEL_PREFIX','PREFIX_PROOF_REQUIRED','label identity/prefix source or metadata; independently classify before join'
 if s=='.pgn' or n.endswith(('games.tsv','moves.tsv')) or n=='openings.tsv' or ('openings' in n and s=='.jsonl') or ('worker' in n and s=='.jsonl') or n in ('games-complete.jsonl','complete-games.jsonl','jobs.jsonl','jobs.json','holdout.jsonl','raw.jsonl'):
  return 'OTHER_RAW_AND_OPENINGS','REPLAY_REQUIRED','path-bearing candidate; all legal complete paths / available opening prefixes; schema proof pending'
 if s in ('.json','.jsonl','.tsv','.txt','.csv') and any(v in n for v in ('fen','moves','positions','keys','holdout','path','openings','raw','games','sample')):
  return 'OTHER_IDENTITY_OR_HISTORY','REVIEW_REQUIRED','may carry complete histories, position identities or nonpath metadata; cannot assume classification'
 return 'OTHER_METADATA_CANDIDATES','REVIEW_REQUIRED','unresolved typed file classification required'
for rel in sorted(required-parts):add(rel,*classify(rel))
# Additional discovery beyond original floor and current dynamic mandatory list, no raw contents.
for d in sorted(R.iterdir()):
 if not d.is_dir() or not d.name.startswith(('blackthink','gen17','kaggle','bt-feature','compute-coord','day25')):continue
 for f in d.rglob('*'):
  if not f.is_file():continue
  rel=str(f.relative_to(R));n=f.name.lower();s=f.suffix.lower()
  if rel in records or rel.startswith(str(D.relative_to(R))+'/') or rel.startswith('day25-expansion/agent05-quarantine-remaining-scopes/') or rel.startswith('day25-expansion/agent05-differential-quarantine-prereg/'):continue
  if rel.startswith('gen17-night/shard-'):
   if n in ('retained.jsonl','excluded.jsonl'):add(rel,'GEN17_SAMPLE_IDENTITIES','PREFIX_PROOF_REQUIRED','sampled position identities; verify actual exclusion source, not full history')
   continue
  if s in ('.zip','.gz','.tgz','.tar','.7z','.xz','.zst','.btd','.epd','.pgn','.u64') or (s in ('.json','.jsonl','.tsv','.txt','.csv') and any(v in n for v in ('fen','moves','positions','keys','holdout','path','openings','raw','games','sample'))):add(rel,*classify(rel))
for f in R.glob('*.zip'):
 if f.name.startswith(('GEN17','blackthink-')):add(f.name,*classify(f.name))
# Zip central directory metadata only: archive member names, uncompressed size and CRC, no bytes extracted.
zip_meta={}; archive_fail={}
for rel in sorted(records):
 if rel.lower().endswith('.zip'):
  try:
   with zipfile.ZipFile(R/rel) as z:
    infos=z.infolist()
    path_members=[(i.filename,i.file_size,i.CRC) for i in infos if not i.is_dir()and (pathlib.PurePosixPath(i.filename).suffix.lower()in('.pgn','.epd','.jsonl','.tsv','.u64','.btd','.zip','.gz')or any(x in i.filename.lower()for x in ('games','openings','worker','moves','holdout','paths','positions','jobs')))]
    zip_meta[rel]=dict(entries=len(infos),candidate_member_count=len(path_members),candidate_member_metadata_sha256=digest(canon(path_members)),candidate_members=path_members)
  except (OSError,ValueError,zipfile.BadZipFile) as e:archive_fail[rel]=type(e).__name__
groups={}
for rel,x in records.items():
 k=x['scope'];g=groups.setdefault(k,dict(count=0,bytes=0,existing_pin_count=0,roles={}))
 g['count']+=1;g['bytes']+=x['bytes'];g['existing_pin_count']+=x['existing_sha256']is not None
 role=x['proposed_role'];g['roles'][role]=g['roles'].get(role,0)+1
out=dict(schema='AG05_QUARANTINE_OUTER_METADATA_DRAFT_V2',source_run=q.RUN,status='BLOCK_METADATA_ONLY_UNREVIEWED',metadata_floor_sha256=digest(F.read_bytes()),required_candidate_paths_sha256=digest(canon(sorted(required))),required_candidate_paths=len(required),mandatory_paths=len(mandatory),prior_floor_paths=len(old),partition_refs=len(parts),report_complete_refs=len(complete),partial_refs=len(partial),report_metadata_counts=dict(report_counts),candidate_path_count=len(records),candidate_bytes=sum(x['bytes']for x in records.values()),existing_pin_count=sum(x['existing_sha256']is not None for x in records.values()),actual_raw_sha_reverified=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,unknown_historical_gaps_retained=floor['known_unknown_historical_gaps'],partial_missing_report_and_complete_paths=q.MISSING_PARTIAL_ARTIFACTS,groups=groups,zip_central_directory_metadata=zip_meta,zip_metadata_failures=archive_fail,paths=records)
raw=canon(out);comp=gzip.compress(raw,mtime=0)
(D/'OUTER-METADATA-DRAFT.json').write_bytes(raw)
(D/'OUTER-METADATA-DRAFT.json.gz.b64').write_bytes(base64.b64encode(comp)+b'\n')
print(json.dumps({k:v for k,v in out.items()if k not in ('paths','zip_central_directory_metadata')},indent=2))
print('artifact sha json',digest(raw),'gzip',digest(comp),'bytes',len(raw),len(comp))
