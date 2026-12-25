#!/usr/bin/env python3
"""Stage A prospective quarantined RAW ONLY source, not a reference selection/gate.
No generation unless independently reviewed static/known plan, exact old inventory,
actual E098 BLOCK, root conceptual decision and separate exclusive current lease.
"""
import argparse,collections,json,math,signal,sys,time
from pathlib import Path
import quarantine_common as q
p=q.p;BATCH=32
FIXED={'CONTRACT.json','JOBS.jsonl','PRIOR-KNOWN-MANIFEST.json','RAW-REPORT.json'}

def native_terminal_kind(board):
 """Pinned native Game.over precedence: legal moves, insufficient, 75, 50, reached threefold.
 No prospective claims or automatic conversion of a cap to draw; exact only.
 """
 if board.is_checkmate():return 'checkmate'
 if board.is_stalemate():return 'stalemate'
 if board.is_insufficient_material():return 'insufficient'
 if board.halfmove_clock>=150:return '75'
 if board.halfmove_clock>=100:return '50'
 if board.is_repetition(3):return 'threefold'
 return None

def raw_replay(raw,job,digest,hold):
 import chess
 p.need(set(raw)=={'index','engine','moves','samples','over','stats'} and type(raw['index'])is int and raw['index']==job['index'] and isinstance(raw['engine'],str)and raw['engine'] and isinstance(raw['moves'],list)and all(isinstance(u,str)for u in raw['moves'])and isinstance(raw['samples'],list)and not raw['samples'],'exact raw quarantine source schema')
 s=raw['stats'];moves=raw['moves'];p.need(len(job['moves_uci'])==12 and 12<=len(moves)<=300 and moves[:12]==job['moves_uci'],'fixed 12-ply job prefix')
 p.need(set(s)=={'nodes_scout','scout_cp','scout_depth','scout_accepted','nodes_sampled','nodes_fast','searches_sampled','searches_fast','seconds_sampled','seconds_fast','game_seconds','nodes_are_real'} and type(s['scout_accepted'])is bool and s['nodes_are_real']is True,'exact scout/actual node telemetry schema')
 p.need(all(type(s[k])is int for k in ('nodes_scout','scout_cp','scout_depth','nodes_sampled','nodes_fast','searches_sampled','searches_fast')) and 0<=s['scout_depth']<=128 and -32000<=s['scout_cp']<=32000 and s['nodes_sampled']==s['searches_sampled']==0 and 0<=s['nodes_scout']<=20000 and 0<=s['searches_fast']<=288 and 0<=s['nodes_fast']<=2500*s['searches_fast'],'actual exact integer bounds/no label search')
 p.need(all(type(s[k])in (int,float) and math.isfinite(s[k])and s[k]>=0 for k in ('seconds_sampled','seconds_fast','game_seconds'))and s['seconds_sampled']==0,'actual source time telemetry')
 board=chess.Board();hit=False;opening_state=None
 for ply,u in enumerate(moves,1):
  # Native consumes the fixed opening first; actual engine-play cannot continue after a reached native terminal.
  p.need(not board.is_game_over(claim_draw=False) and (ply<=12 or native_terminal_kind(board)is None),'continued after native/automatic terminal')
  board.push_uci(u)
  if ply==12:opening_state=(not board.is_check(),bool(list(board.legal_moves)),not board.is_game_over(claim_draw=False))
  if ply>=10 and digest(board)in hold:hit=True
 p.need(opening_state and all(opening_state),'valid noncheck/legal nonterminal fixed opening')
 visible_scout_ok=(s['nodes_scout']==20000 and s['scout_depth']>=2 and abs(s['scout_cp'])<=100)
 if raw['over']=='opening_rejected':
  # Best-move presence is not exported by the native scout. Reject telemetry
  # with no visible rejection cause rather than inventing that missing evidence.
  p.need(s['scout_accepted']is False and len(moves)==12 and s['nodes_fast']==s['searches_fast']==0 and s['seconds_fast']==0 and not visible_scout_ok,'exact rejected opening telemetry');return 'opening_rejected',len(moves)
 p.need(s['scout_accepted']is True and visible_scout_ok and s['searches_fast']==len(moves)-12,'accepted scout exact node/depth/nonmate integer score and actual game plies')
 reason=native_terminal_kind(board)
 if reason is None:p.need(len(moves)==300 and raw['over']=='ply-limit','only true 300-ply cap censored');return 'censored',len(moves)
 p.need(raw['over']==reason,'exact concrete native terminal kind')
 return ('known_path_overlap'if hit else 'complete_quarantined'),len(moves)

def exact_special_block(root,receipt_path):
 """Pinned already-terminal E098 quality BLOCK metadata only, never labels or source."""
 special=p.json_file(root,receipt_path)
 p.need(p.sha(receipt_path)==q.E098_RECEIPT_SHA and special.get('source_run')=='AG05-FRESH-V3-SPECIAL-20261225T2050Z'and special.get('independent_replay')is True and special.get('status')=='SOURCE_GATE_BLOCK' and special.get('source_count_pass')is True and special.get('counts')=={'train':4000,'validation':1000} and len(special.get('failed_quotas',[]))==8 and special.get('labels_authorized')is False and special.get('training_authorized')is False and p.hexdigest(special.get('coordinator_terminal_receipt_sha256')) and special['source_artifact_hashes'].get('SOURCE-REPORT.json')==q.E098_REPORT_SHA,'actual exact pinned independent E098 strict rare quota BLOCK')
 special_report=root/'day25-expansion/agent05-v3-special/SOURCE-REPORT.json';p.need(p.sha(special_report)==q.E098_REPORT_SHA,'exact pinned E098 producer report');rr=p.json_file(root,special_report)
 p.need(all(rr.get(k)==special.get(k)for k in ('status','counts','source_count_pass','failed_quotas','actual_nodes','game_counts','supply_sha256','source_rows_sha256','quota_minima','selection','stats','cells','contract_sha256','labels_authorized','training_authorized')),'exact E098 independent/producer failure evidence')
 return special

def known_plan(root,paths,code):
 sys.path.insert(0,str(root/'day25-expansion/agent05-v3'));import source_scale_v3 as scale;import source_v3_parallel as parallel
 p.need(Path(scale.__file__).resolve()==root/'day25-expansion/agent05-v3/source_scale_v3.py'and Path(parallel.__file__).resolve()==root/'day25-expansion/agent05-v3/source_v3_parallel.py','exact helpers')
 norm=p.json_file(root,paths['normal_receipt'])
 p.need(p.sha(paths['normal_receipt'])=='03fba88c65f6aeee8a4bdaca20ceef551659709268b41230bd729373fdacaa23'and norm['independent_replay']is True and norm['status']=='SOURCE_GATE_REVIEW_PENDING','normal terminal')
 special=exact_special_block(root,paths['special_receipt'])
 reservation=q.seed_reservation(root,paths['seed_reservation']);inventory=q.frozen_inventory(root,paths['historical_inventory'],paths['historical_inventory_review'],paths['partial_scope_policy'])
 m,digest,base_known,test,path_hit,proof=scale.prior(root,paths['r2_review'],paths['r2_receipt'],paths['r2_proof'],paths['normal_receipt'],paths['special_receipt'])
 p.need(proof['global_historical_clearance']is False,'global clearance BLOCK retained')
 for scope,receipt in (('normal',norm),('special',special)):
  d=root/'day25-expansion'/('agent05-v3-'+scope);p.need({f.name for f in d.iterdir()}==set(receipt['source_artifact_hashes'])|{'PRESELECTION-SUPPLY.json'}and p.sha(d/'PRESELECTION-SUPPLY.json')==receipt['supply_sha256'],'prior exact scope+supply')
  rr=p.json_file(root,d/'SOURCE-REPORT.json');p.need(rr['status']==receipt['status'] and rr['counts']==receipt['counts'],'prior status/counts')
 # Preserve original pre-generation KNOWN path union and conservatively include every available planned partial job prefix before opening generation. Unindexed worker history still joins later.
 partial_keys,partial_prefix_proof=q.partial_planned_prefixes(root,paths['historical_inventory'],inventory,digest)
 known=lambda k:base_known(k)or k in test or path_hit(k)or k in partial_keys;hold=m.PathExclusions(set(test)|partial_keys,known)
 for x in ('agent05-v3-diff-devref-source','agent05-v3-normal-scale24','agent05-v3-normal-scale30'):
  p.need(not (root/'day25-expansion'/x).exists(),'new source scope requires refreeze '+x)
 m.SEED,m.ATTEMPTS,m.TRAIN,m.DEV,m.CAP=q.SEED,q.ATTEMPTS,0,768,q.SOURCE_CAP;m.RUN=q.RUN;m.FULL_CAP=(768+2*4096)*8192+16*2**20
 plan=dict(schema='AG05_DIFF_QUARANTINE_KNOWN_PLAN_V1',run=q.RUN,code_pins_sha256=p.digest(p.canon(code)),known_prior_proof=proof,inventory=inventory,partial_planned_prefix_proof=partial_prefix_proof,seed_reservation=reservation,normal_receipt_sha256=p.sha(paths['normal_receipt']),special_receipt_sha256=p.sha(paths['special_receipt']),concept_review_sha256=p.sha(paths['concept_review']),seed_start=q.SEED,seed_end_exclusive=q.SEED+q.ATTEMPTS,attempts=q.ATTEMPTS,unindexed_historic_membership_not_prechecked=True,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False)
 return m,parallel,digest,known,hold,plan

def produce(root,a,m,parallel,digest,known,hold,plan,lease,bind):
 p.need(plan.get('seed_reservation',{}).get('seed_reservation_sha256')==bind.get('seed_reservation_sha256')==q.SEED_RESERVATION_SHA and plan.get('inventory',{}).get('inventory_review_sha256')==bind.get('historical_inventory_review_sha256') and plan['inventory'].get('gen17_partition',{}).get('partial_scope_policy_sha256')==bind.get('partial_scope_policy_sha256') and plan.get('partial_planned_prefix_proof',{}).get('planned_job_openings_replayed')==7200 and plan['partial_planned_prefix_proof'].get('all_planned_job_prefixes_including_missing_worker_cases')is True and plan['partial_planned_prefix_proof'].get('partial_worker_raw_paths_replayed')is False and plan['partial_planned_prefix_proof'].get('missing_worker_suffixes_unknown')is True and plan['inventory'].get('full_path_join_completed')is False,'explicit seed reservation and independent all-scope inventory bind before job generation')
 mode=a.mode;out=p.out_dir(root,q.OUT,mode);expected={f'RAW-{b:06d}.json.gz'for b in range(0,q.ATTEMPTS,BATCH)};p.need(all(f.name in expected|FIXED or f.name.startswith('LEASE-')for f in out.iterdir()),'unexpected quarantine artifacts/FROZEN forbidden')
 p.need(mode!='execute'or(not (out/'RAW-REPORT.json').exists()and q.space(out,p.used_bytes(out),0,True)),'terminal immutable/storage')
 leases={};key=None
 if mode=='execute':key=p.record_lease(out,lease,mode,q.space)
 for f in sorted(out.glob('LEASE-*.json')):
  raw=f.read_bytes();doc=json.loads(raw);sh=p.digest(raw);p.need(raw==p.canon(doc)+b'\n'and f.name=='LEASE-'+sh+'.json','lease artifact');q.check_lease(doc,'raw_generate',bind,True);leases[sh]=doc
 p.need(1<=len(leases)<=8,'generation leases')
 fam=m.book(root);seen=set();jobs=[]
 for i in range(q.SEED,q.SEED+q.ATTEMPTS):
  op=m.opening(i,fam[(i-q.SEED)%len(fam)],digest,lambda k:known(k)or k in hold,seen,True);jobs.append(dict(index=i,moves_uci=op['moves_uci'],opening_key=op['opening_key'],suffix_keys=op['suffix_keys']))
 contract=dict(schema='AG05_DIFF_QUARANTINE_RAW_CONTRACT_V1',run=q.RUN,scope='RAW_QUARANTINE_ONLY',bindings=bind,seed_start=q.SEED,seed_end_exclusive=q.SEED+q.ATTEMPTS,attempts=q.ATTEMPTS,jobs_sha256=p.digest(p.jl(jobs)),prior_known_manifest_sha256=p.digest(p.canon(plan)+b'\n'),unindexed_historic_membership_not_prechecked=True,no_selection=True,no_labels=True,source_gate_approved=False,global_historical_clearance=False,training_authorized=False)
 for name,data in [('CONTRACT.json',p.canon(contract)+b'\n'),('JOBS.jsonl',p.jl(jobs)),('PRIOR-KNOWN-MANIFEST.json',p.canon(plan)+b'\n')]:p.immutable(out,name,data,mode,q.space)
 cmd=[str(root/'gen17-night/selfplay_equalgame_scout_realized_noteacher'),'--eval-file',str(root/'gen17-recovery/gen13-c0.bnn'),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5'];nodes=plies=0;counts=collections.Counter();wave={};missing=False;t=time.monotonic()
 for b in range(0,len(jobs),BATCH):
  q.check_lease(lease,'raw_generate'if mode=='execute'else 'raw_reconstruct',bind);p.need(p.memory_safe(),'memory gate');sub=jobs[b:b+BATCH];name=f'RAW-{b:06d}.json.gz';f=out/name;inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in sub).encode()
  if f.exists():p.need(not missing,'noncontiguous raw');rec=p.decode_raw(f.read_bytes());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode()
  else:
   missing=True;p.need(mode=='execute'and time.monotonic()-t<3600,'lease/wall')
   if b not in wave:
    starts=list(range(b,min(len(jobs),b+4*BATCH),BATCH));p.need(all(not(out/f'RAW-{k:06d}.json.gz').exists()for k in starts)and q.space(out,p.used_bytes(out),len(starts)*2**20)and nodes+sum(len(jobs[k:k+BATCH])for k in starts)*770000<=q.ATTEMPTS*770000,'pending wave cap')
    remaining=min(3600-(time.monotonic()-t),(p.parse_utc(lease['expires_utc'])-p.now_utc()).total_seconds());p.need(remaining>1,'deadline')
    inputs=[''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in jobs[k:k+BATCH]).encode()for k in starts];wave=dict(zip(starts,parallel.parallel_wave(cmd,inputs,timeout=min(90,remaining))))
   raw,err=wave.pop(b);rec=dict(batch=b,cmd=cmd,input_sha256=p.digest(inp),raw_stdout_sha256=p.digest(raw),stderr_sha256=p.digest(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),source_binary_sha256=p.PIN_EXTRA['gen17-night/selfplay_equalgame_scout_realized_noteacher'],exit=0,lease_sha256=key)
  desired=dict(batch=b,cmd=cmd,input_sha256=p.digest(inp),raw_stdout_sha256=p.digest(raw),stderr_sha256=p.digest(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),source_binary_sha256=p.PIN_EXTRA['gen17-night/selfplay_equalgame_scout_realized_noteacher'],exit=0,lease_sha256=rec.get('lease_sha256'));p.need(rec==desired and rec['lease_sha256']in leases and len(raw)<=2**20 and len(err)<=65536,'raw receipt integrity');rs=list(map(json.loads,raw.splitlines()));p.need([g['index']for g in rs]==[j['index']for j in sub],'all ordinals')
  for g,j in zip(rs,sub):
   status,length=raw_replay(g,j,digest,hold);counts[status]+=1;plies+=length;nodes+=g['stats']['nodes_fast']+g['stats']['nodes_scout'];p.need(nodes<=q.ATTEMPTS*770000,'actual total node cap')
  p.immutable(out,name,p.encode_raw(rec),mode,q.space)
  if mode=='execute'and b%320==0:print('quarantine attempts',b+len(sub),'counts',dict(counts),flush=True,file=sys.stderr)
 p.need(sum(counts.values())==q.ATTEMPTS,'all raw attempts');q.check_lease(lease,'raw_generate'if mode=='execute'else 'raw_reconstruct',bind)
 report=dict(schema='AG05_DIFF_QUARANTINE_RAW_REPORT_V1',run=q.RUN,status='QUARANTINE_RAW_REVIEW_PENDING',attempts=q.ATTEMPTS,actual_nodes=nodes,actual_legal_plies=plies,game_counts=dict(counts),contract_sha256=p.sha(out/'CONTRACT.json'),jobs_sha256=p.sha(out/'JOBS.jsonl'),prior_known_manifest_sha256=p.sha(out/'PRIOR-KNOWN-MANIFEST.json'),raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,full_history_join_completed=False,global_historical_clearance=False,training_authorized=False)
 p.immutable(out,'RAW-REPORT.json',p.canon(report)+b'\n',mode,q.space);hashes=p.receipt_keys(out,expected|FIXED);print(json.dumps(dict(report,files=[dict(path=str((out/name).relative_to(root)),sha256=sh,bytes=(out/name).stat().st_size)for name,sh in sorted(hashes.items())],producer_reconstruction=mode=='verify',independent_replay=False),sort_keys=True))

def run(a):
 root=a.root.resolve(strict=True)
 if a.mode=='preflight':print(json.dumps(dict(free=p.storage_snapshot(root)['free'],required=q.INITIAL_MIN,arithmetic_storage_ok=q.space(root,initial=True),source_authorized=False),sort_keys=True));return
 code=q.pins(root);keys=('r2_review','r2_receipt','r2_proof','normal_receipt','special_receipt','historical_inventory','historical_inventory_review','partial_scope_policy','concept_review','seed_reservation','static_review','lease');paths={k:p.safe_rel(root,getattr(a,k))for k in keys};q.concept(p.json_file(root,paths['concept_review']));q.check_review(p.json_file(root,paths['static_review']),'pipeline_static',code,{})
 bind={k+'_sha256':p.sha(paths[k])for k in keys if k!='lease'}
 stage='prior_plan'if a.mode=='plan'else 'raw_generate'if a.mode=='execute'else 'raw_reconstruct';lease=p.json_file(root,paths['lease'])
 if a.mode!='plan':
  p.need(a.plan and a.plan_review,'exact frozen quarantine known plan and review');bind['known_plan_sha256']=p.sha(p.safe_rel(root,a.plan));q.check_review(p.json_file(root,a.plan_review),'known_plan',code,bind);bind['known_plan_review_sha256']=p.sha(p.safe_rel(root,a.plan_review))
 q.check_lease(lease,stage,bind);q.seed_reservation(root,paths['seed_reservation']);p.need(p.memory_safe()and(a.mode=='verify'or q.space(root,initial=True)),'before raw stage storage/memory')
 m,parallel,digest,known,hold,plan=known_plan(root,paths,code);q.check_lease(lease,stage,bind)
 if a.mode=='plan':print(json.dumps(plan,sort_keys=True));return
 p.need(p.json_file(root,a.plan)==plan,'known plan changed');produce(root,a,m,parallel,digest,known,hold,plan,lease,bind)
if __name__=='__main__':
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--root',required=True,type=Path);a.add_argument('--mode',choices=('preflight','plan','execute','verify'),required=True)
 for k in ('r2-review','r2-receipt','r2-proof','normal-receipt','special-receipt','historical-inventory','historical-inventory-review','partial-scope-policy','concept-review','seed-reservation','static-review','lease','plan','plan-review'):a.add_argument('--'+k,type=Path)
 x=a.parse_args();p.need(x.mode=='preflight'or all(getattr(x,k)for k in ('r2_review','r2_receipt','r2_proof','normal_receipt','special_receipt','historical_inventory','historical_inventory_review','partial_scope_policy','concept_review','seed_reservation','static_review','lease')),'exact independent reviews/root lease required')
 def stop(*_):raise KeyboardInterrupt('deadline')
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(5400)
 try:run(x)
 finally:signal.alarm(0)
