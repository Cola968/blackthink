import pathlib as p,csv,json,hashlib,collections,random,statistics,math,io,chess,chess.pgn
D=p.Path('/workspace/scratch/972cfbcc380e/day25-expansion')
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
elo=lambda x:400*math.log10(x/(1-x))
def stat(pairs,N,seed,loidx,hiidx):
 lo=[sum(x if x is not None else 0 for x in pairs[i])/2 for i in range(64)]
 hi=[sum(x if x is not None else 1 for x in pairs[i])/2 for i in range(64)]
 R=random.Random(seed);lbs=[];ubs=[]
 for _ in range(N):
  k=R.choices(range(64),k=64);lbs.append(sum(lo[i]for i in k)/64);ubs.append(sum(hi[i]for i in k)/64)
 return [elo((sum(lo)+sum(hi))/128),elo(sorted(lbs)[loidx]),elo(sorted(ubs)[hiidx])]
F=D/'lmr-frac-gen13';T=D/'lmr-frac-timed'
def check_manifest(F,name):
 a=[]
 for line in (F/name).read_text().splitlines():
  h,f=line.split(maxsplit=1);assert sha(F/f)==h,(name,f);a.append(f)
 return len(a)
print('manifest files',check_manifest(F,'SHA256SUMS'),check_manifest(T,'SHA256SUMS'),check_manifest(T,'RESUME-82-SHA256SUMS'))
pans=[[l.split('\t')for l in (x/'openings.tsv').read_text().splitlines()]for x in (F,T)]
assert all(len(p)==len(set(f for f,h in p))==64 for p in pans)
print('unique panel overlap',len(set(f for f,h in pans[0])&set(f for f,h in pans[1])))
frows=list(csv.DictReader((F/'actual.games.tsv').open(),delimiter='\t'));mvs=collections.defaultdict(list)
for r in csv.DictReader((F/'actual.moves.tsv').open(),delimiter='\t'):mvs[(int(r['pair']),int(r['candidate_color']))].append(r)
fpaths=[];fpairs=collections.defaultdict(list);counts=collections.Counter();nodes=[0,0];counters=[collections.Counter(),collections.Counter()];seen=set()
with (F/'actual.pgn').open() as pgn:
 for g in frows:
  i=int(g['pair']);cw=g['candidate_color']=='white';key=(i,int(not cw));assert key not in seen;seen.add(key)
  fen,h=pans[0][i];assert (g['opening_fen'],g['opening'])==(fen,h)
  b=chess.Board()
  for u in h.split():b.push_uci(u)
  assert b.fen(en_passant='fen')==fen
  rs=mvs.pop(key);assert len(rs)==int(g['plies']);gs=[0,0]
  for j,r in enumerate(rs):
   assert r['fen']==b.fen(en_passant='fen') and int(r['ply'])==j
   arm=int(r['candidate']);assert arm==int(b.turn==cw);n=int(r['nodes']);assert 0<n<=10000 and int(r['depth'])>0
   gs[arm]+=n;nodes[arm]+=n
   for k in ('lmr_eligible','lmr_lower','lmr_higher'):counters[arm][k]+=int(r[k])
   b.push_uci(r['move'])
  assert gs==[int(g['control_nodes']),int(g['candidate_nodes'])]
  t=g['termination'];s=None if g['result_candidate']=='*'else float(g['result_candidate'])
  if t=='mate':assert b.is_checkmate() and s==float(b.turn!=cw)
  elif t=='insufficient':assert b.is_insufficient_material()and s==.5
  elif t=='threefold':assert b.is_repetition(3)and s==.5
  elif t=='50move':assert b.is_fifty_moves()and s==.5
  elif t=='stalemate':assert b.is_stalemate()and s==.5
  elif t=='cap':assert len(rs)==300 and s is None and not b.is_game_over()
  else:raise ValueError(t)
  pg=chess.pgn.read_game(pgn);assert pg and not pg.errors and list(pg.mainline_moves())==b.move_stack
  fpaths.append(tuple(b.move_stack));fpairs[i].append(s);counts[s]+=1
 assert chess.pgn.read_game(pgn) is None
assert not mvs and len(seen)==128 and all(len(x)==2 for x in fpairs.values())
fstat=stat(fpairs,20000,202612251556,499,19499);print('E023 raw',dict(counts),'nodes',nodes,'plies',sum(len(x)-8 for x in fpaths),'paths',len(set(fpaths)),'counters',counters,'EloCI',fstat)
fr=json.loads((F/'REPORT.json').read_text());assert [counts[1],counts[.5],counts[0]]==fr['WDL'] and counts[None]==fr['censored'] and all(abs(x-y)<1e-10 for x,y in zip(fstat,[fr['candidate_elo_mid'],*fr['paired_bootstrap95']]))
par=json.loads((F/'PARITY.json').read_text());assert len(par['results'])==24
for a in par['results']:
 x,y=a['base'],a['off'];assert x[:5]+x[7:]==y[:5]+y[7:] and x[1]=='50000'and x[7]=='0'
 b=chess.Board(a['fen'])
 assert x[4]==x[10]
 for u in x[10:]:b.push_uci(u)
print('E023 OFF parity 24 legal PVs; comparison excludes CPU and wall ns only')
tr=json.loads((T/'REPORT.json').read_text());assert len(tr['record_sha256'])==128
tpairs=collections.defaultdict(list);tc=collections.Counter();paths=[];clocksn=0;elapsed=0;forfeits=0
for i in range(64):
 for cw in (True,False):
  f=T/'games'/f'{i:03d}-{int(cw)}.json';assert sha(f)==tr['record_sha256'][f.name]
  a=json.loads(f.read_text());assert a['pair']==i and a['candidate_white']==cw and a['panel_sha256']==sha(T/'openings.tsv')
  pg=chess.pgn.read_game(io.StringIO(a['pgn']));assert pg and not pg.errors and pg.headers['Result']==a['result'];mvs=list(pg.mainline_moves())
  fen,h=pans[1][i];assert ' '.join(x.uci()for x in mvs[:8])==h
  b=chess.Board()
  for m in mvs[:8]:assert m in b.legal_moves;b.push(m)
  assert b.fen(en_passant='fen')==fen
  cl={True:3.,False:3.}
  for j,r in enumerate(a['moves']):
   z=b.turn;assert r['white']==z and abs(r['clock_before']-cl[z])<1e-8 and 0<=r['elapsed_s']<=cl[z]
   m=mvs[j+8];assert r['move']==m.uci()and m in b.legal_moves
   cl[z]+=.03-r['elapsed_s'];assert abs(r['clock_after']-cl[z])<1e-8
   b.push(m);elapsed+=r['elapsed_s'];clocksn+=1
  assert len(a['moves'])==len(mvs)-8
  out=b.outcome(claim_draw=True);s=a['score']
  if a['termination']=='PLY_CAP':assert len(a['moves'])==300 and out is None and s is None
  else:assert out and out.result()==a['result'] and s==(.5 if out.winner is None else float(out.winner==cw))
  tpairs[i].append(s);tc[s]+=1;paths.append(tuple(mvs))
tstat=stat(tpairs,10000,202612251617,250,9749);print('E024 raw',dict(tc),'legal plies',sum(map(len,paths)),'unique paths',len(set(paths)),'clock records',clocksn,'elapsed',elapsed,'EloCI',tstat)
assert [tc[1],tc[.5],tc[0]]==tr['WDL'] and tc[None]==tr['caps'] and all(abs(x-y)<1e-10 for x,y in zip(tstat,[tr['candidate_elo_mid'],*tr['paired_bootstrap95']]))
B=D.parents[0]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13'
print('exact original release binary and net',sha(B/'blackthink'),sha(B/'blackthink.bnn'))
print('E023 report SHA',sha(F/'REPORT.json'),'E024 report SHA',sha(T/'REPORT.json'))
