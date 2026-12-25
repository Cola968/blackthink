"""Metadata-only omission inventory, NOT legal replay or full scope approval."""
import collections,hashlib,json,pathlib,datetime
R=pathlib.Path('.').resolve();D=R/'day25-expansion/agent05-quarantine-remaining-scopes';refs={};evidence={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest(rel,key=None,folder=None):
 p=R/rel;q=json.loads(p.read_bytes());evidence[rel]=sha(p)
 if key:
  vals=q
  for k in key.split('.'):vals=vals[k]
  for n,h in vals.items():refs[(folder+'/'+n)if folder else n]=h
 return q
r2=manifest('day25-expansion/agent05-source-driver/R2-REFREEZE-PROOF.json','proof.refs');unknown=r2['proof']['missing']
for scope,folder,receipt in [('normal','agent05-v3-normal','AG07-NORMAL-SOURCE-RECEIPT.json'),('special','agent05-v3-special','AG07-SPECIAL-SOURCE-RECEIPT.json')]:
 rel='day25-expansion/agent05-v3/'+receipt;q=manifest(rel,'source_artifact_hashes','day25-expansion/'+folder);refs['day25-expansion/'+folder+'/PRESELECTION-SUPPLY.json']=q['supply_sha256']
for name,folder,key in [('AG07-20K-LABEL-RECEIPT.json','agent05-v3-normal-20k','label_artifact_hashes'),('AG07-DEVREF200K-RECEIPT.json','agent05-v3-normal-devref200k','devref_artifact_hashes'),('AG07-TEACHER40-RECEIPT.json','agent05-v3-compare-40000','comparison_artifact_hashes'),('AG07-FULL40K-RECEIPT.json','agent05-v3-full40k','full40k_artifact_hashes')]:manifest('day25-expansion/agent05-v3/'+name,key,'day25-expansion/'+folder)
scopes=collections.defaultdict(dict)
def add(scope,p,why):
 if not p.is_file():return
 rel=str(p.relative_to(R));scopes[scope][rel]=dict(path=rel,bytes=p.stat().st_size,existing_manifest_sha256=refs.get(rel),sha_actual_reverified=False,classification=why)
def tree(scope,d,pattern,why):
 if d.exists():
  for p in d.rglob(pattern):add(scope,p,why)
# Exclusion raw aliases: no identity assumed from same name/size.
for prefix in ('gen17-night/restore-smoke-v1','gen17-gpu-prep','gen17-quality','gen17-recovery'):
 d=R/prefix
 for pat in ('worker*.jsonl','pilot-worker*.jsonl','*games-complete.jsonl','jobs.json','REPORT.json','*proof.json','*.zip'):
  tree('ALIAS_AND_RECOVERY_'+prefix.replace('/','_'),d,pat,'alias candidate or independent raw; exact SHA + alias/provenance required')
for n in ('equalgame-parity-control.jsonl','equalgame-parity-paths.json','scout-parity-raw.jsonl','realized-parity-receipt.json','teacher-compare-games.json','teacher-compare-tech-keys.txt'):
 add('GEN17_TECH_AND_TEACHER',(R/'gen17-night'/n),'technical game histories/sampled identity; replay or classify exact')
tree('GEN17_TECH_AND_TEACHER',R/'gen17-night/static-tech-fresh-20261225','*','technical full paths, digests and evidence; classify')
for d in ('agent05-fresh-source-small','agent05-v3-normal','agent05-v3-special'):
 for p in (R/'day25-expansion'/d).iterdir():
  if p.is_file():add('V3_AND_E077_FULL_SOURCE_'+d,p,'full raw attempts/jobs/holdout/source reports; existing pinned replay not global coverage')
for p in (R/'day25-expansion/fresh-pilot').glob('gworker*/*'):add('FRESH_PILOT_ORIGINAL_RAW',p,'raw worker complete/rejected/censored and exact inputs/receipts')
for n in ('JOBS.jsonl','COMPLETE-GAMES.jsonl','DATA-REPORT.json','FRESH-CONTRACT.json','FROZEN-ROWS.jsonl','MATCHED-ROWS.jsonl','OPENINGS-PLAN.json'):
 add('FRESH_PILOT_ORIGINAL_RAW',R/'day25-expansion/fresh-pilot'/n,'original source/label identity proof')
for prefix in ('day25-expansion/fresh80k','day25-expansion/fresh-pilot/dev-reference'):
 for pat in ('INPUT.txt','RAW.tsv','RECEIPT.json','*ROWS.jsonl','*CONTRACT.json','*GATE.json'):
  tree('LABEL_PREFIX_'+prefix.replace('/','_'),R/prefix,pat,'label-only or prefix evidence; verify original full-game linkage, never count as complete source')
for base in ('day25-expansion','compute-coordinator-20261225','bt-feature-audit','gen17-night'):
 d=R/base
 for pat in ('*.pgn','*games.tsv','*moves.tsv','openings.tsv','*openings*.jsonl','*openings*plan.json','*OPENINGS-PLAN.json'):
  for p in d.rglob(pat):
   if base=='gen17-night'and p.relative_to(d).parts[0].startswith('shard-'):continue
   add('PGN_TSV_FROZEN_OPENINGS',p,'full legal match path/paired moves/known heldout openings, nonstandard initial incl all plies')
for rel,h in refs.items():
 p=R/rel
 if p.exists() and ('raw/'in rel or rel.endswith('.u64')or 'technical' in rel.lower()or 'holdout' in rel.lower()):add('PINNED_R2_AND_PROTECTED_AVAILABLE',p,'existing independently pinned identity; distinguish sampled membership from complete path replay')
# Unclassified likely raw candidates outside named scopes; inspect metadata only, do not omit.
covered={x for s in scopes.values()for x in s}
for root in R.iterdir():
 if not root.is_dir()or root.name.startswith('.')or root==D:continue
 for p in root.rglob('*'):
  if not p.is_file():continue
  rel=str(p.relative_to(R));n=p.name.lower()
  if rel in covered or rel.startswith('gen17-night/shard-')or rel.startswith(str(D.relative_to(R))+'/'):continue
  if n=='raw.jsonl'or n.startswith('gworker')or (p.suffix.lower()in('.pgn','.epd'))or ('game' in n and p.suffix in('.jsonl','.tsv','.json'))or('worker' in n and p.suffix=='.jsonl')or n in ('jobs.jsonl','jobs.json','holdout.jsonl','complete-games.jsonl'):
   add('UNCLASSIFIED_CANDIDATES_REVIEW_REQUIRED',p,'metadata candidate, classify by content/schema under separate reviewed inventory; no eligibility claim')
out=dict(schema='AG05_QUARANTINE_OTHER_SCOPE_METADATA_ONLY_V1',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),full_scope_complete=False,all_prior_coverage_complete=False,actual_raw_paths_replayed=0,actual_raw_hashes_reverified=False,gen17_main_scope_excluded='AG04 separately scoped 432 root shard dirs; not global',existing_manifest_evidence=evidence,known_unknown_historical_gaps=unknown,scopes={k:dict(count=len(v),bytes=sum(x['bytes']for x in v.values()),files=[v[x]for x in sorted(v)])for k,v in sorted(scopes.items())},union_distinct_paths=len({x for s in scopes.values()for x in s}),status='BLOCK_ALL_SCOPE_INDEPENDENT_INVENTORY_AND_JOIN_NOT_COMPLETE')
(D/'OTHER-SCOPES-METADATA.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print({k:(v['count'],v['bytes'])for k,v in out['scopes'].items()},out['union_distinct_paths'])
