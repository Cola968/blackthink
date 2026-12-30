"""Independent replay/audit of SEE timed game journals (not a runner)."""
import argparse,collections,hashlib,json,math,pathlib,random,re,sys
import chess
sys.path.insert(0,str(pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night')))
from verify_night_selfplay import orbit
MF='e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4';START=5000000000;INC=50000000
BASE='51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f'
CAND='2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a'
NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
T=re.compile(r'info string ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)')
def req(x,m):
 if not x:raise RuntimeError(m)
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb')as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def outcome_score(r,cw):return .5 if r=='1/2-1/2'else float(r==('1-0'if cw else'0-1'))
def score_elo(p):return 400*math.log10(p/(1-p)) if 0<p<1 else None
def bootstrap(values):
 rng=random.Random(370020261235);n=len(values)
 if not n:return None
 means=sorted(sum(rng.choices(values,k=n))/(2*n)for _ in range(10000))
 return {'score':sum(values)/(2*n),'elo':score_elo(sum(values)/(2*n)),'score_ci95':[means[249],means[9749]],'elo_ci95':[score_elo(means[249]),score_elo(means[9749])]}
def audit(mf,d,out):
 req(sha(mf)==MF,'manifest pin')
 m=json.loads(mf.read_text());starts=m['starts'];req(len(starts)==200,'manifest count')
 setup=json.loads((d/'setup.json').read_text());receipt=json.loads((d/'receipt.json').read_text())
 req(setup['manifest_sha']==MF and setup['base_sha']==BASE and setup['candidate_sha']==CAND and setup['net_sha']==NET and setup['tc']=='5+0.05','setup pin')
 req(receipt['setup_sha']==sha(d/'setup.json'),'setup SHA')
 req(set(receipt['ledger_sha'])=={p.name for p in d.glob('lane-*.jsonl')},'ledger inventory')
 cpus=setup['cpus'];global_end=setup['lease_end_monotonic_ns'];keys=set();allgames={};flags=collections.Counter();faults=collections.Counter();opts=None;visited=0
 for slot,cpu in enumerate(cpus):
  p=d/f'lane-{slot}.jsonl'
  if not p.exists():faults['MISSING_LANE']+=1;continue
  req(sha(p)==receipt['ledger_sha'][p.name],'ledger hash')
  lane_order=[(i,cw)for i in range(len(starts))if i%len(cpus)==slot for cw in ((True,False)if i%2==0 else(False,True))]
  lane_index=0;g=None; worker_started=False;worker_ended=False
  for l in p.open():
   e=json.loads(l);typ=e['event']
   if typ=='worker_start':
    req(not worker_started and e['cpu']==cpu and e['slot']==slot and e['pid']==e['pgid']and e['lease_end_ns']==global_end,'worker start');worker_started=True;continue
   req(worker_started and not worker_ended,'worker event order')
   if typ=='worker_end':req(g is None and e['cpu']==cpu and e['slot']==slot,'worker end');worker_ended=True;continue
   i=e['index'];cw=e['candidate_white'];k=(i,cw);req(type(cw)is bool and i%len(cpus)==slot and e['cpu']==cpu and e['pair']==starts[i]['id'],'game identity')
   if typ=='game_start':
    req(g is None and k not in allgames and lane_index<len(lane_order)and k==lane_order[lane_index]and e['initial_clocks_ns']==[START,START],'game order')
    b=chess.Board();keys.add(orbit(b))
    for u in starts[i]['history']:b.push(b.parse_uci(u));keys.add(orbit(b))
    req(b.fen(en_passant='fen')==starts[i]['fen']and orbit(b).hex()==starts[i]['feature_orbit'],'root')
    clocks=[START,START];g=dict(key=k,b=b,ply=0,setup_arms=set(),pending_deadline=None,last_observed=None)
    allgames[k]={'result':None,'reason':'UNCLOSED','plies':0};lane_index+=1;continue
   req(g is not None and g['key']==k,'wrong game')
   if typ=='engine_setup':
    req(g['ply']==0 and type(e['candidate'])is bool and e['candidate']not in g['setup_arms'] and 'info string EvalFile loaded: hidden 768'in e['lines'],'engine setup')
    g['setup_arms'].add(e['candidate']);req(e['options']==[x for x in e['lines']if x.startswith('option name ')],'option provenance')
    if opts is None:opts=e['options']
    req(opts==e['options'],'option mismatch');continue
   if typ in ('move','deadline'):
    b=g['b'];req(g['setup_arms']=={True,False}and e['ply']==g['ply']and e['candidate']==(b.turn==cw)and e['pre_clocks_ns']==clocks and b.outcome(claim_draw=False)is None and g['pending_deadline']is None,'ply state')
    turn=0 if b.turn else 1;start=e['start_ns'];obs=e['observed_ns'];req(type(start)is int and type(obs)is int and obs>=start and start<global_end and (g['last_observed']is None or start>=g['last_observed']),'clock monotonic')
    g['last_observed']=obs
    for line in e['lines']:
     if line.startswith('info depth ')and ' pv 'in line:
      q=b.copy(stack=False)
      for u in line.split(' pv ',1)[1].split():q.push(q.parse_uci(u));keys.add(orbit(q))
     elif line.startswith('bestmove '):
      q=b.copy(stack=False);q.push(q.parse_uci(line.split()[1]));keys.add(orbit(q))
    if typ=='deadline':
     req(e['clock_deadline_ns']==start+clocks[turn]and e['lease_deadline_ns']==global_end and obs>=min(start+clocks[turn],global_end),'deadline arithmetic')
     g['pending_deadline']=e;continue
    elapsed=obs-start;req(e['elapsed_ns']==elapsed and elapsed<clocks[turn]and obs<global_end,'late move')
    post=clocks.copy();post[turn]=clocks[turn]-elapsed+INC;req(e['post_clocks_ns']==post,'clock arithmetic');clocks=post
    best=[x for x in e['lines']if x.startswith('bestmove ')];req(len(best)==1 and best[0].split()[1]==e['uci'],'bestmove provenance')
    ts=[T.fullmatch(x)for x in e['lines']if x.startswith('info string ram72 nodes ')];req(len(ts)==1 and ts[0]and ts[0][5]==e['uci']and int(ts[0][6])==768 and int(ts[0][1])>0,'telemetry')
    b.push(b.parse_uci(e['uci']));keys.add(orbit(b));g['ply']+=1;visited+=1;allgames[k]['plies']=g['ply'];continue
   req(typ=='game_end','unknown event')
   r=e['result'];reason=e['reason'];b=g['b'];natural=b.outcome(claim_draw=False)
   if reason=='CLOCK_FLAG':
    deadline=g['pending_deadline'];req(deadline and deadline['clock_deadline_ns']<global_end and deadline['observed_ns']>=deadline['clock_deadline_ns'] and natural is None,'flag proof')
    expected='1/2-1/2'if b.has_insufficient_material(not b.turn) else('0-1'if b.turn else'1-0')
    req(r==expected,'flag result');flags['candidate'if b.turn==cw else'baseline']+=1
   elif r is not None:req(natural and natural.result()==r and natural.termination.name==reason,'natural terminal proof')
   else:
    req(reason in ('PLY_CAP','LEASE_DEADLINE','INFRA_OR_PROTOCOL'),'unrecognized incomplete')
    if reason=='PLY_CAP':req(g['ply']==400 and natural is None,'false ply cap')
    faults[reason]+=1
   req(e['candidate_score']==(None if r is None else outcome_score(r,cw)),'score mismatch')
   allgames[k].update(result=r,reason=reason);g=None
  if not worker_ended:faults['UNCLOSED_LANE']+=1
  if g is not None:faults['UNCLOSED_GAME']+=1
 vals=[];wdl=collections.Counter();penta=collections.Counter();missing=[]
 for i,s in enumerate(starts):
  pair=[allgames.get((i,cw),{})for cw in (True,False)]
  if any(x.get('result')is None for x in pair):missing.append(s['id']);continue
  scores=[outcome_score(x['result'],cw)for x,cw in zip(pair,(True,False))]
  vals.append(sum(scores));penta[str(sum(scores))]+=1
  for v in scores:wdl[{0:'loss',.5:'draw',1:'win'}[v]]+=1
 clean=(receipt['pins_unchanged']and not receipt['surviving_groups']and not receipt.get('forced_groups')and all(x==0 for x in receipt['worker_exitcodes'])and not faults and len(vals)==200)
 out.mkdir(exist_ok=False);(out/'eval-only-orbits.hex').write_text(''.join(k.hex()+'\n'for k in sorted(keys)))
 report=dict(scope='EVAL_ONLY',status='COMPLETE_CLEAN'if clean else'INCOMPLETE_OR_UNCLEAN',primary_valid=bool(clean),attempted_games=len(allgames),complete_pairs=len(vals),incomplete_pair_ids=missing,faults=dict(faults),flags=dict(flags),wdl=dict(wdl),penta=dict(penta),actual_plies=visited,eval_only_keys=len(keys),keys_sha=sha(out/'eval-only-orbits.hex'),paired_primary=bootstrap(vals)if clean else None,notes='External root lease, CPU exclusivity and pressure evidence required independently; no performance claim from unclean run.')
 (out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('manifest','run','out'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 a=p.parse_args();audit(a.manifest,a.run,a.out)

