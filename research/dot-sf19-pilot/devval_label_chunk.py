"""Append-only recovery of exact v2 ledgers; retain costs and never release incomplete cohorts.
Accepted search attempts obey nominal cap; actual total cost includes all retries.
"""
import argparse,collections,hashlib,json,sys,time
from pathlib import Path
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'blackthink-audit/.deps'));import chess
import sf_uci
from sf_uci import SF,finalize
CAPS=sf_uci.CAPS=(20000,)

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rows(p):
 with p.open() as f:
  for line in f: yield json.loads(line)
def normalized(x):return json.loads(json.dumps(x))
def write(f,x): f.write(json.dumps(x,sort_keys=True)+'\n');f.flush()
def exact_nodes(raw):
 n=[int(s.split()[-1]) for s in raw if s.startswith('info string bt_actual_nodes ')]
 if len(n)!=1 or n[0]<=0:raise RuntimeError('missing final exact node telemetry; no inferred cost')
 return n[0]

p=argparse.ArgumentParser();p.add_argument('--cohort',type=Path,required=True);p.add_argument('--cohort-sha',required=True);p.add_argument('--binary',type=Path,required=True);p.add_argument('--binary-sha',required=True);p.add_argument('--build-receipt',type=Path,required=True);p.add_argument('--build-receipt-sha',required=True);p.add_argument('--start',type=int,required=True);p.add_argument('--count',type=int,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--prefix',type=Path);p.add_argument('--max-minutes',type=int,default=10);a=p.parse_args()
assert 1<=a.count<=10000 and 0<=a.start and 1<=a.max_minutes<=90 and not a.out.exists()
assert sha(a.cohort/'DEVVAL_RECEIPT.json')==a.cohort_sha and sha(a.binary)==a.binary_sha and sha(a.build_receipt)==a.build_receipt_sha
r=json.loads((a.cohort/'DEVVAL_RECEIPT.json').read_text());build=json.loads(a.build_receipt.read_text());assert build['commit']=='edb0d9db6731067ec50ce619ff372b463bc4dd5d' and build['bench_nodes']==2497913 and build['release']=='sf_19' and build['binary_sha256']==a.binary_sha and build.get('telemetry_schema')=='completed-exact-v2' and build['telemetry_only_patch'] and build['GPLv3']
assert r['status']=='FROZEN_RESEARCH_DEVVAL_ONLY' and not r['train_authorization'] and r['reference_game_overlap']==0 and r['train_game_overlap']==0 and sha(a.cohort/'DEVVAL.jsonl')==r['devval_sha256'] and a.start+a.count<=r['devval_count']
cohort={i:x for i,x in enumerate(rows(a.cohort/'DEVVAL.jsonl')) if a.start<=i<a.start+a.count};expected=[(i,cap) for i in range(a.start,a.start+a.count) for cap in CAPS];prefix=[];attempts=[];cost=collections.Counter();counts=collections.Counter();spent=collections.Counter();bounds=collections.Counter();disagreements=collections.Counter();guard_hist=collections.Counter();prior=None

def validate(y, pair):
 i,cap=pair; x=cohort[i]; assert y['row']==i and y['key']==x['network_symmetry_sha256'] and y['game_id']==x['game_id'] and y['classic40k_cp']==x['score_cp'] and y['requested_cap']==cap
 b=chess.Board(x['fen']);assert b.is_valid();v=finalize(y['raw_uci'],cap,b,y['uci_requested_nodes']);assert all(y[k]==z for k,z in normalized(v).items()),'saved label mismatch'
def add(y):
 cap=y['requested_cap'];cost[cap]+=y['actual_nodes'];counts[cap]+=1;disagreements[cap]+=int(y['move_disagreement']);bounds[f"{cap}:{y['final_bound']}"]+=1;guard_hist[f"{cap}:{cap-y['uci_requested_nodes']}"]+=1
if a.prefix:
 prefix=list(rows(a.prefix/'LABELS.jsonl'));assert len(prefix)<=len(expected)
 for y,pair in zip(prefix,expected):validate(y,pair);add(y)
 prior={'ledger_sha256':sha(a.prefix/'LABELS.jsonl'),'inherited_accepted_labels':len(prefix),'legacy_failed_attempt_cost_known':False}
 if (a.prefix/'ATTEMPTS.jsonl').exists():
  attempts=list(rows(a.prefix/'ATTEMPTS.jsonl'));prior['attempts_sha256']=sha(a.prefix/'ATTEMPTS.jsonl');prior['legacy_failed_attempt_cost_known']=all(z.get('policy')=='guard-v3' for z in attempts)
 # v2 accepted labels have raw exact telemetry but no failed-attempt ledger. Preserve legacy accounting explicitly.
 accepted_keys={(z['row'],z['requested_cap']) for z in attempts if z['status']=='ACCEPTED'}
 for y in prefix:
  if (y['row'],y['requested_cap']) not in accepted_keys:attempts.append({'row':y['row'],'requested_cap':y['requested_cap'],'uci_requested_nodes':y['uci_requested_nodes'],'actual_nodes':y['actual_nodes'],'status':'ACCEPTED','policy':'inherited-v2','raw_uci':y['raw_uci']})
 expected_set=set(expected)
 for z in attempts:
  i,cap=z['row'],z['requested_cap'];assert (i,cap) in expected_set and z['actual_nodes']==exact_nodes(z['raw_uci']);spent[cap]+=z['actual_nodes']
a.out.mkdir();t=time.monotonic();sf=None
try:
 sf=SF(a.binary);(a.out/'SF_UCI.txt').write_text('\n'.join(sf.uci)+'\n')
 with (a.out/'LABELS.jsonl').open('x') as out,(a.out/'ATTEMPTS.jsonl').open('x') as audit:
  for y in prefix:write(out,y)
  for z in attempts:write(audit,z)
  for i,cap in expected[len(prefix):]:
   x=cohort[i];b=chess.Board(x['fen']);assert b.is_valid();guard=1024 if cap==200000 else 128
   while True:
    assert time.monotonic()-t<a.max_minutes*60,'bounded deadline: partial chunk retained but not released'
    request=cap-guard;assert request>=cap//2,'retry guard would undercut 50% of nominal budget; halt'
    raw=sf.raw_search(b,request)
    try: actual=exact_nodes(raw)
    except Exception:
     write(audit,{'row':i,'requested_cap':cap,'uci_requested_nodes':request,'actual_nodes':None,'status':'UNKNOWN_COST','policy':'guard-v3','raw_uci':raw});raise
    spent[cap]+=actual
    z={'row':i,'requested_cap':cap,'uci_requested_nodes':request,'actual_nodes':actual,'status':'OVERRUN' if actual>cap else 'ACCEPTED','policy':'guard-v3','raw_uci':raw}
    if actual>cap:
     write(audit,z);guard=max(guard*2,actual-request+64);continue
    try:y=finalize(raw,cap,b,request)
    except Exception:
     z['status']='INVALID_LABEL';write(audit,z);raise
    write(audit,z);label={'row':i,'key':x['network_symmetry_sha256'],'game_id':x['game_id'],'classic40k_cp':x['score_cp'],**y,'raw_uci':raw};write(out,label);add(label);break
finally:
 if sf:sf.close()
assert all(counts[k]==a.count and cost[k]<=k*a.count for k in CAPS)
receipt={'status':'COMPLETE_SF19_COMMON_DEVELOPMENT_VALIDATION_ONLY','cohort_sha256':a.cohort_sha,'devval_sha256':r['devval_sha256'],'development_validation_only':True,'never_use_for_training':True,'binary_sha256':a.binary_sha,'build_receipt_sha256':a.build_receipt_sha,'start':a.start,'count':a.count,'caps':CAPS,'label_policy':'last-completed-exact-root-iteration-v3-conservative-requests','actual_nodes':dict(cost),'known_total_actual_nodes_including_retries':dict(spent),'unknown_legacy_failed_attempt_cost':bool(prior and not prior['legacy_failed_attempt_cost_known']),'guard_histogram':dict(guard_hist),'move_disagreement':dict(disagreements),'final_bound_counts':dict(bounds),'seconds':time.monotonic()-t,'ledger_sha256':sha(a.out/'LABELS.jsonl'),'attempts_sha256':sha(a.out/'ATTEMPTS.jsonl'),'prior':prior,'train_authorization':False}
(a.out/'RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print('CHUNK_RECEIPT_SHA256',sha(a.out/'RECEIPT.json'),json.dumps(receipt,sort_keys=True),flush=True)
