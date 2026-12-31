"""TeacherXL EVAL-only protocol helpers; no engine launcher. Root owns all side effects.
Actual execution requires a fresh pinned lease and process exclusion; synthetic tests only here.
"""
import collections,hashlib,json,os,pathlib,re,shutil
import chess
from verify_night_selfplay import orbit,phase
STATUS='TEACHERXL_EVAL_ONLY_NO_TRAINING'
HARD_RESERVE=3*1024**3
BUDGETS=(10000,100000,1000000);GAME_BUDGET=5000;GAMES=16

def need(ok,msg):
 if not ok: raise RuntimeError(msg)
def sha(p):
 with pathlib.Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def digest(x):return hashlib.sha256(canon(x)).hexdigest()
def fsync_dir(p):
 fd=os.open(str(p),os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def immutable(p,x):
 p=pathlib.Path(p);need(not p.exists(),'immutable checkpoint exists');tmp=p.with_name(p.name+'.pending');need(not tmp.exists(),'pending checkpoint exists')
 with tmp.open('xb') as f:f.write(canon(x));f.flush();os.fsync(f.fileno())
 os.link(tmp,p);fsync_dir(p.parent);tmp.unlink();fsync_dir(p.parent);return sha(p)
def jread(p):return json.loads(pathlib.Path(p).read_text())
def replay_prefix(moves):
 b=chess.Board();keys=[orbit(b).hex()]
 for u in moves:
  need(b.outcome(claim_draw=False) is None,'prefix after automatic terminal');b.push(b.parse_uci(u));keys.append(orbit(b).hex())
 return b,keys

def root_check(row,known,prior,excluded_gids,used_gids,used_orbits):
 """known/prior callable accepts canonical key bytes. Whole source GIDs never reused."""
 g=row['gid'];need(type(g)is int and 0<=g<2**32 and g>>28!=12 and g not in excluded_gids and g not in used_gids,'source GID unavailable')
 need(isinstance(row['prefix'],list) and len(row['prefix'])>=12,'full legal own history required');b,keys=replay_prefix(row['prefix']);k=keys[-1]
 need(b.fen()==row['fen'] and k==row['feature_orbit'] and k not in used_orbits,'root identity mismatch/reuse')
 need(b.outcome(claim_draw=False) is None and not b.is_check(),'root terminal/check');need(abs(row['own_root_cp'])<=600,'proxy root cp filter')
 need(not any(known(bytes.fromhex(t)) or prior(bytes.fromhex(t)) for t in keys[12:]),'root or prefix intersects known/prior retained set')
 ph=phase(b);need(ph in ('mid','end'),'opening/phase root not eligible')
 return dict(source_gid=g,feature_orbit=k,fen=row['fen'],prefix=row['prefix'],phase=ph,source_row_sha=digest(row),proxy_cp=row['own_root_cp'])

def check_plan(plan,forbidden_gids,known,prior):
 """Plan fully pinned before first query; all 16 game GIDs and source/root identities withheld up front."""
 need(plan['status']==STATUS and plan['root_target']<=2000 and 0<len(plan['roots'])<=plan['root_target'],'bounded EVAL-only plan')
 allg=set();orbs=set();source=set();needed={'known_union_sha','prior_inventory_sha','prior_digest_sha','source_inventory_sha','whole_gid_inventory_sha','engine_sha','net_sha','lease_sha'}
 need(needed<=set(plan) and all(re.fullmatch('[0-9a-f]{64}',plan[k]) for k in needed),'missing pinned plan identity')
 for i,r in enumerate(plan['roots']):
  need(r['index']==i and r['source_gid'] not in forbidden_gids and r['source_gid'] not in source and r['source_gid'] not in allg,'source reuse');g=r['source_gid'];need(type(g)is int and 0<=g<2**32 and g>>28!=12,'source GID bounds');source.add(g)
  b,k=replay_prefix(r['prefix']);need(len(r['prefix'])>=12 and b.fen()==r['fen'] and k[-1]==r['feature_orbit'] and k[-1] not in orbs and phase(b)==r['phase'] in ('mid','end') and not b.is_check() and b.outcome(claim_draw=False) is None,'bad reserved root');orbs.add(k[-1]);need(not any(known(bytes.fromhex(x)) or prior(bytes.fromhex(x)) for x in k[12:]),'reserved root/prefix overlap')
  need(len(r['game_gids'])==GAMES and len(set(r['game_gids']))==GAMES,'game GID count');need(len(r['random_seeds'])==GAMES and len(set(r['random_seeds']))==GAMES,'per-game seeds')
  for x in r['game_gids']:
   need(type(x)is int and 0<=x<2**32 and x>>28!=12 and x not in forbidden_gids and x not in allg and x not in source,'new game GID unavailable');allg.add(x)
 need(not (allg&source),'game/source collision');return dict(reserved_gids=sorted(allg|source),reserved_root_orbits=sorted(orbs),phase_counts=dict(collections.Counter(r['phase'] for r in plan['roots'])))

def validate_labels(r,labels):
 need(len(labels)==3 and [x['budget'] for x in labels]==list(BUDGETS),'cold label budget sequence')
 for l in labels:
  need(l['feature_orbit']==r['feature_orbit'] and l['cold'] is True and l['history'] is False and l['threads']==1 and l['bound']=='exact' and l['engine_exit_verified'] is True,'cold label protocol')
  need(type(l['cp']) is int and l.get('mate') is None and l['nodes'] in (l['budget'],l['budget']+1),'native budget/CP proof')
 need(abs(labels[0]['cp'])<=600,'cold 10k root CP exclusion')

def validate_game(r,game,i):
 need(game['gid']==r['game_gids'][i] and game['seed']==r['random_seeds'][i] and game['budget']==GAME_BUDGET and game['engine_exit_verified'] is True,'game identity/budget')
 b,keys=replay_prefix(r['prefix']);need(game['prefix']==r['prefix'] and game['variation_method']=='SEEDED_OWN_ENGINE_FIRST_TWO_PLIES_ONLY' and game.get('optional_claims')=='not_claimed','history or variation protocol')
 for j,move in enumerate(game['moves']):
  need(b.outcome(claim_draw=False) is None,'move after terminal')
  nodes=move['nodes'];need(type(nodes)is int and 0<nodes<=GAME_BUDGET+1 and move['variant_random']==(j<2),'per-iteration native budget/variation mismatch')
  if nodes<GAME_BUDGET:need((move.get('early_stop')=='SINGLE_LEGAL' and b.legal_moves.count()==1) or (move.get('early_stop')=='PROVEN_MATE' and type(move.get('mate'))is int and move['mate']!=0),'unexplained early node stop')
  u=move['uci']
  if j<2:
   cs=move['candidates'];need(1<=len(cs)<=3 and len(set(x['uci'] for x in cs))==len(cs) and all(type(x['score'])is int and b.parse_uci(x['uci']) in b.legal_moves for x in cs) and [x['score'] for x in cs]==sorted((x['score'] for x in cs),reverse=True) and move['bestmove']==cs[0]['uci'],'invalid variation candidates')
   near=[x['uci'] for x in cs if x['score']>=cs[0]['score']-50];h=hashlib.sha256(f"teacherxl:{game['seed']}:{j}".encode()).digest();need(u==near[int.from_bytes(h[:8],'little')%len(near)],'variation seed/selection mismatch')
  else:need(u==move['bestmove'],'post-variation move not bestmove')
  b.push(b.parse_uci(u));keys.append(orbit(b).hex())
 o=b.outcome(claim_draw=False);need(o is not None and game['result']==o.result() and game['termination']==o.termination.name,'not genuine automatic-rule result')
 return set(keys),o.result()

def validate_complete(r,labels,games):
 validate_labels(r,labels);need(len(games)==GAMES,'root incomplete');keys=set();wdl=collections.Counter();
 for i,g in enumerate(games):
  k,result=validate_game(r,g,i);keys.update(k);wdl[result]+=1
 return dict(status=STATUS,source_gid=r['source_gid'],root=r['feature_orbit'],root_index=r['index'],labels_sha=digest(labels),game_sha=[digest(g) for g in games],result_white=dict(wdl),observed_orbits=sorted(keys),all_game_gids=r['game_gids'],game_count=GAMES)

def classify(directory,plan):
 """Read-only classifier, never relaunch. Root must separately verify no old processes.
 Pending or incomplete roots consume entire reservation; complete receipts independently replay.
 """
 d=pathlib.Path(directory);result=[]
 for r in plan['roots']:
  a=d/f"root-{r['index']:05d}";st=a/'START.json';cm=a/'COMPLETE.json'
  if not a.exists():result.append((r['index'],'NOT_STARTED'));continue
  if not st.is_file() or jread(st)!=dict(status=STATUS,plan_sha=digest(plan),root_sha=digest(r)):
   result.append((r['index'],'AMBIGUOUS_HOLD_ENTIRE_RESERVATION'));continue
  if not cm.is_file():result.append((r['index'],'PARTIAL_HOLD_ENTIRE_RESERVATION'));continue
  try:
   labels=jread(a/'labels.json');games=[jread(a/f'game-{i:02d}.json') for i in range(GAMES)];receipt=validate_complete(r,labels,games)
   need(jread(cm)==receipt,'receipt mismatch')
  except (RuntimeError,ValueError,KeyError,FileNotFoundError):result.append((r['index'],'INVALID_HOLD_ENTIRE_RESERVATION'));continue
  result.append((r['index'],'COMPLETE_REPLAY_VERIFIED'))
 return result

def storage_gate(free_bytes,root_count,pilot_upper_bytes,metadata_bytes=64*1024**2):
 need(type(root_count)is int and root_count>=1 and type(pilot_upper_bytes)is int and pilot_upper_bytes>0,'measured upper bound required');return free_bytes>=HARD_RESERVE+root_count*pilot_upper_bytes+metadata_bytes
