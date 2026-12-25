"""E050 independent 10+0.1 paired research test, two seeds x16 fixed starts for teacher-vs-Gen13.
No adaptive stopping or official claim; raw wall clocks, exact per-game receipts and whole-pair known-path filter.
"""
from pathlib import Path
import collections,json,hashlib,numpy as np,chess,chess.pgn,chess.engine,sys,concurrent.futures,math,random,statistics,time
P=Path(__file__).resolve().parent;B=P.parents[1];R=P/'RESEARCH-ONLY-E050-runs';S=P/'RESEARCH-ONLY-SCREEN'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'))+'\n'
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);t.replace(p)
g=json.load((P/'FRESH-RESEARCH-GATE.json').open());tr=json.load((R/'RESULT.json').open());sr=json.load((S/'SUMMARY.json').open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS'and sha(P/'FRESH-RESEARCH-GATE.json')==tr['gate_sha256'] and not tr['champion_approved']
engine=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink';baseline=engine.with_name('blackthink.bnn');assert sha(engine)=='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b'and sha(baseline)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
nets={}
for q in tr['results']:
 if q['arm']==20000:
  f=R/q['bnn'];assert sha(f)==q['bnn_sha256']and q['q3_max_cp']<=1.1 and q['engine_parity']['mismatches']==0;nets[q['seed']]=f
panel=json.load((P/'OPENINGS-PLAN.json').open());pf=P/'time-confirm-openings.jsonl';assert sha(pf)==panel['opening_sha256']['time-confirm'];rs=list(map(json.loads,pf.open()));assert len(rs)==256
# Prespecified 16 paired starts per seed, not selected on results. Remaining fresh reserve unused for later confirmation.
chosen=[(79,r)for r in rs[:16]]+[(83,r)for r in rs[128:144]]
assert len({r['opening_key']for seed,r in chosen})==32
arr=[]
for f,h in panel['known_lists'].items():p=B/f;assert sha(p)==h;arr.append(np.fromfile(p,'<u8'))
union=np.unique(np.concatenate(arr));assert len(union)==panel['known_digest_union_keys']
prior_path=S/'LOCAL-PRIOR-KEYS.txt';assert sha(prior_path)==json.load((S/'PLAN.json').open())['local_prior_sha256'];prior=set(prior_path.read_text().splitlines());assert len(prior)==panel['local_prior_keys']
new={q['canonical_sha256']for q in map(json.loads,(P/'MATCHED-ROWS.jsonl').open())};assert len(new)==sum(g['matched_rows'].values())
def excluded(k):
 v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v)
 return k in new or k in prior or (i<len(union)and union[i]==v)
options={'Threads':1,'Hash':64,'EvalMode':'nnue','Ponder':False,'OwnBook':False,'Move Overhead':30,'PawnHist':1,'ContHist':1,'CaptHist':1,'BadCaptOrder':2,'IIR':1,'TTEval':2,'Razor':1,'LmrAdapt':1,'LmrHist':1,'HistPrune':1,'FutLmr':1,'Singular':1,'NodeTM':0}
# python-chess manages Ponder independently; do not set managed property.
options.pop('Ponder')
root=P/'RESEARCH-ONLY-TIME';root.mkdir(exist_ok=True)
plan=dict(scope='E050 fresh research time test on fixed independent subset, raw/strict outcomes, no Champion/official claim',source_screen_sha256=sha(S/'SUMMARY.json'),source_result_sha256=sha(R/'RESULT.json'),opening_sha256=sha(pf),pairs_by_seed={'79':[q['index']for q in rs[:16]],'83':[q['index']for q in rs[128:144]]},time_base_s=10,increment_s=.1,workers=6,threads=1,hash_mb=64,engine_sha256=sha(engine),baseline_sha256=sha(baseline),candidate_sha256={str(s):sha(f)for s,f in nets.items()},options=options,unknown_historical_overlap=g['unknown_historical_overlap'])
if (root/'PLAN.json').exists():assert json.load((root/'PLAN.json').open())==plan
else:atomic(root/'PLAN.json',js(plan))
def play(arg):
 seed,row,cw=arg;pair=row['index'];dest=root/f'seed{seed}-pair{pair:03d}-{int(cw)}.json'
 if dest.exists():
  rec=json.load(dest.open());assert rec['seed']==seed and rec['pair']==pair and rec['candidate_white']==cw and rec['plan_sha256']==sha(root/'PLAN.json');return rec
 b=chess.Board();pg=chess.pgn.Game();pn=pg;hist=[]
 for u in row['moves_uci']:
  mv=chess.Move.from_uci(u);assert b.is_legal(mv);pn=pn.add_variation(mv);b.push(mv);hist.append(u)
 assert b.fen(en_passant='fen')==row['fen']and not excluded(digest(b))
 engines=[]
 try:
  for n in (baseline,nets[seed]):
   e=chess.engine.SimpleEngine.popen_uci(str(engine),cwd=engine.parent);e.configure(dict(options,EvalFile=str(n)));engines.append(e)
  token=object();clocks={True:10.,False:10.};moves=[];score=None;term='PLY_CAP';winner=None;hit=False
  pg.headers.update(dict(White='E050-RESEARCH'if cw else 'Gen13',Black='Gen13'if cw else 'E050-RESEARCH',Round=f'{seed}.{pair}.{int(cw)}',TimeControl='10+0.1'))
  for ply in range(300):
   if excluded(digest(b)):hit=True
   o=b.outcome(claim_draw=False)
   if o is None and (b.is_fifty_moves()or b.is_repetition(3)):score=.5;term='REAL_DRAW';break
   if o:score=.5 if o.winner is None else float(o.winner==cw);term=o.termination.name;winner=o.winner;break
   side=b.turn;before=clocks[side];lim=chess.engine.Limit(white_clock=clocks[True],black_clock=clocks[False],white_inc=.1,black_inc=.1)
   t=time.perf_counter_ns();res=engines[int(side==cw)].play(b,lim,game=token,info=chess.engine.INFO_BASIC);elapsed=(time.perf_counter_ns()-t)/1e9
   if elapsed>before:
    term='TIME_FORFEIT';winner=not side;score=float(winner==cw);moves.append(dict(white=side,clock_before=before,elapsed_s=elapsed,move=None,clock_after=None,nodes_reported_last_completed=res.info.get('nodes')));break
   assert res.move in b.legal_moves;clocks[side]=before-elapsed+.1;moves.append(dict(white=side,clock_before=before,elapsed_s=elapsed,move=res.move.uci(),clock_after=clocks[side],nodes_reported_last_completed=res.info.get('nodes')));pn=pn.add_variation(res.move);b.push(res.move)
  if excluded(digest(b)):hit=True
  if term=='PLY_CAP':
   o=b.outcome(claim_draw=False)
   if o is None and(b.is_repetition(3)or b.is_fifty_moves()):score=.5;term='REAL_DRAW'
   elif o:score=.5 if o.winner is None else float(o.winner==cw);term=o.termination.name;winner=o.winner
  pg.headers['Result']='*'if score is None else '1/2-1/2'if score==.5 else '1-0'if winner else '0-1';pg.headers['Termination']=term
  rec=dict(seed=seed,pair=pair,candidate_white=cw,score=score,termination=term,known_path_hit=hit,plan_sha256=sha(root/'PLAN.json'),pgn=str(pg),moves=moves);atomic(dest,js(rec));print('TIME RESULT',seed,pair,int(cw),score,term,flush=True);return rec
 finally:
  for e in engines:e.quit()
def verify(q):
 seed=q['seed'];pair=q['pair'];cw=q['candidate_white'];row=next(r for s,r in chosen if s==seed and r['index']==pair);import io
 pg=chess.pgn.read_game(io.StringIO(q['pgn']));assert not pg.errors;b=pg.board();mvs=list(pg.mainline_moves());assert [x.uci()for x in mvs[:12]]==row['moves_uci']
 for m in mvs[:12]:assert b.is_legal(m);b.push(m)
 assert len(q['moves'])==len(mvs)-12+int(q['termination']=='TIME_FORFEIT');clock={True:10.,False:10.};hit=False
 for i,r in enumerate(q['moves']):
  if excluded(digest(b)):hit=True
  side=b.turn;assert r['white']==side and abs(r['clock_before']-clock[side])<1e-8 and r['elapsed_s']>=0
  if r['elapsed_s']>clock[side]:assert i==len(q['moves'])-1 and q['termination']=='TIME_FORFEIT' and r['move'] is None and q['score']==float(side!=cw);break
  mv=mvs[i+12];assert mv.uci()==r['move']and b.is_legal(mv);b.push(mv);clock[side]+=(-r['elapsed_s']+.1);assert abs(clock[side]-r['clock_after'])<1e-8
 if excluded(digest(b)):hit=True
 assert hit==q['known_path_hit'];return q
args=[(s,r,c)for s,r in chosen for c in (True,False)]
t=time.monotonic()
with concurrent.futures.ThreadPoolExecutor(max_workers=6)as x:records=[verify(r)for r in x.map(play,args)]
assert len(records)==64
def summary(rs,strict):
 ps=sorted({(r['seed'],r['pair'])for r in rs});lo=[];hi=[];used=[]
 for pair in ps:
  a=[r for r in rs if (r['seed'],r['pair'])==pair];assert len(a)==2
  if strict and any(r['known_path_hit']for r in a):continue
  used+=a;lo.append(sum(r['score']if r['score']is not None else 0 for r in a)/2);hi.append(sum(r['score']if r['score']is not None else 1 for r in a)/2)
 if not lo:return dict(pairs=0)
 el=lambda x:400*math.log10(x/(1-x))if 0<x<1 else None
 rng=random.Random(606050);l=[];h=[]
 for _ in range(5000):
  ix=rng.choices(range(len(lo)),k=len(lo));l.append(statistics.mean(lo[i]for i in ix));h.append(statistics.mean(hi[i]for i in ix))
 mid=(statistics.mean(lo)+statistics.mean(hi))/2
 return dict(pairs=len(lo),games=len(used),WDL=[sum(r['score']==v for r in used)for v in(1,.5,0)],caps=sum(r['score']is None for r in used),timeouts=sum(r['termination']=='TIME_FORFEIT'for r in used),score_mid=mid,elo_mid=el(mid),elo_conservative95=[el(sorted(l)[125]),el(sorted(h)[4874])])
out=dict(scope=plan['scope'],raw=summary(records,False),strict=summary(records,True),by_seed={str(seed):{'raw':summary([r for r in records if r['seed']==seed],False),'strict':summary([r for r in records if r['seed']==seed],True)}for seed in (79,83)},actual_wall_s=time.monotonic()-t,actual_move_elapsed_s=sum(m['elapsed_s']for r in records for m in r['moves']),unknown_historical_overlap=g['unknown_historical_overlap'],official_rating_claim=False,champion_approved=False)
atomic(root/'ACTUAL.pgn','\n\n'.join(r['pgn']for r in records)+'\n');out['pgn_sha256']=sha(root/'ACTUAL.pgn');atomic(root/'SUMMARY.json',js(out));print('ACTUAL TIME COMPLETE',out,flush=True)
