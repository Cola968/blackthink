#!/usr/bin/env python3
"""Sibling complete-report join under exact complete+partial metadata partition.
Original standalone pathjoin_stream.py is unmodified. No unclassified worker suppression.
"""
import argparse,datetime,os,pathlib,resource,time
import pathjoin_stream as base
import partial_pathjoin as partial
P=pathlib.Path
need=base.need
COMPLETE_SCOPE='gen17-night/report-backed-432-available-raw'
COMPLETE_SCHEMA='AG04_EXACT_PARTITIONED_COMPLETE_PATH_JOIN_V1'
PARTIAL_PY_SHA='49f902d4b63b3138221e63152872afebdf803cf1f3b97312965df3e7b50368d2'
def complete_history(root,cm,pm,native,cseed,cnum,production):
 """Original report/worker/jobs/complete logic with separate exact partition gate."""
 before=partial.partition_metadata(root,cm,pm,cseed,cnum,production)
 refs=base.maprefs(cm['files']);reports=sorted(p for p in refs if P(p).name=='REPORT.json');expected=cm['counts']
 used=set();allranges=[];attempts=complete=workers=0
 for rp in reports:
  q=base.decode(base.small(root,refs[rp]));used.add(rp);d=P(rp).parent
  lo,hi=q['seeds'];need(base.intv(lo)and base.intv(hi)and 0<=lo<=hi and hi-lo+1==q['games_attempted'] and 0<=q['valid_complete_games']<=hi-lo+1,'historic shard seed counts')
  need(hi-lo+1<=base.MAX_OLD_SHARD and not (lo<cseed+cnum and hi>=cseed),'candidate/historical seed overlap or shard cap')
  allranges.append((lo,hi))
  cfg=q['config'];need(type(cfg)is list and cfg.count('--max-plies')==1,'historic max plies provenance')
  cap=int(cfg[cfg.index('--max-plies')+1]);need(0<cap<=300,'historic max plies unsupported; no dropped history')
  names={name for name in q['files']if base.WORKER.fullmatch(name)}
  actual_names={p.name for p in (root/d).glob('worker*.jsonl')}
  need(actual_names==names and len(names)==q['workers']and len(names)>0,'historic worker inventory mismatch')
  def by_name(name):
   p=str(d/name);need(p in refs and refs[p]['sha256']==q['files'][name],'report hash/ref mismatch '+p)
   used.add(p);return refs[p]
  jobs=base.decode(base.small(root,by_name('jobs.json')));seen={}
  for i,ms in jobs:
   need(base.intv(i)and lo<=i<=hi and i not in seen,'old job id')
   seen[i]=base.moves(ms)
  need(sorted(seen)==list(range(lo,hi+1)),'old job seed completeness')
  raw={};terminal=set()
  def accept_worker(i,ms,g):
   need(i in seen and i not in raw and ms[:len(seen[i])]==seen[i] and len(ms)<=cap,'old worker seed/prefix/cap mismatch')
   raw[i]=(' '.join(ms).encode(),g['over'])
   if g['over']not in ('opening_rejected','ply-limit'):terminal.add(i)
  for name in sorted(names):
   base.stream_history(root,by_name(name),native,'worker',accept_worker,cseed,cnum);workers+=1
  need(raw.keys()==seen.keys(),'old worker missing/duplicate seed')
  dup=set()
  def accept_complete(i,ms,g):
   need(i in raw and i not in dup and raw[i]==(' '.join(ms).encode(),g['termination']) and i in terminal,'old complete not exact worker terminal subset')
   dup.add(i)
  got=base.stream_history(root,by_name('games-complete.jsonl'),native,'complete',accept_complete,cseed,cnum)
  need(dup==terminal and got==q['valid_complete_games'],'historical terminal complete set/count mismatch')
  attempts+=len(raw);complete+=got
 need(used==refs.keys(),'historic manifest has unmatched file references')
 allranges.sort();need(all(a[1]<b[0]for a,b in zip(allranges,allranges[1:])),'historic shard seed overlap')
 need(dict(shards=len(reports),worker_files=workers,attempts=attempts,complete=complete)==expected,'historic total count mismatch')
 need(before==partial.partition_metadata(root,cm,pm,cseed,cnum,production),'complete/partial exact partition changed')
 return dict(expected)
def _run_complete(root,binary,candidate_manifest,complete_manifest,partial_manifest,deadline,production=False,upstream=None):
 root=P(root).resolve();binary=P(binary).resolve();cseed=candidate_manifest['seed_start'];cnum=candidate_manifest['attempts']
 partition=partial.partition_metadata(root,complete_manifest,partial_manifest,cseed,cnum,production)
 refs={**base.maprefs(complete_manifest['files']),**base.maprefs(partial_manifest['files']),**base.maprefs(partial_manifest['nonpath_files'])}
 stamps={p:base.stamp(base.rel(root,p).stat())for p in refs}
 need(time.monotonic()<deadline,'complete partition deadline before native')
 native=base.Native(binary,deadline)
 try:
  seed,n,cinfo,cledger=base.candidate_refs(root,candidate_manifest,native,production,upstream)
  hinfo=complete_history(root,complete_manifest,partial_manifest,native,seed,n,production);total=native.done()
  need(total['rows']==hinfo['attempts']+hinfo['complete']and total['files']==hinfo['worker_files']+hinfo['shards'],'complete exact replay totals')
  need(time.monotonic()<deadline and partition==partial.partition_metadata(root,complete_manifest,partial_manifest,seed,n,production),'complete partition changed/deadline')
  need(all(base.stamp(base.rel(root,p).stat())==st for p,st in stamps.items()),'complete/partial file metadata changed after replay')
  if production:
   base.exact_candidate_dir(root,candidate_manifest,True)
   for x in candidate_manifest['files']:base.small(root,x)
  witnesses=sorted(native.blocked.values(),key=lambda w:w['candidate_game_index'])
  kinds={a['path']:a['kind']for a in native.ledgers}
  for w in witnesses:w['historical_path_kind']=kinds[w['historical_file']]
  ordinals=[w['candidate_ordinal']for w in witnesses]
  return dict(schema=COMPLETE_SCHEMA,scope=COMPLETE_SCOPE,status='PARTITIONED_COMPLETE_SCOPE_REVIEW_PENDING',candidate_manifest_canonical_sha256=base.sha(base.canon(candidate_manifest)),complete_manifest_canonical_sha256=base.sha(base.canon(complete_manifest)),partial_manifest_canonical_sha256=base.sha(base.canon(partial_manifest)),candidate_seed_start=seed,candidate_attempts=n,candidate_terminal_receipt_sha256=candidate_manifest['producer_terminal_receipt_sha256'],candidate_independent_terminal_receipt_sha256=candidate_manifest['independently_verified_terminal_receipt_sha256'],candidate_paths=cinfo,candidate_raw_files=cledger,partition_metadata=partition,history_counts=hinfo,historical_raw_files=native.ledgers,historical_metadata_files=[x for x in complete_manifest['files']if P(x['path']).name in ('REPORT.json','jobs.json')],historical_replay_totals=total,all_jobs_openings_covered_by_worker_prefix=True,all_scoped_historical_paths_replayed=True,all_report_complete_scoped_raw_replayed=True,partial_scope_replayed=False,complete_pair_union_authorized=False,blocked_game_indices=[w['candidate_game_index']for w in witnesses],blocked_candidate_ordinals=ordinals,collision_set_sha256=base.sha(base.canon(ordinals)+b'\n'),first_exact_witnesses=witnesses,global_historical_clearance=False,all_prior_coverage_complete=False,labels_authorized=False,training_authorized=False,source_gate_approved=False,actual_production_scope=production)
 finally:native.close()
def run(root,binary,candidate_manifest,complete_manifest,partial_manifest,deadline):
 root=P(root).resolve()
 need(root.is_relative_to(P('/tmp'))and candidate_manifest['run']=='SYNTHETIC' and candidate_manifest['attempts']<=64 and complete_manifest['counts']['shards']<=4 and len(partial_manifest['shards'])<=3 and sum(q['planned_jobs']for q in partial_manifest['shards'])<=64,'synthetic-only direct call')
 return _run_complete(root,binary,candidate_manifest,complete_manifest,partial_manifest,deadline)
def reviewed_complete_gate(a):
 root=P(a.root).resolve()
 cb=base.filebytes(a.candidate_manifest);complete_b=base.filebytes(a.complete_manifest);partial_b=base.filebytes(a.partial_manifest)
 cm,complete,pm=base.decode(cb),base.decode(complete_b),base.decode(partial_b)
 p=base.filebytes(a.producer_terminal);i=base.filebytes(a.independent_terminal);c=base.filebytes(a.coordinator_terminal)
 need(base.sha(p)==cm['producer_terminal_receipt_sha256'] and base.sha(i)==cm['independently_verified_terminal_receipt_sha256'],'complete upstream actual source receipts')
 buildroot=P(a.base_src);need(all(base.sha(base.filebytes(buildroot/f))==h for f,h in base.PINS.items()),'complete pinned native build source')
 here=P(__file__).parent
 need(P(base.__file__).resolve()==(here/'pathjoin_stream.py').resolve() and P(partial.__file__).resolve()==(here/'partial_pathjoin.py').resolve()and base.sha(base.filebytes(a.opening_keys))==base.KEY_PIN and base.sha(base.filebytes(here/'pathjoin.cpp'))==partial.NATIVE_CPP_SHA and base.sha(base.filebytes(here/'pathjoin_stream.py'))==partial.ORIGINAL_STREAM_SHA and base.sha(base.filebytes(here/'partial_pathjoin.py'))==PARTIAL_PY_SHA,'complete pinned canonical/native/original/partition source')
 hashes=dict(candidate_manifest_sha256=base.sha(cb),complete_manifest_sha256=base.sha(complete_b),partial_manifest_sha256=base.sha(partial_b),producer_terminal_sha256=base.sha(p),independent_terminal_sha256=base.sha(i),coordinator_terminal_sha256=base.sha(c),native_binary_sha256=base.sha(base.filebytes(a.native)),native_cpp_sha256=partial.NATIVE_CPP_SHA,stream_py_sha256=partial.ORIGINAL_STREAM_SHA,partial_py_sha256=PARTIAL_PY_SHA,partitioned_complete_py_sha256=base.sha(base.filebytes(__file__)),canonical_key_source_sha256=base.KEY_PIN,pinned_native_sources=base.PINS)
 rb=base.filebytes(a.review);r=base.decode(rb)
 expected=dict(schema='AG07_EXACT_PARTITIONED_COMPLETE_GEN17_JOIN_REVIEW_V1',reviewed_by='AG07',run=base.RUN,scope=COMPLETE_SCOPE,canonical_exact_reviewed=True,complete_report_partition_reviewed=True,partial_scope_separate_receipt_required=True,original_report_worker_jobs_complete_semantics_preserved=True,candidate_terminal_independently_verified=True,per_file_ledger_reviewed=True,prospective_quarantine_contract_reviewed=True,alias_classification_reviewed=True,scope_join_authorized=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,**hashes)
 bool_true=[k for k,v in expected.items()if v is True];bool_false=[k for k,v in expected.items()if v is False]
 need(r==expected and all(r[k]is True for k in bool_true)and all(r[k]is False for k in bool_false),'separate substantive AG07 complete-partition review required')
 lb=base.filebytes(a.lease);l=base.decode(lb)
 need(set(l)=={'schema','run','scope','review_sha256','issued_utc','expires_utc','cpu_core','exclusive','max_combined_address_space_bytes','root_approved','labels_authorized','training_authorized'} and l['schema']=='RAM_PARTITIONED_COMPLETE_GEN17_JOIN_EXCLUSIVE_LEASE_V1' and l['run']==base.RUN and l['scope']==COMPLETE_SCOPE and l['review_sha256']==base.sha(rb) and l['exclusive']is True and l['root_approved']is True and l['max_combined_address_space_bytes']==256*1024*1024 and l['labels_authorized']is False and l['training_authorized']is False,'separate exact complete-partition root lease required')
 now=datetime.datetime.now(datetime.timezone.utc);issued=base.utc(l['issued_utc']);expires=base.utc(l['expires_utc']);need(issued<=now<expires and expires-issued<=datetime.timedelta(hours=2),'complete-partition lease expired/too long')
 core=l['cpu_core'];need(base.intv(core)and core in os.sched_getaffinity(0),'complete pinned core unavailable')
 upstream=base.validate_upstream(root,cm,p,i,c,True)
 partial.partition_metadata(root,complete,pm,cm['seed_start'],cm['attempts'],True)
 now2=datetime.datetime.now(datetime.timezone.utc);need(now2<expires,'complete lease expired during metadata preflight')
 return root,cm,complete,pm,hashes,base.sha(rb),base.sha(lb),core,time.monotonic()+(expires-now2).total_seconds(),expires,upstream
def main():
 ap=argparse.ArgumentParser()
 for x in ('root','native','base-src','opening-keys','candidate-manifest','complete-manifest','partial-manifest','producer-terminal','independent-terminal','coordinator-terminal','review','lease','receipt'):
  ap.add_argument('--'+x,required=True,type=P)
 a=ap.parse_args();root,cm,complete,pm,hashes,rh,lh,core,deadline,expires,upstream=reviewed_complete_gate(a)
 need(not a.receipt.exists()and not a.receipt.is_symlink()and a.receipt.parent.resolve().is_relative_to(root),'new scoped complete-partition receipt path required')
 os.sched_setaffinity(0,{core});cap=128*1024*1024;soft,hard=resource.getrlimit(resource.RLIMIT_AS)
 need(hard==resource.RLIM_INFINITY or hard>=cap,'complete scope address-space cap unavailable')
 resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
 result=_run_complete(root,a.native,cm,complete,pm,deadline,True,upstream)
 result.update(hashes,independent_review_sha256=rh,root_exclusive_lease_sha256=lh)
 b=base.canon(result)+b'\n';need(len(b)<=16*1024*1024,'complete receipt cap')
 base.final_lease_current(deadline,expires)
 fd=os.open(a.receipt,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 base.final_lease_current(deadline,expires)
 print('PARTITIONED_COMPLETE_SCOPE_REVIEW_PENDING',base.sha(b),len(result['blocked_game_indices']))
if __name__=='__main__':main()
