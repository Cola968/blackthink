"""Independent replay/audit of SEE timed game journals (not a runner)."""
import argparse,base64,collections,hashlib,json,math,pathlib,random,re,sys
import chess
sys.path.insert(0,str(pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night')))
from verify_night_selfplay import orbit
MF='e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4';START=5000000000;INC=50000000
BASE='51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f'
CAND='2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a'
NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
RUNNER='9af929a15b325fe96683dda8072fd6430ad7e2c45cad5a03a362a85c116454af'
SOURCE_KEYS='0410ce3c698e68b4be43a037fcca0e4157926e11e1392ae728f3eb04c0a0170d'
SOURCE_GIDS='355b8f6c7770524956f6f6fbd341cbaae81ee3361d8526a68459c014f9f83844'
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
def bootstrap(values,groups=None):
 rng=random.Random(370020261235);n=len(values)
 if not n:return None
 groups=[values]if groups is None else list(groups)
 req(sum(map(len,groups))==n,'bootstrap group count')
 means=sorted(sum(sum(rng.choices(g,k=len(g)))for g in groups)/(2*n)for _ in range(10000))
 return {'score':sum(values)/(2*n),'elo':score_elo(sum(values)/(2*n)),'score_ci95':[means[249],means[9749]],'elo_ci95':[score_elo(means[249]),score_elo(means[9749])]}
def audit(mf,d,out):
 req(sha(mf)==MF,'manifest pin')
 m=json.loads(mf.read_text());starts=m['starts'];req(len(starts)==200,'manifest count')
 setup=json.loads((d/'setup.json').read_text());receipt=json.loads((d/'receipt.json').read_text())
 req(setup['manifest_sha']==MF and setup['base_sha']==BASE and setup['candidate_sha']==CAND and setup['net_sha']==NET and setup['tc']=='5+0.05' and setup['runner_sha']==RUNNER,'setup pin')
 req(receipt['setup_sha']==sha(d/'setup.json'),'setup SHA')
 req(set(receipt['ledger_sha'])=={p.name for p in d.glob('lane-*.jsonl')},'ledger inventory')
 cpus=setup['cpus'];global_end=setup['lease_end_monotonic_ns'];keys=set();allgames={};flags=collections.Counter();faults=collections.Counter();opts=None;visited=0;engine_ids=set();worker_ids=set();sent_net=None
 req(4<=len(cpus)<=6 and len(set(cpus))==len(cpus) and setup['monitor_cpu']not in cpus and len(receipt['worker_exitcodes'])==len(cpus),'worker receipt cardinality')
 for slot,cpu in enumerate(cpus):
  p=d/f'lane-{slot}.jsonl'
  if not p.exists():faults['MISSING_LANE']+=1;continue
  req(sha(p)==receipt['ledger_sha'][p.name],'ledger hash')
  lane_order=[(i,cw)for i in range(len(starts))if i%len(cpus)==slot for cw in ((True,False)if (i//len(cpus)+slot)%2==0 else(False,True))]
  lane_index=0;g=None; worker_started=False;worker_ended=False
  for l in p.open():
   e=json.loads(l);typ=e['event']
   if typ=='worker_start':
    req(not worker_started and e['cpu']==cpu and e['slot']==slot and e['pid']==e['pgid']and e['lease_end_ns']==global_end and e['pid']not in worker_ids,'worker start');worker_ids.add(e['pid']);worker_pid=e['pid'];worker_started=True;continue
   req(worker_started and not worker_ended,'worker event order')
   if typ=='worker_end':req(g is None and e['cpu']==cpu and e['slot']==slot,'worker end');worker_ended=True;continue
   i=e['index'];cw=e['candidate_white'];k=(i,cw);req(type(cw)is bool and i%len(cpus)==slot and e['cpu']==cpu and e['pair']==starts[i]['id'],'game identity')
   if typ=='game_start':
    req(g is None and k not in allgames and lane_index<len(lane_order)and k==lane_order[lane_index]and e['initial_clocks_ns']==[START,START],'game order')
    b=chess.Board();keys.add(orbit(b))
    for u in starts[i]['history']:b.push(b.parse_uci(u));keys.add(orbit(b))
    req(b.fen(en_passant='fen')==starts[i]['fen']and orbit(b).hex()==starts[i]['feature_orbit'],'root')
    clocks=[START,START];g=dict(key=k,b=b,ply=0,setup_arms=set(),pending_deadline=None,pending_fault=False,last_observed=None,samples=[],raw_buffer=b'',intent=None,sent=None)
    allgames[k]={'result':None,'reason':'UNCLOSED','plies':0};lane_index+=1;continue
   req(g is not None and g['key']==k,'wrong game')
   if typ=='engine_setup':
    req(g['ply']==0 and type(e['candidate'])is bool and e['candidate']not in g['setup_arms'] and 'info string EvalFile loaded: hidden 768'in e['lines'],'engine setup')
    g['setup_arms'].add(e['candidate']);req(e['options']==[x for x in e['lines']if x.startswith('option name ')],'option provenance')
    ident=(e['pid'],e['proc_start_ticks']);req(ident not in engine_ids and e['pgid']==worker_pid and e['affinity']==[cpu],'fresh engine identity/affinity');engine_ids.add(ident)
    expected=['setoption name Threads value 1','setoption name Hash value 64','setoption name OwnBook value false','setoption name Ponder value false','setoption name Move Overhead value 30','setoption name EvalMode value nnue'];cmd=e['sent_options'].splitlines();req(cmd[:6]==expected and len(cmd)==9 and cmd[6].startswith('setoption name EvalFile value ') and cmd[-2:]==['ucinewgame','isready'],'sent settings');net_path=cmd[6].split(' value ',1)[1];
    if sent_net is None:req(sha(pathlib.Path(net_path))==NET,'sent net hash');sent_net=net_path
    req(net_path==sent_net,'sent net path')
    req('uciok'in e['lines'] and 'readyok'in e['lines'],'UCI handshake')
    if opts is None:opts=e['options']
    req(opts==e['options'],'option mismatch');continue
   if typ=='dispatch_intent':
    b=g['b'];req(g['setup_arms']=={True,False} and e['ply']==g['ply'] and e['candidate']==(b.turn==cw) and e['pre_clocks_ns']==clocks and g['intent']is None,'dispatch intent')
    history=' '.join(x.uci()for x in b.move_stack);expected='position startpos moves '+history+'\n'+'go wtime '+str(clocks[0]//1000000)+' btime '+str(clocks[1]//1000000)+' winc 50 binc 50\n'
    req(e['command']==expected and (g['last_observed']is None or e['intent_ns']>=g['last_observed']),'dispatch command/ordering');g['intent']=e;continue
   if typ=='dispatch_sent':
    req(g['intent']is not None and g['sent']is None and e['ply']==g['ply']and e['candidate']==g['intent']['candidate'] and e['start_ns']>=g['intent']['intent_ns'] and e['write_done_ns']>=e['start_ns'] and e['bytes']==len(g['intent']['command'].encode('ascii')),'dispatch sent');g['sent']=e;continue
   if typ=='search_received':
    b=g['b'];req(g['setup_arms']=={True,False}and g['sent']is not None and e['ply']==g['ply']and e['candidate']==(b.turn==cw)and not g['pending_fault']and g['pending_deadline']is None,'received event state')
    lower=g.get('last_received',g['sent']['write_done_ns']);req(type(e['observed_ns'])is int and e['observed_ns']>=lower,'received event time');g['last_received']=e['observed_ns']
    raw=base64.b64decode(e['raw_b64'],validate=True);ss=(g['raw_buffer']+raw).split(b'\n');g['raw_buffer']=ss.pop()
    lines=[x.rstrip(b'\r').decode('utf-8','strict')for x in ss];req(lines==e['lines'],'raw chunk/lines mismatch')
    for line in lines:
     q=b.copy(stack=False)
     if line.startswith('info depth ')and ' pv 'in line:
      for u in line.split(' pv ',1)[1].split():q.push(q.parse_uci(u));keys.add(orbit(q))
     elif line.startswith('bestmove '):q.push(q.parse_uci(line.split()[1]));keys.add(orbit(q))
     g['samples'].append((line,e['observed_ns']))
    continue
   if typ in ('move','deadline','search_fault'):
    b=g['b'];req(g['setup_arms']=={True,False}and e['ply']==g['ply']and e['candidate']==(b.turn==cw)and e['pre_clocks_ns']==clocks and b.outcome(claim_draw=False)is None and g['pending_deadline']is None and not g['pending_fault'] and g['intent']is not None,'ply state')
    turn=0 if b.turn else 1;start=e['start_ns'];obs=e['observed_ns'];req(type(start)is int and type(obs)is int and obs>=start and start<global_end and (g['last_observed']is None or start>=g['last_observed']),'clock monotonic')
    g['last_observed']=obs
    for line in e['lines']:
     if line.startswith('info depth ')and ' pv 'in line:
      q=b.copy(stack=False)
      for u in line.split(' pv ',1)[1].split():q.push(q.parse_uci(u));keys.add(orbit(q))
     elif line.startswith('bestmove '):
      q=b.copy(stack=False);q.push(q.parse_uci(line.split()[1]));keys.add(orbit(q))
    raw_pv=e['lines'];sample_lines=[x[0]for x in g['samples']];req(sample_lines[:len(raw_pv)]==raw_pv,'received journal provenance')
    if typ!='search_fault':req(g['sent']is not None and start==g['sent']['start_ns']and g['sent']['write_done_ns']<=obs,'missing/late sent proof')
    if typ=='search_fault':g['pending_fault']=True;continue
    if typ=='deadline':
     cutoff=min(start+clocks[turn],global_end);req(e['clock_deadline_ns']==start+clocks[turn]and e['lease_deadline_ns']==global_end and obs>=cutoff and obs>=g.get('last_received',g['sent']['write_done_ns']),'deadline arithmetic/receipt ordering')
     req(not any(line.startswith('bestmove ')and t<cutoff for line,t in g['samples']),'timely bestmove before deadline')
     g['pending_deadline']=e;continue
    req(sample_lines==raw_pv and not g['raw_buffer'],'extra/partial output after move');best_times=[t for line,t in g['samples']if line.startswith('bestmove ')];req(len(best_times)==1 and best_times[0]==obs and obs>=g['sent']['write_done_ns'],'bestmove chunk timestamp mismatch');g['samples']=[];g['intent']=None;g['sent']=None;g.pop('last_received',None)
    elapsed=obs-start;req(e['elapsed_ns']==elapsed and elapsed<clocks[turn]and obs<global_end,'late move')
    post=clocks.copy();post[turn]=clocks[turn]-elapsed+INC;req(e['post_clocks_ns']==post,'clock arithmetic');clocks=post
    best=[x for x in e['lines']if x.startswith('bestmove ')];req(len(best)==1 and best[0].split()[1]==e['uci'],'bestmove provenance')
    ts=[T.fullmatch(x)for x in e['lines']if x.startswith('info string ram72 nodes ')];req(len(ts)==1 and ts[0]and ts[0][5]==e['uci']and int(ts[0][6])==768 and int(ts[0][1])>0,'telemetry')
    b.push(b.parse_uci(e['uci']));keys.add(orbit(b));g['ply']+=1;visited+=1;allgames[k]['plies']=g['ply'];continue
   req(typ=='game_end','unknown event')
   r=e['result'];reason=e['reason'];b=g['b'];natural=b.outcome(claim_draw=False)
   if reason in ('CLOCK_FLAG','CLOCK_FLAG_PENDING_REFEREE'):
    deadline=g['pending_deadline'];req(deadline and deadline['clock_deadline_ns']<global_end and deadline['observed_ns']>=deadline['clock_deadline_ns'] and deadline['engine_poll']is None and natural is None,'flag proof')
    sufficient=not b.has_insufficient_material(not b.turn);req((r is None and reason=='CLOCK_FLAG_PENDING_REFEREE')if sufficient else(r=='1/2-1/2'and reason=='CLOCK_FLAG'),'flag result');flags['candidate'if b.turn==cw else'baseline']+=1
    if sufficient:faults['CLOCK_FLAG_PENDING_REFEREE']+=1
   elif r is not None:req(not g['pending_fault'] and not g['samples'] and g['intent']is None and natural and natural.result()==r and natural.termination.name==reason,'natural terminal proof')
   else:
    req(reason in ('PLY_CAP','LEASE_DEADLINE','INFRA_OR_PROTOCOL'),'unrecognized incomplete')
    if reason=='PLY_CAP':req(g['ply']==400 and natural is None,'false ply cap')
    faults[reason]+=1
   req(e['candidate_score']==(None if r is None else outcome_score(r,cw)),'score mismatch')
   allgames[k].update(result=r,reason=reason);g=None
  if not worker_ended:faults['UNCLOSED_LANE']+=1
  if g is not None:faults['UNCLOSED_GAME']+=1
 vals=[];wdl=collections.Counter();penta=collections.Counter();missing=[];groups=collections.defaultdict(list);lanes=collections.defaultdict(list);ledgers=collections.defaultdict(list)
 for i,s in enumerate(starts):
  pair=[allgames.get((i,cw),{})for cw in (True,False)]
  if any(x.get('result')is None for x in pair):missing.append(s['id']);continue
  scores=[outcome_score(x['result'],cw)for x,cw in zip(pair,(True,False))]
  vals.append(sum(scores));penta[str(sum(scores))]+=1;groups[str(s['source_budget'])].append(sum(scores));lanes[str(i%len(cpus))].append(sum(scores));ledgers[s['source_ledger_sha256']].append(sum(scores))
  for v in scores:wdl[{0:'loss',.5:'draw',1:'win'}[v]]+=1
 clean=(receipt['pins_unchanged']and not receipt['surviving_groups']and not receipt.get('forced_groups')and all(x==0 for x in receipt['worker_exitcodes'])and not faults and len(vals)==200)
 req(out.is_dir()and not(out/'report.json').exists()and not(out/'eval-only-orbits.hex').exists(),'fresh strict audit required');salvage_keys=out/'salvage-eval-only-orbits.hex';salvage_receipt=json.loads((out/'salvage-receipt.json').read_text());req(sha(salvage_keys)==salvage_receipt['keys_sha'] and salvage_receipt['source_gid_sha']==SOURCE_GIDS,'salvage receipt pin');keys.update(bytes.fromhex(x)for x in salvage_keys.read_text().splitlines());req(all(len(k)==25 for k in keys),'salvage key length');(out/'eval-only-orbits.hex').write_text(''.join(k.hex()+'\n'for k in sorted(keys)))
 report=dict(scope='EVAL_ONLY',status='COMPLETE_CLEAN'if clean else'INCOMPLETE_OR_UNCLEAN',primary_valid=bool(clean),attempted_games=len(allgames),complete_pairs=len(vals),incomplete_pair_ids=missing,faults=dict(faults),flags=dict(flags),wdl=dict(wdl),penta=dict(penta),actual_plies=visited,eval_only_keys=len(keys),keys_sha=sha(out/'eval-only-orbits.hex'),paired_primary=bootstrap(vals)if clean else None,paired_stratified_budget=bootstrap(vals,groups.values())if clean else None,paired_stratified_lane=bootstrap(vals,lanes.values())if clean else None,by_budget={k:{'pairs':len(v),'score':sum(v)/(2*len(v))}for k,v in groups.items()},by_lane={k:{'pairs':len(v),'score':sum(v)/(2*len(v))}for k,v in lanes.items()},by_source_ledger={k:{'pairs':len(v),'score':sum(v)/(2*len(v))}for k,v in ledgers.items()},notes='External root lease, CPU exclusivity and pressure evidence required independently; no performance claim from unclean run.')
 (out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report))
def salvage(mf,d,out,source_keys,source_gids):
 # Always salvage known legal prefixes even if strict audit fails. Never score here.
 req(sha(mf)==MF and sha(source_keys)==SOURCE_KEYS and sha(source_gids)==SOURCE_GIDS,'salvage pins')
 starts=json.loads(mf.read_text())['starts'];req({int(x)for x in source_gids.read_text().splitlines()}=={s['id']for s in starts},'GID sidecar')
 keys=set(bytes.fromhex(x)for x in source_keys.read_text().splitlines());req(all(len(k)==25 for k in keys),'source orbit')
 source_count=len(keys);bad=collections.Counter();n=0
 def replay(hist):
  b=chess.Board();keys.add(orbit(b))
  for u in hist:
   try:b.push(b.parse_uci(u));keys.add(orbit(b))
   except Exception:bad['illegal_history_tail']+=1;return None
  return b
 def line_keys(b,line):
  if b is None:return
  q=b.copy(stack=False)
  if line.startswith('info depth ')and ' pv 'in line:moves=line.split(' pv ',1)[1].split()
  elif line.startswith('bestmove '):moves=line.split()[1:2]
  else:return
  for u in moves:
   try:q.push(q.parse_uci(u));keys.add(orbit(q))
   except Exception:bad['illegal_PV_tail']+=1;break
 def truncated_lines(raw):
  at=raw.find('"lines":[')
  if at<0:return []
  s=raw[at+9:];out=[];dec=json.JSONDecoder()
  while s:
   s=s.lstrip()
   if not s.startswith('"'):break
   try:x,end=dec.raw_decode(s)
   except Exception:break
   if not isinstance(x,str):break
   out.append(x);s=s[end:].lstrip()
   if not s.startswith(','):break
   s=s[1:]
  return out
 for p in sorted(d.glob('lane-*.jsonl')):
  active=None;current=None;dispatch=None;raw_buffer=b''
  with p.open('rb') as f:
   for raw in f:
    try:e=json.loads(raw)
    except Exception:
     bad['malformed_JSON']+=1
     # Recover complete JSON strings only if identity prefix matches active dispatch.
     text=raw.decode('utf-8','replace')
     if active is not None and dispatch is not None and f'"index":{active[0]},'in text and f'"candidate_white":{str(active[1]).lower()},'in text:
      for l in truncated_lines(text):line_keys(dispatch,l)
     continue
    typ=e.get('event');i=e.get('index');cw=e.get('candidate_white')
    if typ=='game_start':
     if type(i)is not int or not 0<=i<len(starts) or type(cw)is not bool or e.get('pair')!=starts[i]['id']:bad['bad_game_start']+=1;active=None;continue
     active=(i,cw);current=replay(starts[i]['history']);dispatch=None;raw_buffer=b'';n+=1
    elif typ=='dispatch_intent':
     if type(i)is not int or not 0<=i<len(starts)or type(cw)is not bool or e.get('pair')!=starts[i]['id']:bad['bad_dispatch_identity']+=1;continue
     cmd=e.get('command','').splitlines()
     if not cmd or not cmd[0].startswith('position startpos moves '):bad['bad_dispatch_command']+=1;continue
     hist=cmd[0].split()[3:]
     if hist[:len(starts[i]['history'])]!=starts[i]['history']:bad['wrong_dispatch_prefix']+=1;continue
     active=(i,cw);dispatch=replay(hist);current=dispatch.copy()if dispatch else None;raw_buffer=b''
    elif typ in ('search_received','move','deadline','search_fault'):
     if active!=(i,cw):bad['orphan_event']+=1;continue
     b=dispatch or current
     for l in e.get('lines',[]):
      if isinstance(l,str):line_keys(b,l)
     if typ=='search_received':
      try:
       raw=base64.b64decode(e['raw_b64'],validate=True);ss=(raw_buffer+raw).split(b'\n');raw_buffer=ss.pop()
       for ln in ss:line_keys(b,ln.rstrip(b'\r').decode('utf-8','replace'))
      except Exception:bad['raw_decode']+=1
     elif typ=='move':
      if b is not None:
       try:current=b.copy();current.push(current.parse_uci(e['uci']));keys.add(orbit(current))
       except Exception:bad['illegal_played_move']+=1;current=None
      dispatch=None;raw_buffer=b''
    elif typ=='game_end':active=None;dispatch=None;current=None
 out.mkdir(exist_ok=False)
 (out/'salvage-eval-only-orbits.hex').write_text(''.join(k.hex()+'\n'for k in sorted(keys)))
 receipt=dict(scope='EVAL_ONLY',source_keys=source_count,all_recovered_keys=len(keys),games_started=n,issues=dict(bad),keys_sha=sha(out/'salvage-eval-only-orbits.hex'),source_gid_sha=SOURCE_GIDS,notes='Protect all original source games, all recovered legal histories/PV prefixes; malformed or unobserved interruption may still have missing keys; no training/score clearance from salvage.')
 (out/'salvage-receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
 return receipt
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('manifest','run','out','source-keys','source-gids'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 a=p.parse_args();salvage(a.manifest,a.run,a.out,a.source_keys,a.source_gids)
 try:audit(a.manifest,a.run,a.out)
 except Exception as x:
  (a.out/'strict-failure.json').write_text(json.dumps({'primary_valid':False,'error':repr(x),'notes':'Salvage preserved; no score or training clearance.'},indent=2)+'\n');raise

