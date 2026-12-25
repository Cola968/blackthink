#!/usr/bin/env python3
"""Dev-only differential 20k/40k/200k matched label producer. NO train/model/pack.
Requires independent complete source receipt, separate exact substantive AG07 label
review and exclusive current root lease. `verify` reconstructs already present raw
receipts only; it is NOT AG07 independent verification.
"""
import argparse
import collections
import csv
import io
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
import contract_logic as c
import pipeline_common as p

BATCH=32
RAW_FIELDS=('position','actual_nodes','depth','bestmove','score','search_ns')
LABEL_FIXED={'CONTRACT.json','SOURCE-RECEIPT.json','COMMON-REFERENCE.jsonl','LABEL-REPORT.json'}|{f'ARM-{n:06d}.jsonl'for n in c.BUDGETS}
SOURCE_FIXED={'CONTRACT.json','JOBS.jsonl','FROZEN-REQUESTS.jsonl','SOURCE-REPORT.json','SOURCE-PLAN.json','PRIOR-EXCLUSION-MANIFEST.json'}

def source_artifacts(root,path):
 src=p.safe_rel(root,p.SOURCE_OUT);p.need(src.is_dir()and all(f.is_file()and not f.is_symlink()and not f.name.startswith('.pending-')for f in src.iterdir()),'isolated complete source directory')
 raw={f'RAW-{b:06d}.json.gz'for b in range(0,c.ATTEMPTS,BATCH)}
 rec=p.json_file(root,path);report=p.json_file(root,src/'SOURCE-REPORT.json');contract=p.json_file(root,src/'CONTRACT.json')
 p.need(rec.get('schema')=='AG07_DIFF_FRESH_SOURCE_TERMINAL_V1' and rec.get('agent')=='AG07'and rec.get('source_run')==c.RUN and rec.get('independent_replay')is True and rec.get('status')=='REFERENCE_SOURCE_REVIEW_PENDING','independent AG07 terminal source reference pass required')
 for k in ('full_legal_history_replay','score_blind_freeze_before_labels','all_available_prior_whole_paths_excluded','all_prior_heldout_and_old_716_excluded','no_replacements','reference_only'):p.need(rec.get(k)is True,'source independent proof '+k)
 for k in ('labels_authorized','training_authorized','global_historical_clearance','production_approved','champion_approved'):p.need(rec.get(k)is False,'source scope '+k)
 p.need(rec.get('frozen_requested')==rec.get('rows')==768 and rec.get('distinct_games')==rec.get('distinct_raw_game_ids')==rec.get('distinct_full_moves')==rec.get('distinct_canonical')==768 and p.hexdigest(rec.get('independent_verifier_sha256'))and p.hexdigest(rec.get('coordinator_terminal_receipt_sha256'))and isinstance(rec.get('exclusive_verification_lease'),str)and rec['exclusive_verification_lease'],'independent source exact distinct counts and terminal evidence')
 p.need(rec['source_artifact_hashes']==p.receipt_keys(src,raw|SOURCE_FIXED),'source artifact exact hash set')
 p.need(report['status']==rec['status'] and report['rows']==report['frozen_requested']==768 and report['attempts']==c.ATTEMPTS and report['run']==c.RUN and all(report[k]==768 for k in ('distinct_games','distinct_raw_game_ids','distinct_full_moves','distinct_canonical')) and contract['scope']=='DEV_REFERENCE_ONLY'and contract['run']==c.RUN and contract['train_rows']==contract['test_rows']==0 and contract['gen13_sha256']==p.PIN_EXTRA['gen17-recovery/gen13-c0.bnn'],'producer source scope')
 for name,key in [('CONTRACT.json','source_contract_sha256'),('FROZEN-REQUESTS.jsonl','frozen_requests_sha256'),('SOURCE-REPORT.json','source_report_sha256'),('SOURCE-PLAN.json','source_plan_sha256'),('PRIOR-EXCLUSION-MANIFEST.json','full_prior_exclusion_manifest_sha256')]:
  p.need(rec[key]==p.sha(src/name),'source independent binding '+name)
 p.need(rec['source_contract_sha256']==report['contract_sha256'] and rec['frozen_requests_sha256']==report['frozen_requests_sha256'] and rec['source_plan_sha256']==report['source_plan_sha256']==contract['source_plan_sha256'] and rec['full_prior_exclusion_manifest_sha256']==report['full_prior_exclusion_manifest_sha256']==contract['full_prior_exclusion_manifest_sha256'],'source producer/independent identity')
 for doc in (report,contract):
  for k in ('labels_authorized','training_authorized','global_historical_clearance','production_approved','champion_approved'):p.need(doc.get(k)is False,'producer source scope flags '+k)
 return src,rec,report,contract

def verify_frozen(root,src,report):
 import chess
 sys.path.insert(0,str(root/'bt-feature-audit/h512-ab-match'));import opening_keys
 p.need(Path(opening_keys.__file__).resolve()==root/'bt-feature-audit/h512-ab-match/opening_keys.py','canonical helper path')
 rows=list(p.readj(src/'FROZEN-REQUESTS.jsonl'));p.need(len(rows)==768,'fixed 768 source requests')
 ids=set();games=set();raw=set();moves=set();canonical=set();cells=collections.Counter()
 for i,q in enumerate(rows):
  p.need(set(q)==p.IDENTITY_FIELDS and type(q['ordinal'])is int and q['ordinal']==i and type(q['game_index'])is int and c.SEED<=q['game_index']<c.SEED+c.ATTEMPTS and all(p.hexdigest(q[k])for k in ('id','game_id','game_moves_sha256','canonical_sha256','history_sha256')),'exact frozen identity schema/ordinal/seed')
  p.need(q['id']not in ids and q['game_index']not in games and q['game_id']not in raw and q['game_moves_sha256']not in moves and q['canonical_sha256']not in canonical,'distinct frozen games/positions')
  ids.add(q['id']);games.add(q['game_index']);raw.add(q['game_id']);moves.add(q['game_moves_sha256']);canonical.add(q['canonical_sha256'])
  hist=q['history_moves'];p.need(isinstance(hist,list)and 16<=len(hist)<300 and (len(hist)-16)%3==0 and p.digest(p.canon(hist))==q['history_sha256'] and q['id']==p.digest(p.canon([q['game_id'],len(hist),q['canonical_sha256']])),'exact frozen prefix binding')
  board=chess.Board()
  for u in hist:
   p.need(not board.is_game_over(claim_draw=False),'history continued after terminal');board.push_uci(u)
  p.need(board.fen(en_passant='fen')==q['true_fen']and opening_keys.digest(board)==q['canonical_sha256']and not board.is_check()and not board.is_game_over()and not board.is_repetition(3),'true legal prefix FEN/canonical/state')
  pc=len(board.piece_map());phase='endgame'if pc<=12 else 'middlegame'if pc<=24 else 'opening';stm='white'if board.turn else 'black';cells[phase,stm]+=1
 p.need(cells==c.QUOTAS and report['ordered_frozen_ids_sha256']==p.digest(p.canon([r['id']for r in rows])+b'\n'),'fixed representative quota/order')
 return rows

def parse_teacher_batch(raw,sub,budget,board_factory):
 import chess
 p.need(budget in c.BUDGETS and len(raw)<=2**20,'teacher budget/raw size')
 table=csv.DictReader(io.StringIO(raw.decode()),delimiter='\t');p.need(tuple(table.fieldnames or ())==RAW_FIELDS,'teacher header')
 actual=list(table);p.need(len(actual)==len(sub),'teacher output count')
 out=[]
 for q,z in zip(sub,actual):
  p.need(set(z)==set(RAW_FIELDS)and all(isinstance(v,str)and v!=''for v in z.values()),'teacher TSV row schema')
  n=int(z['actual_nodes']);d=int(z['depth']);cp=int(z['score']);ns=int(z['search_ns']);move=chess.Move.from_uci(z['bestmove']);ordinal=int(z['position'])
  p.need(ordinal==q['ordinal'] and 0<n<=budget and d>=0 and ns>=0 and move in board_factory(q['true_fen']).legal_moves,'teacher telemetry/order/legal move')
  out.append(dict(id=q['id'],ordinal=ordinal,actual_nodes=n,depth=d,raw_cp=cp,bestmove=z['bestmove'],search_ns=ns,legal_move=True))
 return out

def common_output(frozen,tables,minimum=512):
 common,excluded=c.common_partition(frozen,tables);keep=set(common);metric=c.metric_compatibility(common,tables)
 out=[];lookup={n:{r['id']:r for r in tables[n]}for n in c.BUDGETS}
 for q in frozen:
  if q['id']not in keep:continue
  r=dict(q)
  for n,suffix in ((20000,'20'),(40000,'40'),(200000,'200')):
   z=lookup[n][q['id']]
   r['raw_cp'+suffix]=z['raw_cp'];r['actual_nodes'+suffix]=z['actual_nodes'];r['depth'+suffix]=z['depth']
  p.need(set(r)==p.IDENTITY_FIELDS|{f'{k}{z}' for k in ('raw_cp','actual_nodes','depth')for z in ('20','40','200')},'raw common reference schema');out.append(r)
 p.need([r['id']for r in out]==common,'matched common order')
 attempts={str(n):len(tables[n])for n in c.BUDGETS};nodes={str(n):sum(r['actual_nodes']for r in tables[n])for n in c.BUDGETS}
 p.need(all(nodes[str(n)]<=attempts[str(n)]*n for n in c.BUDGETS),'actual nodes common accounting')
 status='REFERENCE_LABEL_REVIEW_PENDING'if len(out)>=minimum and metric['metric_compatibility_pass']else 'REFERENCE_LABEL_BLOCK'
 return out,dict(status=status,common_count=len(out),common_minimum=minimum,attempts_by_budget=attempts,actual_nodes_by_budget=nodes,excluded_by_budget=excluded,ordered_common_ids_sha256=p.digest(p.canon(common)+b'\n'),all_768_same_order_each_budget=len(frozen)==768,no_replacements=True,**metric)

def run_teacher(cmd,inp,timeout):
 proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,'OMP_NUM_THREADS':'1'})
 try:
  raw,err=proc.communicate(inp,timeout=timeout);p.need(proc.returncode==0 and len(raw)<=2**20 and len(err)<=65536,'systemic teacher failure');return raw,err
 finally:
  if proc.poll()is None:proc.kill();proc.communicate()

def run(a):
 root=a.root.resolve(strict=True)
 if a.mode=='preflight':print(json.dumps(p.storage_snapshot(root),sort_keys=True));return
 pins=p.load_pins(root);static=p.safe_rel(root,a.static_review);reviewfile=p.safe_rel(root,a.label_review);source_receipt=p.safe_rel(root,a.source_receipt);leasefile=p.safe_rel(root,a.lease)
 p.validate_review(p.json_file(root,static),'pipeline_static',pins,{})
 # Read 768 source only after root exclusive metadata gate binds exact independent receipt.
 source_doc=p.json_file(root,source_receipt)
 binding=dict(static_review_sha256=p.sha(static),source_receipt_sha256=p.sha(source_receipt),source_contract_sha256=source_doc.get('source_contract_sha256'),source_report_sha256=source_doc.get('source_report_sha256'),frozen_requests_sha256=source_doc.get('frozen_requests_sha256'),source_plan_sha256=source_doc.get('source_plan_sha256'),full_prior_exclusion_manifest_sha256=source_doc.get('full_prior_exclusion_manifest_sha256'))
 p.validate_review(p.json_file(root,reviewfile),'label_source',pins,binding);binding['label_review_sha256']=p.sha(reviewfile);stage='label_generate'if a.mode=='execute'else 'label_reconstruct';lease=p.json_file(root,leasefile);p.validate_lease(lease,stage,binding)
 if a.mode=='execute':p.need(not (root/p.LABEL_OUT/'LABEL-REPORT.json').exists()and p.label_space(root)and p.memory_safe(),'terminal immutable/label before-read hard storage/memory gate')
 src,indep,source_report,source_contract=source_artifacts(root,source_receipt);frozen=verify_frozen(root,src,source_report)
 p.validate_lease(lease,stage,binding);mode=a.mode;space=p.label_space;out=p.out_dir(root,p.LABEL_OUT,mode)
 expected={f'RAW-{n:06d}-{b:06d}.json.gz'for n in c.BUDGETS for b in range(0,len(frozen),BATCH)}
 p.need(all(f.name in expected|LABEL_FIXED or f.name.startswith('LEASE-')for f in out.iterdir()),'unexpected label artifact before compute')
 p.need(p.memory_safe()and(mode=='verify'or(space(out,p.used_bytes(out),0)and not (out/'LABEL-REPORT.json').exists())),'label actual remaining storage/memory/terminal immutable')
 key=None
 if mode=='execute':key=p.record_lease(out,lease,mode,space)
 leases=p.historical_leases(out,'label_generate',binding);p.need(leases,'generation lease evidence missing')
 contract=dict(schema='AG05_DIFF_V3_FRESH_LABEL_CONTRACT_V1',run=c.RUN,scope='DEV_REFERENCE_ONLY',bindings=binding,code_pins_sha256=p.digest(p.canon(pins)),teacher_gen13_sha256=p.PIN_EXTRA['gen17-recovery/gen13-c0.bnn'],teacher_binary_sha256=p.PIN_EXTRA['gen17-night/deep_teacher_history'],requested=768,budgets=list(c.BUDGETS),batch=BATCH,all_768_same_order_each_budget=True,score_blind_freeze_before_labels=True,metric_compatibility='any retained abs(raw_cp200)>=30000 blocks whole reference without replacement',minimum_common_exact=512,raw_mate_abs_min=31872,no_replacements=True,reference_only=True,training_authorized=False,production_approved=False,champion_approved=False,global_historical_clearance=False)
 p.immutable(out,'CONTRACT.json',p.canon(contract)+b'\n',mode,space);p.immutable(out,'SOURCE-RECEIPT.json',source_receipt.read_bytes(),mode,space)
 p.need(all(f.name in expected for f in out.glob('RAW-*')),'unexpected raw label batch')
 tables={};nodes_all=0;missing=False
 import chess
 for n in c.BUDGETS:
  t=time.monotonic();table=[];arm_nodes=0;cmd=[str(root/'gen17-night/deep_teacher_history'),str(root/'gen17-recovery/gen13-c0.bnn'),str(n)]
  for b in range(0,len(frozen),BATCH):
   p.validate_lease(lease,stage,binding);p.need(p.memory_safe(),'label replay/compute memory gate')
   name=f'RAW-{n:06d}-{b:06d}.json.gz';f=out/name;sub=frozen[b:b+BATCH];inp=''.join(str(q['ordinal'])+' '+' '.join(q['history_moves'])+'\n'for q in sub).encode()
   if f.exists():
    p.need(not missing,'noncontiguous label batch');rec=p.decode_raw(f.read_bytes());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode()
   else:
    missing=True;p.need(mode=='execute'and time.monotonic()-t<3600 and space(out,p.used_bytes(out),2**20)and p.memory_safe(),'label lease/arm wall/storage/memory');p.validate_lease(lease,'label_generate',binding)
    remain=min(3600-(time.monotonic()-t),(p.parse_utc(lease['expires_utc'])-p.now_utc()).total_seconds());p.need(remain>1 and arm_nodes+len(sub)*n<=len(frozen)*n,'teacher budget/wall reserve');raw,err=run_teacher(cmd,inp,min(240,remain))
    rec=dict(budget=n,batch=b,cmd=cmd,input_sha256=p.digest(inp),raw_stdout_sha256=p.digest(raw),stderr_sha256=p.digest(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),teacher_binary_sha256=contract['teacher_binary_sha256'],teacher_gen13_sha256=contract['teacher_gen13_sha256'],exit=0,lease_sha256=key)
   desired=dict(budget=n,batch=b,cmd=cmd,input_sha256=p.digest(inp),raw_stdout_sha256=p.digest(raw),stderr_sha256=p.digest(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),teacher_binary_sha256=contract['teacher_binary_sha256'],teacher_gen13_sha256=contract['teacher_gen13_sha256'],exit=0,lease_sha256=rec.get('lease_sha256'))
   p.need(rec==desired and rec['lease_sha256']in leases and len(err)<=65536,'immutable actual label receipt/lease')
   rr=parse_teacher_batch(raw,sub,n,chess.Board);arm_nodes+=sum(q['actual_nodes']for q in rr);nodes_all+=sum(q['actual_nodes']for q in rr);p.need(arm_nodes<=768*n and nodes_all<=768*sum(c.BUDGETS),'actual label hard node cap');table.extend(rr)
   p.immutable(out,name,p.encode_raw(rec),mode,space)
   if mode=='execute':print('budget',n,'attempts',b+len(sub),'actual_nodes',arm_nodes,flush=True,file=sys.stderr)
  p.need(len(table)==768,'each budget all fixed requests');tables[n]=table;p.immutable(out,f'ARM-{n:06d}.jsonl',p.jl(table),mode,space)
 p.validate_lease(lease,stage,binding)
 output,summary=common_output(frozen,tables);p.immutable(out,'COMMON-REFERENCE.jsonl',p.jl(output),mode,space)
 report=dict(summary,schema='AG05_DIFF_V3_FRESH_LABEL_REPORT_V1',run=c.RUN,scope='DEV_REFERENCE_ONLY',frozen_requested=768,actual_nodes=nodes_all,common_rows_sha256=p.sha(out/'COMMON-REFERENCE.jsonl'),label_contract_sha256=p.sha(out/'CONTRACT.json'),**binding,reference_only=True,no_old_ref_reuse=True,no_test_used=True,training_authorized=False,global_historical_clearance=False,production_approved=False,champion_approved=False)
 p.immutable(out,'LABEL-REPORT.json',p.canon(report)+b'\n',mode,space)
 print(json.dumps(dict(report,label_artifact_hashes=p.receipt_keys(out,expected|LABEL_FIXED),producer_reconstruction=mode=='verify',independent_replay=False),sort_keys=True))

def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--root',required=True,type=Path);a.add_argument('--mode',choices=('preflight','execute','verify'),required=True)
 for k in ('static-review','label-review','source-receipt','lease'):a.add_argument('--'+k,type=Path)
 q=a.parse_args()
 if q.mode!='preflight':p.need(all(getattr(q,k)for k in ('static_review','label_review','source_receipt','lease')),'exact independent reviews/source receipt/root lease required')
 def stop(*_):raise KeyboardInterrupt('label deadline/stop')
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(10800 if q.mode=='execute' else 5400)
 try:run(q)
 finally:signal.alarm(0)
if __name__=='__main__':main()
