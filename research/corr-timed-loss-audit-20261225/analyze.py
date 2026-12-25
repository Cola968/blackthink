"""Own unsealed E013 timed loss/draw technical diagnosis; no historical state reconstruction or training."""
import pathlib,json,hashlib,random,io,sys,chess,chess.pgn,chess.engine,statistics,collections
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1];sys.path.insert(0,str(P.parent/'loss'));from analyze import opts,context,gap
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest();root=P.parent/'corr-pawn-timed';report=json.loads((root/'REPORT.json').read_text());assert sha(root/'REPORT.json')=='6c48259788a92f6cceced8280569a2e0d7043722853eea92ad7cedf8adb65f20';files=[]
for f in sorted((root/'games').glob('*.json')):
 assert sha(f)==report['record_sha256'][f.name];d=json.loads(f.read_text());d['file']=f.name;files.append(d)
assert len(files)==128;rng=random.Random(202612251543);used=set();sample=[]
for arm in ('A','B'):
 for colour in (True,False):
  pool=[d for d in files if d['score']==(0 if arm=='B'else 1) and (d['candidate_white'] if arm=='B' else not d['candidate_white'])==colour];rng.shuffle(pool);chosen=[]
  for d in pool:
   if d['pair']in used:continue
   used.add(d['pair']);chosen.append(d)
   if len(chosen)==4:break
  assert len(chosen)==4,(arm,colour,len(chosen));sample +=[{'arm':arm,'white':colour,'stratum':'loss','record':d}for d in chosen]
for arm in ('A','B'):
 for colour in (True,False):
  pool=[d for d in files if d['score']==.5 and (d['candidate_white'] if arm=='B'else not d['candidate_white'])==colour];rng.shuffle(pool);chosen=[]
  for d in pool:
   if d['pair']in used:continue
   used.add(d['pair']);chosen.append(d)
   if len(chosen)==2:break
  assert len(chosen)==2,(arm,colour,len(chosen));sample +=[{'arm':arm,'white':colour,'stratum':'draw','record':d}for d in chosen]
assert len(sample)==len(used)==24
(P/'SAMPLE.json').write_text(json.dumps([{**{k:v for k,v in x.items()if k!='record'},'file':x['record']['file'],'sha256':report['record_sha256'][x['record']['file']],'opening_pair':x['record']['pair']}for x in sample],indent=2)+'\n')
binary=P.parent/'corr-trend/blackthink-0-actual';net=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert sha(binary)=='4adbf711273c762c11e862881b05feff3d9ff749c65b0930ac5a52edcc39f8b6';assert sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
eng=[chess.engine.SimpleEngine.popen_uci(str(binary))for _ in range(2)]
for i,e in enumerate(eng):e.configure({**opts,'EvalFile':str(net),'CorrHist':i,'CorrHistMode':1})
def analyze(a,b,n,move=None):
 r=eng[a].analyse(b,chess.engine.Limit(nodes=n),game=object(),root_moves=[move]if move else None);assert 0<r['nodes']<=n;score=r['score'].pov(b.turn);pv=r.get('pv',[]);assert pv and pv[0]in b.legal_moves
 return {'arm':a,'limit':n,'root':move.uci()if move else None,'cp':score.score(),'mate':score.mate(),'metric':score.score(mate_score=100000),'depth':r['depth'],'nodes':r['nodes'],'pv':[m.uci()for m in pv],'bound':bool(r.get('lowerbound')or r.get('upperbound'))}
boards={};shallow=[];deep=[]
try:
 for x in sample:
  d=x['record'];g=chess.pgn.read_game(io.StringIO(d['pgn']));assert g and not g.errors;b=g.board();dec=[]
  for m in g.mainline_moves():
   if b.ply()>=8 and b.turn==x['white'] and b.legal_moves.count()>1:dec.append((b.copy(),m))
   b.push(m)
  if len(dec)<12:indices=range(len(dec))
  else:indices=[i*(len(dec)-1)//11 for i in range(12)]
  selects=[]
  for i in indices:
   b,m=dec[i];free=analyze(0,b,10000);actual=free if free['pv'][0]==m.uci()else analyze(0,b,10000,m);key=f'{d["file"]}:{b.ply()}';row={'id':key,'file':d['file'],'arm':x['arm'],'stratum':x['stratum'],'white':x['white'],'ply':b.ply(),'played':m.uci(),'fen':b.fen(),'context':context(b,m),'shallowA':free,'playedA':actual,'gapA':gap(free,actual)};shallow.append(row);boards[key]=(b.copy(),m);selects.append(row)
  assert selects;top=max(selects,key=lambda t:t['gapA'] if t['gapA']is not None else -1e9);others=[q for q in selects if abs(q['ply']-top['ply'])>=6];chosen=[('top',top)]+([('random',rng.choice(others))]if others else [])
  for why,q in chosen:
   b,m=boards[q['id']];r={'id':q['id'],'file':q['file'],'arm':q['arm'],'stratum':q['stratum'],'selection':why,'ply':q['ply'],'played':q['played'],'context':q['context'],'A':{},'B':{}}
   for a,nm in ((0,'A'),(1,'B')):
    free=analyze(a,b,100000);alt=chess.Move.from_uci(free['pv'][0]);actual=analyze(a,b,100000,m);forced=actual if alt==m else analyze(a,b,100000,alt);r[nm]={'free':free,'actual':actual,'alt':forced,'gap':gap(forced,actual)}
   r['root_disagreement']=r['A']['free']['pv'][0]!=r['B']['free']['pv'][0];deep.append(r)
  (P/'SHALLOW.jsonl').write_text(''.join(json.dumps(q)+'\n'for q in shallow));(P/'DEEP.jsonl').write_text(''.join(json.dumps(q)+'\n'for q in deep));print(x['arm'],x['stratum'],d['file'],len(selects),flush=True)
 # Deep confirmation all selected loss/draw cases with max gap >=100, up to 8, not a population estimate.
 candidates=[r for r in deep if max((r[k]['gap']if r[k]['gap']is not None else -1e9)for k in ('A','B'))>=100];candidates.sort(key=lambda r:max((r[k]['gap']if r[k]['gap']is not None else -1e9)for k in ('A','B')),reverse=True);conf=[]
 for r in candidates[:8]:
  b,m=boards[r['id']];q={'id':r['id'],'arm':r['arm'],'stratum':r['stratum'],'selection':r['selection'],'context':r['context'],'A':{},'B':{}}
  for a,nm in ((0,'A'),(1,'B')):
   alt=chess.Move.from_uci(r[nm]['free']['pv'][0]);x=analyze(a,b,400000,m);y=x if alt==m else analyze(a,b,400000,alt);q[nm]={'actual':x,'alt':y,'gap':gap(y,x)}
  conf.append(q)
 (P/'CONFIRM.json').write_text(json.dumps(conf,indent=2)+'\n')
finally:
 for e in eng:e.quit()
summary={}
for arm in ('A','B'):
 for strat in ('loss','draw'):
  rs=[r for r in deep if r['arm']==arm and r['stratum']==strat];key=f'{arm}_{strat}';summary[key]={'cases':len(rs),'root_disagreement':sum(r['root_disagreement']for r in rs),'A_gap_ge100':sum(r['A']['gap']is not None and r['A']['gap']>=100 for r in rs),'B_gap_ge100':sum(r['B']['gap']is not None and r['B']['gap']>=100 for r in rs),'phase_ge100':dict(collections.Counter(r['context']['phase']for r in rs if (r[arm]['gap']is not None and r[arm]['gap']>=100)))}
result={'scope':'own unsealed timed losses and matched draws, selected balanced sample, cold reproducible search within each position not original game histories/clock, self-reference not objective chess truth/proportion or training. No new training labels.','source_report_sha256':sha(root/'REPORT.json'),'binary_sha256':sha(binary),'net_sha256':sha(net),'games':len(sample),'unique_game_opening_pairs':len(used),'shallow_decisions':len(shallow),'selected_deep':len(deep),'confirmed':len(conf),'summary':summary,'confirmation':[(x['id'],x['arm'],x['stratum'],x['A']['gap'],x['B']['gap'])for x in conf]};(P/'REPORT.json').write_text(json.dumps(result,indent=2)+'\n');print(result,flush=True)
