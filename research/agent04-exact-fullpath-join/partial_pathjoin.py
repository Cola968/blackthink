#!/usr/bin/env python3
"""Distinct GEN17 reportless available-raw/known-opening join; no REPORT fabrication.
Preserves original 432-report gate in pathjoin_stream.py unchanged.
No actual replay unless new independent scope review and exclusive root lease.
"""
import argparse,collections,datetime,os,pathlib,re,resource,time
import pathjoin_stream as base
P=pathlib.Path
need=base.need
PARTIAL_SCOPE='gen17-night/reportless-3-available-raw'
PARTIAL_SCHEMA='AG04_GEN17_PARTIAL_WHOLEPATH_SCOPE_V1'
PARTIAL_DIRS={
 'gen17-night/shard-244535600-2400-40000':(244535600,244538000),
 'gen17-night/shard-244540400-2400-40000':(244540400,244542800),
 'gen17-night/shard-244705280-2400-40000':(244705280,244707680),
}
WORKERS={f'worker{i}.jsonl'for i in range(8)}
STDERR=re.compile(r'worker\d+\.stderr\Z')
KNOWN_STDERR={f'gen17-night/shard-244535600-2400-40000/worker{i}.stderr'for i in (0,2,4,6)}
ORIGINAL_STREAM_SHA='3e35ff2cb1298e510567f07c276cc681d9ade17a184e36d42c6779174d419031'
NATIVE_CPP_SHA='ac70f2327d4f8f7e9ba451809ce897f393270ea1c2577beba3cd562af03ee190'
def partial_inventory(root,m,production):
 keys={'schema','scope','shards','files','nonpath_files','planned_attempts_are_not_actual_attempts','unknown_historical_gaps_retained','global_historical_clearance'}
 need(set(m)==keys and m['schema']==PARTIAL_SCHEMA and m['scope']==PARTIAL_SCOPE and m['planned_attempts_are_not_actual_attempts']is True and m['unknown_historical_gaps_retained']is True and m['global_historical_clearance']is False,'partial manifest exact available-only scope')
 refs=base.maprefs(m['files']);nonpath=base.maprefs(m['nonpath_files'])
 need(not(refs.keys()&nonpath.keys()),'partial nonpath/raw overlap')
 # Check safe regular root-relative paths BEFORE listing their parent directories.
 for x in list(refs.values())+list(nonpath.values()):
  p=base.rel(root,x['path']);need(p.stat().st_size==x['bytes'],'partial file size mismatch')
 shards=m['shards'];need(type(shards)is list and shards,'partial shard list')
 used=set();used_nonpath=set();ranges=[];bydir={}
 for q in shards:
  need(type(q)is dict and set(q)=={'directory','seed_start','seed_end_exclusive','planned_jobs','worker_names','missing_report','missing_games_complete'}and q['missing_report']is True and q['missing_games_complete']is True,'partial shard schema/absent metadata')
  d=q['directory'];lo=q['seed_start'];hi=q['seed_end_exclusive'];n=q['planned_jobs'];workers=q['worker_names']
  need(type(d)is str and d.startswith('gen17-night/shard-')and P(d).parent.as_posix()=='gen17-night'and d not in bydir,'partial shard path identity')
  need(base.intv(lo)and base.intv(hi)and base.intv(n)and 0<=lo<hi and hi-lo==n and 0<n<=base.MAX_OLD_SHARD,'partial planned seed range/cap')
  need(type(workers)is list and workers==sorted(set(workers))and all(base.WORKER.fullmatch(w)for w in workers)and len(workers)>0,'partial extant worker names')
  if production:need(d in PARTIAL_DIRS and (lo,hi)==PARTIAL_DIRS[d]and n==2400 and set(workers)==WORKERS,'actual fixed partial shard/range')
  dd=root/d;need(dd.is_dir()and not dd.is_symlink(),'partial dir missing/symlink')
  actual={p.name for p in dd.iterdir()}
  need(all(p.is_file()and not p.is_symlink()for p in dd.iterdir()),'partial unexpected nonregular artifact')
  std={p.name for p in dd.iterdir()if STDERR.fullmatch(p.name)}
  need(actual==set(workers)|{'jobs.json'}|std,'partial unexpected/missing artifact: REPORT/complete or unclassified file blocks')
  expected_paths={str(P(d)/x)for x in set(workers)|{'jobs.json'}}
  expected_nonpath={str(P(d)/x)for x in std}
  need(expected_paths<=refs.keys()and expected_nonpath<=nonpath.keys(),'partial omitted raw/nonpath reference')
  if production:
   need(all(p in KNOWN_STDERR and nonpath[p]['bytes']==0 for p in expected_nonpath),'actual partial stderr classification drift')
  used.update(expected_paths);used_nonpath.update(expected_nonpath)
  # This is metadata-only at preflight. All pinned job opening paths will be replayed under the native lease.
  jobs=base.decode(base.small(root,refs[str(P(d)/'jobs.json')]))
  need(type(jobs)is list and len(jobs)==n,'partial exact planned job count')
  seen=set();lengths=collections.Counter()
  for row in jobs:
   need(type(row)is list and len(row)==2,'partial job schema') 
   i,ms=row;ms=base.moves(ms)
   need(base.intv(i)and lo<=i<hi and i not in seen and len(ms)in (11,12),'partial job seed/prefix length')
   seen.add(i);lengths[len(ms)]+=1
  need(seen==set(range(lo,hi)),'partial planned job seed completeness')
  if production:need(lengths=={11:1200,12:1200},'actual partial planned opening balance')
  ranges.append((lo,hi,d));bydir[d]=q
 need(used==refs.keys()and used_nonpath==nonpath.keys(),'partial unmatched extra manifest refs')
 ranges.sort();need(all(a[1]<=b[0]for a,b in zip(ranges,ranges[1:])),'partial planned seed overlap')
 if production:need(set(bydir)==set(PARTIAL_DIRS)and len(refs)==27 and set(nonpath)==KNOWN_STDERR,'actual exact three partial refs/nonpath')
 return refs,nonpath,bydir,ranges
def classify_aliases(root,refs):
 """No row deduplication: record same byte hash/size and hardlink groups, never skip paths."""
 by_bytes=collections.defaultdict(list);by_inode=collections.defaultdict(list)
 for p,x in refs.items():
  st=base.rel(root,p).stat()
  by_bytes[(x['sha256'],x['bytes'])].append(p);by_inode[(st.st_dev,st.st_ino)].append(p)
 hard=[]
 for ps in by_inode.values():
  if len(ps)>1:
   need(len({(refs[p]['sha256'],refs[p]['bytes'])for p in ps})==1,'same inode conflicting refs')
   hard.append(sorted(ps))
 return dict(same_frozen_sha_size_alias_groups=sorted(sorted(v)for v in by_bytes.values()if len(v)>1),same_inode_alias_groups=sorted(hard),alias_dedupe_authorized=False,partial_path_aliases_no_dedupe=True)
def partition_metadata(root,complete,partial,cseed,cnum,production):
 """Exact complete+partial metadata partition; no old raw worker replay here."""
 pr,pn,dirs,pranges=partial_inventory(root,partial,production)
 need(complete['schema']=='AG04_GEN17_WHOLEPATH_SCOPE_V1'and complete['scope']=='gen17-night/shard-*'and complete['historical_clearance']is False,'unchanged complete-report scope contract required')
 cr=base.maprefs(complete['files']);reports=sorted(p for p in cr if P(p).name=='REPORT.json')
 actual_reports=sorted(str(p.relative_to(root))for p in (root/'gen17-night').glob('shard-*/REPORT.json'))
 need(reports==actual_reports and bool(reports),'report-complete inventory mismatch')
 counts=complete['counts'];need(set(counts)=={'shards','worker_files','attempts','complete'}and all(base.intv(v)and v>=0 for v in counts.values()),'report-complete counts schema')
 if production:need(tuple(counts[k]for k in ('shards','worker_files','attempts','complete'))==base.NATIVE_SCOPE,'unchanged 432 complete-report counts required')
 need(not(cr.keys()&(pr.keys()|pn.keys())),'complete/partial exact relative path overlap')
 used=set();ranges=[];workers=attempts=completed=0
 for rp in reports:
  q=base.decode(base.small(root,cr[rp]));used.add(rp);d=P(rp).parent
  need(type(q.get('seeds'))is list and len(q['seeds'])==2,'complete report seed pair')
  lo,hi=q['seeds'];need(base.intv(lo)and base.intv(hi)and 0<=lo<=hi and base.intv(q['games_attempted'])and hi-lo+1==q['games_attempted'] and 0<hi-lo+1<=base.MAX_OLD_SHARD and base.intv(q['valid_complete_games'])and 0<=q['valid_complete_games']<=hi-lo+1,'complete report seed/count/cap')
  ranges.append((lo,hi+1,d.as_posix()))
  cfg=q['config'];need(type(cfg)is list and cfg.count('--max-plies')==1 and 0<int(cfg[cfg.index('--max-plies')+1])<=300,'complete report cap')
  fs=q['files'];need(type(fs)is dict and all(type(k)is str and type(v)is str and base.HEX.fullmatch(v)for k,v in fs.items()),'complete report digest schema')
  names={name for name in fs if base.WORKER.fullmatch(name)}
  need(names=={p.name for p in (root/d).glob('worker*.jsonl')} and base.intv(q['workers'])and len(names)==q['workers']and bool(names),'complete report exact workers')
  for name in names|{'jobs.json','games-complete.jsonl'}:
   p=str(d/name);need(p in cr and name in fs and cr[p]['sha256']==fs[name]and base.rel(root,p).stat().st_size==cr[p]['bytes'],'complete report/raw reference '+p)
   used.add(p)
  workers+=len(names);attempts+=q['games_attempted'];completed+=q['valid_complete_games']
 need(used==cr.keys()and dict(shards=len(reports),worker_files=workers,attempts=attempts,complete=completed)==counts,'complete report exact metadata coverage')
 allranges=sorted(ranges+pranges);need(all(a[1]<=b[0]for a,b in zip(allranges,allranges[1:]))and all(not(a<cseed+cnum and b>cseed)for a,b,_ in allranges),'planned scope seed overlap or candidate overlap')
 # Include planned jobs even when no worker/report exists, so additional reportless or jobs-only history blocks.
 actual={str(p.relative_to(root))for d in (root/'gen17-night').glob('shard-*')if d.is_dir()for p in d.iterdir()if p.name in ('jobs.json','REPORT.json','games-complete.jsonl')or p.name.startswith('worker')and p.name.endswith('.jsonl')}
 need(actual==cr.keys()|pr.keys(),'complete+partial partition unclassified raw/report/jobs path')
 alias=classify_aliases(root,{**cr,**pr,**pn})
 return dict(complete_report_files=len(cr),partial_path_files=len(pr),partial_nonpath_files=len(pn),complete_report_counts=counts,partial_planned_jobs=sum(q['planned_jobs']for q in dirs.values()),all_gen17_relative_path_partition_metadata_valid=True,full_complete_report_replay=False,alias_classification=alias)
def replay_job_openings(root,x,jobs,native,cseed,cnum):
 native.begin();ids=[];lens=[];plies=scope=0
 # jobs was decoded from exact pinned bytes in actual file order, not regenerated.
 for i,ms in jobs:
  ids.append(i);lens.append(len(ms));plies+=len(ms);scope+=max(0,len(ms)-9);native.old(ms)
 native.end(x,'planned_job_opening',ids,lens,len(jobs),plies,scope,cseed,cnum)
def replay_partial(root,m,native,cseed,cnum,production):
 refs,nonpath,dirs,ranges=partial_inventory(root,m,production);byshard=[]
 for d in sorted(dirs):
  q=dirs[d];jobs_x=refs[str(P(d)/'jobs.json')]
  rawjobs=base.decode(base.small(root,jobs_x));jobs={};ordered=[]
  for i,ms in rawjobs:
   need(i not in jobs and q['seed_start']<=i<q['seed_end_exclusive'],'partial job duplicate/out-of-range')
   ms=base.moves(ms);jobs[i]=ms;ordered.append((i,ms))
  need(len(jobs)==q['planned_jobs'],'partial job count')
  replay_job_openings(root,jobs_x,ordered,native,cseed,cnum)
  job_ledger=native.ledgers[-1];worker_plies=worker_scope_plies=0
  seen=set();termination_counts=collections.Counter()
  def accept(i,ms,g):
   need(i in jobs and i not in seen and ms[:len(jobs[i])]==jobs[i],'partial worker out-of-range/duplicate seed/job opening mismatch')
   seen.add(i);termination_counts[g['over']]+=1
  actual_rows=0
  for name in q['worker_names']:
   x=refs[str(P(d)/name)]
   actual_rows+=base.stream_history(root,x,native,'worker',accept,cseed,cnum)
   native.ledgers[-1]['kind']='partial_worker_available_raw'
   worker_plies+=native.ledgers[-1]['plies'];worker_scope_plies+=native.ledgers[-1]['scope_path_plies']
  need(actual_rows==len(seen),'partial worker unique seed accounting')
  missing=sorted(jobs.keys()-seen)
  need(actual_rows+len(missing)==q['planned_jobs'],'partial missing seed accounting')
  byshard.append(dict(directory=d,planned_job_openings_replayed=len(jobs),planned_job_opening_plies_replayed=job_ledger['plies'],planned_job_opening_scope_path_plies=job_ledger['scope_path_plies'],actual_available_worker_rows_replayed=actual_rows,actual_available_worker_plies_replayed=worker_plies,actual_available_worker_scope_path_plies=worker_scope_plies,missing_worker_game_indices=missing,missing_worker_game_count=len(missing),all_planned_worker_seed_ids_present=not missing,reported_worker_over_counts_unverified_results=dict(sorted(termination_counts.items())),report_present=False,games_complete_present=False,planned_attempts_terminal_complete=False))
 # Nonpath stderr exact bytes checked and recorded, never interpreted as moves.
 for x in nonpath.values():base.small(root,x)
 partial_inventory(root,m,production) # exact dir/set recheck
 return byshard,list(nonpath.values())
def _run_partial(root,binary,candidate_manifest,complete_manifest,partial_manifest,deadline,production=False,upstream=None):
 root=P(root).resolve();binary=P(binary).resolve();cseed=candidate_manifest['seed_start'];cnum=candidate_manifest['attempts']
 partition=partition_metadata(root,complete_manifest,partial_manifest,cseed,cnum,production)
 refs={**base.maprefs(complete_manifest['files']),**base.maprefs(partial_manifest['files']),**base.maprefs(partial_manifest['nonpath_files'])}
 stamps={p:base.stamp(base.rel(root,p).stat())for p in refs}
 need(time.monotonic()<deadline,'partial deadline before native')
 native=base.Native(binary,deadline)
 try:
  seed,n,cinfo,cledger=base.candidate_refs(root,candidate_manifest,native,production,upstream)
  byshard,nonpath=replay_partial(root,partial_manifest,native,seed,n,production)
  total=native.done()
  planned=sum(q['planned_job_openings_replayed']for q in byshard);available=sum(q['actual_available_worker_rows_replayed']for q in byshard)
  missing=sum(q['missing_worker_game_count']for q in byshard)
  planned_plies=sum(q['planned_job_opening_plies_replayed']for q in byshard);available_plies=sum(q['actual_available_worker_plies_replayed']for q in byshard)
  planned_scope_plies=sum(q['planned_job_opening_scope_path_plies']for q in byshard);available_scope_plies=sum(q['actual_available_worker_scope_path_plies']for q in byshard)
  need(total['plies']==planned_plies+available_plies and total['scope_path_plies']==planned_scope_plies+available_scope_plies,'partial exact separate raw/job plies totals')
  need(total['rows']==planned+available and total['files']==len(partial_manifest['files'])and planned==available+missing,'partial exact replay/missing totals')
  need(time.monotonic()<deadline and partition==partition_metadata(root,complete_manifest,partial_manifest,seed,n,production),'partial metadata changed/lease expired after native')
  need(all(base.stamp(base.rel(root,p).stat())==st for p,st in stamps.items()),'partial/complete metadata file drift')
  if production:
   base.exact_candidate_dir(root,candidate_manifest,True)
   for x in candidate_manifest['files']:base.small(root,x)
  witnesses=sorted(native.blocked.values(),key=lambda w:w['candidate_game_index'])
  kinds={a['path']:a['kind']for a in native.ledgers}
  for w in witnesses:w['historical_path_kind']=kinds[w['historical_file']]
  ordinals=[w['candidate_ordinal']for w in witnesses]
  return dict(schema='AG04_EXACT_PARTIAL_PATH_JOIN_V1',scope=PARTIAL_SCOPE,status='PARTIAL_AVAILABLE_RAW_JOIN_REVIEW_PENDING',candidate_manifest_canonical_sha256=base.sha(base.canon(candidate_manifest)),complete_manifest_canonical_sha256=base.sha(base.canon(complete_manifest)),partial_manifest_canonical_sha256=base.sha(base.canon(partial_manifest)),candidate_seed_start=seed,candidate_attempts=n,candidate_terminal_receipt_sha256=candidate_manifest['producer_terminal_receipt_sha256'],candidate_independent_terminal_receipt_sha256=candidate_manifest['independently_verified_terminal_receipt_sha256'],candidate_paths=cinfo,candidate_raw_files=cledger,partition_metadata=partition,partial_shards=byshard,partial_path_files=native.ledgers,partial_nonpath_metadata_files=nonpath,partial_replay_totals=total,planned_job_openings_replayed=planned,planned_job_opening_plies_replayed=planned_plies,planned_job_opening_scope_path_plies=planned_scope_plies,actual_available_worker_rows_replayed=available,actual_available_worker_plies_replayed=available_plies,actual_available_worker_scope_path_plies=available_scope_plies,missing_worker_game_count=missing,missing_worker_game_indices=sorted(i for q in byshard for i in q['missing_worker_game_indices']),all_planned_worker_seed_ids_present=(missing==0),missing_worker_suffixes_unavailable=(missing>0),all_available_scoped_raw_replayed=True,all_scoped_available_job_openings_replayed=True,planned_attempts_terminal_complete=False,complete_report_scope_replayed=False,unknown_historical_gaps_retained=True,all_prior_coverage_complete=False,blocked_game_indices=[w['candidate_game_index']for w in witnesses],blocked_candidate_ordinals=ordinals,collision_set_sha256=base.sha(base.canon(ordinals)+b'\n'),first_exact_witnesses=witnesses,global_historical_clearance=False,labels_authorized=False,training_authorized=False,source_gate_approved=False,actual_production_scope=production)
 finally:native.close()
def run(root,binary,candidate_manifest,complete_manifest,partial_manifest,deadline):
 root=P(root).resolve()
 need(root.is_relative_to(P('/tmp'))and candidate_manifest['run']=='SYNTHETIC' and candidate_manifest['attempts']<=64 and complete_manifest['counts']['shards']<=4 and len(partial_manifest['shards'])<=3 and sum(q['planned_jobs']for q in partial_manifest['shards'])<=64,'synthetic-only direct call')
 return _run_partial(root,binary,candidate_manifest,complete_manifest,partial_manifest,deadline)
def reviewed_partial_gate(a):
 root=P(a.root).resolve()
 cb=base.filebytes(a.candidate_manifest);complete_b=base.filebytes(a.complete_manifest);partial_b=base.filebytes(a.partial_manifest)
 cm,complete,partial=base.decode(cb),base.decode(complete_b),base.decode(partial_b)
 p=base.filebytes(a.producer_terminal);i=base.filebytes(a.independent_terminal);c=base.filebytes(a.coordinator_terminal)
 need(base.sha(p)==cm['producer_terminal_receipt_sha256'] and base.sha(i)==cm['independently_verified_terminal_receipt_sha256'],'partial upstream actual source receipts')
 buildroot=P(a.base_src);need(all(base.sha(base.filebytes(buildroot/f))==h for f,h in base.PINS.items()),'partial pinned native build source')
 here=P(__file__).parent
 need(P(base.__file__).resolve()==(here/'pathjoin_stream.py').resolve() and base.sha(base.filebytes(a.opening_keys))==base.KEY_PIN and base.sha(base.filebytes(here/'pathjoin.cpp'))==NATIVE_CPP_SHA and base.sha(base.filebytes(here/'pathjoin_stream.py'))==ORIGINAL_STREAM_SHA,'partial native/canonical/hardened stream exact source pins')
 hashes=dict(candidate_manifest_sha256=base.sha(cb),complete_manifest_sha256=base.sha(complete_b),partial_manifest_sha256=base.sha(partial_b),producer_terminal_sha256=base.sha(p),independent_terminal_sha256=base.sha(i),coordinator_terminal_sha256=base.sha(c),native_binary_sha256=base.sha(base.filebytes(a.native)),native_cpp_sha256=NATIVE_CPP_SHA,stream_py_sha256=ORIGINAL_STREAM_SHA,partial_py_sha256=base.sha(base.filebytes(__file__)),canonical_key_source_sha256=base.KEY_PIN,pinned_native_sources=base.PINS)
 rb=base.filebytes(a.review);r=base.decode(rb)
 expected=dict(schema='AG07_EXACT_PARTIAL_GEN17_JOIN_REVIEW_V1',reviewed_by='AG07',run=base.RUN,scope=PARTIAL_SCOPE,canonical_exact_reviewed=True,partial_available_raw_inventory_reviewed=True,complete_report_partition_reviewed=True,partial_missing_seed_semantics_reviewed=True,planned_job_openings_included=True,candidate_terminal_independently_verified=True,per_file_ledger_reviewed=True,prospective_quarantine_contract_reviewed=True,alias_classification_reviewed=True,scope_join_authorized=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,**hashes)
 bool_true=[k for k,v in expected.items()if v is True];bool_false=[k for k,v in expected.items()if v is False]
 need(r==expected and all(r[k]is True for k in bool_true)and all(r[k]is False for k in bool_false),'separate substantive AG07 partial scope review required')
 lb=base.filebytes(a.lease);l=base.decode(lb)
 need(set(l)=={'schema','run','scope','review_sha256','issued_utc','expires_utc','cpu_core','exclusive','max_combined_address_space_bytes','root_approved','labels_authorized','training_authorized'} and l['schema']=='RAM_PARTIAL_GEN17_JOIN_EXCLUSIVE_LEASE_V1' and l['run']==base.RUN and l['scope']==PARTIAL_SCOPE and l['review_sha256']==base.sha(rb) and l['exclusive']is True and l['root_approved']is True and l['max_combined_address_space_bytes']==256*1024*1024 and l['labels_authorized']is False and l['training_authorized']is False,'separate exact partial root lease required')
 now=datetime.datetime.now(datetime.timezone.utc);issued=base.utc(l['issued_utc']);expires=base.utc(l['expires_utc']);need(issued<=now<expires and expires-issued<=datetime.timedelta(hours=2),'partial lease expired/too long')
 core=l['cpu_core'];need(base.intv(core)and core in os.sched_getaffinity(0),'partial pinned core unavailable')
 upstream=base.validate_upstream(root,cm,p,i,c,True)
 partition_metadata(root,complete,partial,cm['seed_start'],cm['attempts'],True)
 now2=datetime.datetime.now(datetime.timezone.utc);need(now2<expires,'partial lease expired during metadata preflight')
 return root,cm,complete,partial,hashes,base.sha(rb),base.sha(lb),core,time.monotonic()+(expires-now2).total_seconds(),expires,upstream
def main():
 ap=argparse.ArgumentParser()
 for x in ('root','native','base-src','opening-keys','candidate-manifest','complete-manifest','partial-manifest','producer-terminal','independent-terminal','coordinator-terminal','review','lease','receipt'):
  ap.add_argument('--'+x,required=True,type=P)
 a=ap.parse_args();root,cm,complete,partial,hashes,rh,lh,core,deadline,expires,upstream=reviewed_partial_gate(a)
 need(not a.receipt.exists()and not a.receipt.is_symlink()and a.receipt.parent.resolve().is_relative_to(root),'new scoped partial receipt path required')
 os.sched_setaffinity(0,{core})
 cap=128*1024*1024;soft,hard=resource.getrlimit(resource.RLIMIT_AS)
 need(hard==resource.RLIM_INFINITY or hard>=cap,'partial address-space cap unavailable')
 resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
 result=_run_partial(root,a.native,cm,complete,partial,deadline,True,upstream)
 result.update(hashes,independent_review_sha256=rh,root_exclusive_lease_sha256=lh)
 b=base.canon(result)+b'\n';need(len(b)<=16*1024*1024,'partial receipt cap')
 base.final_lease_current(deadline,expires)
 fd=os.open(a.receipt,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 base.final_lease_current(deadline,expires)
 print('PARTIAL_AVAILABLE_RAW_JOIN_REVIEW_PENDING',base.sha(b),len(result['blocked_game_indices']),result['missing_worker_game_count'])
if __name__=='__main__':main()
