#!/usr/bin/env python3
"""E075 prospective opening freeze and strict postgame validation; no engine calls."""
import argparse, ast, collections, hashlib, io, json, os, random, struct, sys
from pathlib import Path
import chess, chess.pgn
B=Path.cwd(); D=B/'day25-expansion'; RUN='AG07-E075-PANEL-20261225T1950Z'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'))
from opening_keys import digest
def ck(x,msg):
 if not x: raise ValueError(msg)
def sha(f):
 with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def enc(q):return json.dumps(q,sort_keys=True,separators=(',',':'))+'\n'
def u64(s):return int.from_bytes(bytes.fromhex(s)[:8],'little')
def pathkey(moves,fen=chess.STARTING_FEN):
 return hashlib.sha256((fen+'|'+','.join(moves)).encode()).hexdigest()
def space():
 if os.statvfs(B).f_bavail*os.statvfs(B).f_frsize < 1610612736:raise RuntimeError('1.5GiB safety floor')
def replay(moves,b=None):
 b=b or chess.Board();ks=[]
 for m in moves:
  mm=chess.Move.from_uci(m);ck(mm in b.legal_moves,'illegal history');b.push(mm)
  if b.ply()>=10:ks.append(digest(b))
 return b,ks
def natural(b,m):
 p=b.piece_type_at(m.from_square)
 return not b.gives_check(m) and (b.is_capture(m) or b.is_castling(m) or (p in (chess.KNIGHT,chess.BISHOP) and chess.square_rank(m.from_square) in (0,7)) or (p==chess.PAWN and chess.square_file(m.to_square) in (2,3,4,5)))
def propose():
 tree=ast.parse((D/'cont4-gen13/openings.py').read_text()); fs=[]
 for n in tree.body:
  if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='families' for t in n.targets):fs+=ast.literal_eval(n.value)
  if isinstance(n,ast.AugAssign) and isinstance(n.target,ast.Name) and n.target.id=='families':fs+=ast.literal_eval(n.value)
 fs=list(dict.fromkeys(fs));rng=random.Random(202612251950075); rows=[]
 for q in range(32):
  fams=fs.copy();rng.shuffle(fams)
  for fam in fams:
   b=chess.Board();ms=[];ks=[]
   for san in fam.split():
    m=b.parse_san(san);b.push(m);ms.append(m.uci())
   while len(ms)<12:
    pool=sorted((m for m in b.legal_moves if natural(b,m)),key=lambda m:m.uci())
    if not pool:break
    m=rng.choice(pool);b.push(m);ms.append(m.uci())
    if len(ms)>=10:ks.append(digest(b))
   if len(ms)==12 and len(set(ks))==3 and not b.is_check() and not b.is_game_over():
    rows.append({'family':fam,'moves_uci':ms,'suffix_keys':ks,'fen':b.fen(en_passant='fen')})
 return rows
def corpus(target,paths,skip=()):
 """Scan exact known u64 and available local path sources only; memory proportional to target."""
 plan=json.load((D/'fresh-pilot/OPENINGS-PLAN.json').open())
 known=plan['known_lists']; expected=plan['prior_source_hashes']; h={};hit=set();phit=set();stats=collections.Counter(); wanted={u64(x) for x in target}
 def mark(k):
  if k in target:hit.add(k)
 def scanmoves(ms,b=None):
  b=b or chess.Board();start=b.fen();p=[]
  if b.ply()>=10:mark(digest(b))
  for m in ms:
   ck(m in b.legal_moves,'prior invalid move');p.append(m.uci());b.push(m);stats['prior_plies']+=1
   if b.ply()>=10 or start!=chess.STARTING_FEN:mark(digest(b))
  k=pathkey(p,start)
  if k in paths:phit.add(k)
  stats['prior_games']+=1
 for f,chk in sorted(known.items()):
  p=B/f;ck(sha(p)==chk,'known digest SHA '+f);h[f]=chk
  with p.open('rb') as inp:
   while chunk:=inp.read(524288):
    for (v,) in struct.iter_unpack('<Q',chunk):
     if v in wanted:
      for k in target:
       if u64(k)==v:hit.add(k)
     stats['digest_entries']+=1
  space()
 files=set(B/f for f in expected)
 files|=set(D.glob('**/*.pgn'))|set(D.glob('**/openings.tsv'))|set(D.glob('**/*-openings.jsonl'))
 files|={B/'compute-coordinator-20261225/BT-B-002/games.pgn',B/'compute-coordinator-20261225/BT-B-002/openings.tsv'};files|=set((B/'compute-coordinator-20261225/BT-A-019/raw').glob('*.jsonl'))
 files|={D/'fresh80k/MATCHED-FRESH80K-ROWS.jsonl',D/'fresh-pilot/FROZEN-ROWS.jsonl',D/'fresh-pilot/COMPLETE-GAMES.jsonl',D/'fresh-pilot/MATCHED-ROWS.jsonl'}
 for p in sorted(files):
  if p.resolve() in {x.resolve() for x in skip} or p.is_symlink() or ('agent07-testing' in p.parts and p.suffix!='.pgn'):continue
  name=str(p.relative_to(B));h[name]=sha(p)
  if name in expected:ck(h[name]==expected[name],'prior SHA '+name)
  if p.suffix.lower()=='.pgn':
   with p.open() as inp:
    while (g:=chess.pgn.read_game(inp)) is not None:
     ck(not g.errors,'PGN parse '+name);scanmoves(g.mainline_moves(),g.board())
   stats['pgn_files']+=1
  elif p.suffix=='.tsv':
   for l in p.open():
    if not l.strip():continue
    cols=l.rstrip().split('\t');b=chess.Board(cols[-2]);mark(digest(b));r,ks=replay(cols[-1].split());ck(r.fen()==b.fen(),'panel fen '+name)
    for k in ks:mark(k)
  elif p.suffix=='.jsonl':
   for l in p.open():
    q=json.loads(l)
    if 'BT-A-019' in name:
     for txt in q['pgn']:
      g=chess.pgn.read_game(io.StringIO(txt));ck(not g.errors,'historical embedded PGN');scanmoves(g.mainline_moves(),g.board())
    for k in q.get('suffix_keys',[]):mark(k)
    for k in ('network_symmetry_sha256','canonical_sha256','opening_key'):
     if q.get(k):mark(q[k])
    if name.endswith('COMPLETE-GAMES.jsonl'):scanmoves((chess.Move.from_uci(m) for m in q['moves']))
  else:raise ValueError('unsupported exclusion '+name)
  space()
 return hit,phit,h,dict(stats),plan['missing']
def select(rows,hit,counts=None):
 counts=counts or [(stage,seed,contrast,64 if stage=='node' else 128) for stage in ('node','time') for seed in (79,83) for contrast in ('rank25-vs-rank0','rank25-vs-Gen13')]
 used=set();panels={};remaining=rows.copy();rng=random.Random(202612251950076)
 for stage,seed,contrast,n in counts:
  name=f'{stage}-seed{seed}-{contrast}';selected=[];fc=collections.Counter()
  while len(selected)<n:
   eligible=[r for r in remaining if not set(r['suffix_keys'])&(used|hit)]
   ck(eligible,'insufficient candidates')
   # least-used family balance, stable deterministic tie order from original randomized proposal.
   r=min(eligible,key=lambda a:fc[a['family']]);remaining.remove(r);fc[r['family']]+=1;used.update(r['suffix_keys'])
   selected.append(dict(r,panel=name,index=len(selected)))
  rng.shuffle(selected)
  for i,r in enumerate(selected):r['index']=i
  panels[name]=selected
 return panels
def validate_panels(panels):
 ks=set(); paths=set()
 for name,rows in panels.items():
  for i,r in enumerate(rows):
   ck(r['panel']==name and r['index']==i,'manifest identity')
   b,k=replay(r['moves_uci']);ck(len(k)==3 and k==r['suffix_keys'] and len(r['moves_uci'])==12 and b.fen(en_passant='fen')==r['fen'],'exact legal panel replay')
   ck(not ks.intersection(k),'duplicate suffix');ks.update(k);p=pathkey(r['moves_uci']);ck(p not in paths,'duplicate opening path');paths.add(p)
 return len(ks)
def write_local(out,panels,receipt):
 space();ck(not out.exists(),'refusing to overwrite');out.mkdir()
 for k,r in panels.items():(out/(k+'.jsonl')).write_text(''.join(map(enc,r)))
 (out/'RECEIPT.json').write_text(enc(receipt));space()
def freeze(out=None):
 space();rows=propose();target={k for r in rows for k in r['suffix_keys']};print('candidate pool',len(rows),len(target),file=sys.stderr,flush=True)
 hit,_,h,stats,missing=corpus(target,set());print('corpus done',stats,len(hit),file=sys.stderr,flush=True)
 panels=select(rows,hit);n=validate_panels(panels)
 receipt={'run':RUN,'status':'PREFROZEN_RESEARCH_ONLY','prospective_outcomes_seen':False,'counts':{k:len(v) for k,v in panels.items()},'panel_sha256':{k:hashlib.sha256(''.join(map(enc,v)).encode()).hexdigest() for k,v in panels.items()},'suffix_keys_unique':n,'known_overlap_selected':0,'proposal_pool':len(rows),'proposal_conflicts':len(hit),'prior_source_sha256':h,'prior_stats':stats,'missing_exclusions':missing,'no_games_started':True,'champion_approved':False,'local_files_written':bool(out)}
 if out:write_local(out,panels,receipt)
 print(enc(receipt),end='',flush=True)
def assess(panels,pgns,candidate):
 validate_panels(panels);byopening={tuple(r['moves_uci']):(name,r['index']) for name,rows in panels.items() for r in rows}
 pairs=collections.defaultdict(list);samples=[];target=set();paths=set()
 for p in pgns:
  with p.open() as f:
   while (g:=chess.pgn.read_game(f)) is not None:
    ck(not g.errors and g.board().fen()==chess.STARTING_FEN,'bad PGN');ms=[m.uci() for m in g.mainline_moves()]
    pair=byopening.get(tuple(ms[:12]));ck(pair is not None,'unregistered opening')
    cw=g.headers['White']==candidate;ck(cw!=(g.headers['Black']==candidate),'wrong candidate')
    b,ks=replay(ms);pk=pathkey(ms);score={'1-0':float(cw),'0-1':float(not cw),'1/2-1/2':.5,'*':None}[g.headers['Result']]
    # Engine time forfeits need independent clock receipt; fail closed here.
    o=b.outcome(claim_draw=False)
    valid=score is not None and ((o and o.result()==g.headers['Result']) or (score==.5 and g.headers.get('Termination')=='THREEFOLD_REPETITION' and b.can_claim_threefold_repetition()) or (score==.5 and g.headers.get('Termination')=='FIFTY_MOVES' and b.can_claim_fifty_moves()))
    x=(pair,cw,pk,ks,score,bool(valid));pairs[pair].append(x);samples.append(x);target.update(ks);paths.add(pk)
 hit,phit,h,stats,missing=corpus(target,paths,skip=tuple(pgns))
 # Cross-game transposition overlap after opening: not within intentional same-opening pair; all other pairs excluded.
 owner=collections.defaultdict(set);pathowner=collections.defaultdict(list)
 for pair,cw,pk,ks,score,valid in samples:
  for k in ks:owner[k].add(pair)
  pathowner[pk].append(pair)
 cross={p for ps in owner.values() if len(ps)>1 for p in ps}
 dup={p for ps in pathowner.values() if len(ps)>1 for p in ps}
 report={}
 for name,rows in panels.items():
  strict=[];excluded=collections.Counter();bounds=[]
  for r in rows:
   pair=(name,r['index']);g=pairs[pair];why=[]
   if len(g)!=2 or len({x[1] for x in g})!=2:why.append('incomplete_or_wrong_color')
   if pair in dup:why.append('duplicate_exact_path')
   if pair in cross:why.append('cross_pair_suffix')
   if any(x[2] in phit or set(x[3])&hit for x in g):why.append('known_prior_overlap')
   if any(not x[5] for x in g):why.append('censored_or_unverified_termination')
   if why:excluded.update(why);bounds.append([0.,1.])
   else:v=sum(x[4] for x in g)/2;strict.append(v);bounds.append([v,v])
  def ci(values,side):
   if not values:return None
   rng=random.Random(202612251950077);n=len(values);a=sorted(sum(rng.choice(values) for _ in range(n))/n for _ in range(10000));return a[250 if side==0 else 9749]
  report[name]={'planned_pairs':len(rows),'strict_pairs':len(strict),'strict_penta':[strict.count(i/4) for i in range(5)],'strict_score':sum(strict)/len(strict) if strict else None,'strict_CI95':[ci(strict,0),ci(strict,1)],'conservative_CI95':[ci([x[0] for x in bounds],0),ci([x[1] for x in bounds],1)],'exclusions_nonexclusive':dict(excluded)}
 return {'run':RUN,'panels':report,'prior_stats':stats,'missing_exclusions':missing,'clock_and_node_gate_external_required':True}
def selftest():
 rows=propose();p=select(rows,set(),[('node',79,'rank25-vs-rank0',2),('time',83,'rank25-vs-Gen13',2)])
 ck(validate_panels(p)==12,'suffix count');q=json.loads(json.dumps(p));k=list(q);q[k[1]][0]=dict(q[k[0]][0],panel=k[1],index=0)
 try:validate_panels(q)
 except ValueError:pass
 else:raise AssertionError('duplicate accepted')
 print('synthetic freeze 4 pairs, 12 suffixes, replay and duplicate rejection PASS')
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--freeze',action='store_true');a.add_argument('--out',type=Path);a.add_argument('--selftest',action='store_true');a.add_argument('--assess',type=Path);a.add_argument('--candidate');a.add_argument('--pgn',type=Path,nargs='+');a.add_argument('--panels',nargs='+');x=a.parse_args()
 if x.selftest:selftest()
 elif x.freeze:freeze(x.out)
 elif x.assess:
  ck(x.candidate and x.pgn and x.panels,'explicit candidate, PGN, panels')
  r=json.load((x.assess/'RECEIPT.json').open());p={}
  for n in x.panels:
   f=x.assess/(n+'.jsonl');ck(sha(f)==r['panel_sha256'][n],'frozen panel SHA');p[n]=[json.loads(l)for l in f.open()]
  print(enc(assess(p,x.pgn,x.candidate)))
 else:a.error('pick a mode')
