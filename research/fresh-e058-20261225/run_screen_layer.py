"""E050 actual fixed-node paired comparisons. Same profile, 64 distinct starts per seed; no pooled duplicated starts."""
from pathlib import Path
import collections,json,hashlib,numpy as np,chess,chess.pgn,sys,csv,subprocess,concurrent.futures,math,random,statistics,time,os
P=Path(__file__).resolve().parent;B=P.parents[1];R=P/'layer-lr-test/RESEARCH-ONLY-E058-runs'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'))+'\n'
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
g=json.load((P/'FRESH-RESEARCH-GATE.json').open());tr=json.load((R/'RESULT.json').open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS'and sha(P/'FRESH-RESEARCH-GATE.json')==tr['source_gate_sha256'] and tr['status']=='RESEARCH_ONLY_E058_BNNS_EXPORTED' and not tr['champion_approved']
baseline=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert sha(baseline)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
nets={}
for q in tr['results']:
 f=R/q['candidate_bnn'];c=Path(q['control_bnn']);assert sha(f)==q['candidate_bnn_sha256'] and sha(c)==q['control_bnn_sha256'] and q['engine_parity']=={'positions':16,'mismatches':0} and q['q3_max_cp']<=1.1
 nets[q['seed'],'candidate']=f;nets[q['seed'],'control']=c
assert set(nets)=={(s,a)for s in(79,83)for a in('candidate','control')}
panel=json.load((P/'OPENINGS-PLAN.json').open());pf=P/'time-confirm-openings.jsonl';assert sha(pf)==panel['opening_sha256']['time-confirm'];reserve=list(map(json.loads,pf.open()));assert len(reserve)==256;prospective=json.load((P/'E058-PROSPECTIVE-PLAN.json').open());assert prospective['source_panel_sha256']==sha(pf);allocated={79:[r for r in reserve if r['index']in prospective['seed79']],83:[r for r in reserve if r['index']in prospective['seed83']]};assert all(len(rs)==48 for rs in allocated.values())
# Postgame check all known available digests plus actual new data and all prior technical paths, whole opening pair excluded if any hits.
arr=[]
for f,h in panel['known_lists'].items():p=B/f;assert sha(p)==h;arr.append(np.fromfile(p,'<u8'))
union=np.unique(np.concatenate(arr));assert len(union)==panel['known_digest_union_keys']
new={q['canonical_sha256']for q in map(json.loads,(P/'MATCHED-ROWS.jsonl').open())};assert len(new)==sum(g['matched_rows'].values())
old=P/'RESEARCH-ONLY-E051-SCREEN';prior_path=old/'LOCAL-PRIOR-KEYS.txt';assert sha(prior_path)==json.load((old/'PLAN.json').open())['local_prior_sha256'];prior=set(prior_path.read_text().splitlines());assert len(prior)>=panel['local_prior_keys']
# Add every actual E050 test path and all E050 time starts that were played. No reuse even incidentally.
played_files={}
for f in sorted(old.glob('seed*/ACTUAL.pgn')):
 played_files[str(f.relative_to(P))]=sha(f)
 with f.open()as h:
  while True:
   pg=chess.pgn.read_game(h)
   if pg is None:break
   assert not pg.errors;b=pg.board()
   for i,m in enumerate(pg.mainline_moves()):
    assert b.is_legal(m);b.push(m)
    if i+1>=10:prior.add(digest(b))
def excluded(k):
 v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v)
 return k in new or k in prior or (i<len(union)and union[i]==v)
selected={seed:[r for r in rs if not any(excluded(k)for k in r['suffix_keys'])]for seed,rs in allocated.items()};assert all(len(rs)>=32 for rs in selected.values());root=P/'RESEARCH-ONLY-E058-SCREEN';root.mkdir(exist_ok=True)
prior_path=root/'LOCAL-PRIOR-KEYS.txt';prior_text=''.join(k+'\n'for k in sorted(prior));
if prior_path.exists():assert prior_path.read_text()==prior_text
else:atomic(prior_path,prior_text)
plan=dict(scope='fresh E058 isolated output-LR research, no official Elo or Champion; pair bootstrap and whole-pair known path exclusion, raw outcomes reported',source_gate_sha256=sha(P/'FRESH-RESEARCH-GATE.json'),result_sha256=sha(R/'RESULT.json'),opening_sha256=sha(pf),screen_binary_sha256=sha(P/'screen'),screen_source_sha256=sha(P/'screen.cpp'),local_prior_sha256=sha(prior_path),node_cap=20000,threads=1,hash_mb=64,workers=6,seed_pairs={str(seed):[r['index']for r in rs]for seed,rs in selected.items()},prospective_plan_sha256=sha(P/'E058-PROSPECTIVE-PLAN.json'),E051_prior_played_sha256=played_files,excluded_prior_starts={str(seed):48-len(rs)for seed,rs in selected.items()},contrasts=['output2x-vs-Gen13','output2x-vs-uniform'],unknown_historical_overlap=g['unknown_historical_overlap'])
if (root/'PLAN.json').exists():assert json.load((root/'PLAN.json').open())==plan
else:atomic(root/'PLAN.json',js(plan))
def elo(x):return 400*math.log10(x/(1-x)) if 0<x<1 else None
def summarize(records,ids):
 lo=[];hi=[]
 for pair in ids:
  rec=[r for r in records if r['pair']==pair];assert len(rec)==2
  lo.append(sum(x['score']if x['score']is not None else 0 for x in rec)/2);hi.append(sum(x['score']if x['score']is not None else 1 for x in rec)/2)
 if not lo:return dict(pairs=0)
 rng=random.Random(606050);l=[];h=[]
 for _ in range(5000):
  ix=rng.choices(range(len(lo)),k=len(lo));l.append(statistics.mean(lo[i]for i in ix));h.append(statistics.mean(hi[i]for i in ix))
 mid=(statistics.mean(lo)+statistics.mean(hi))/2;rs=[r for r in records if r['pair']in ids]
 return dict(pairs=len(ids),games=len(rs),WDL=[sum(r['score']==x for r in rs)for x in (1,.5,0)],caps=sum(r['score']is None for r in rs),score_mid=mid,elo_mid=elo(mid),score_interval95=[sorted(l)[125],sorted(h)[4874]],elo_conservative95=[elo(sorted(l)[125]),elo(sorted(h)[4874])])
def match(seed,label,a,b):
 out=root/f'seed{seed}-{label}';out.mkdir(exist_ok=True);start=time.monotonic();sel=selected[seed];ids=[r['index']for r in sel];byid={r['index']:r for r in sel};opening=out/'openings.tsv';text=''.join(f"{r['index']}\t{r['fen']}\t{' '.join(r['moves_uci'])}\n"for r in sel)
 if opening.exists():assert opening.read_text()==text
 else:atomic(opening,text)
 def worker(i):
  prefix=out/f'worker{i}';cmd=[str(P/'screen'),str(opening),str(a),str(b),str(prefix),str(i),'6']
  recpath=out/f'worker{i}-RECEIPT.json'
  if recpath.exists():
   rec=json.load(recpath.open());assert rec['exit']==0 and rec['cmd']==cmd and rec['netA_sha256']==sha(a)and rec['netB_sha256']==sha(b) and all(sha(out/f)==h for f,h in rec['files'].items());return rec
  assert not prefix.with_suffix('.games.tsv').exists() and not prefix.with_suffix('.moves.tsv').exists(),'partial screen needs manual receipt/recovery, no silent overwrite'
  with (out/f'worker{i}.log').open('wb')as f:proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT);rc=proc.wait()
  assert rc==0
  rec=dict(worker=i,cmd=cmd,pid=proc.pid,exit=rc,netA_sha256=sha(a),netB_sha256=sha(b),files={f'{prefix.name}.{s}':sha(out/f'{prefix.name}.{s}') for s in('games.tsv','moves.tsv')})
  atomic(recpath,js(rec));return rec
 with concurrent.futures.ThreadPoolExecutor(max_workers=6)as x:wr=list(x.map(worker,range(6)))
 recs=[];seen=set();paths=set();nodes=0;bad=set();gameout=[]
 for i in range(6):
  gs=list(csv.DictReader((out/f'worker{i}.games.tsv').open(),delimiter='\t'));ms=collections.defaultdict(list)
  for m in csv.DictReader((out/f'worker{i}.moves.tsv').open(),delimiter='\t'):ms[int(m['pair']),int(m['candidate_color'])].append(m)
  for q in gs:
   pair=int(q['pair']);cw=q['candidate_color']=='white';k=pair,int(not cw);assert k not in seen;seen.add(k);row=byid[pair]
   assert q['opening']==' '.join(row['moves_uci'])and q['opening_fen']==row['fen'];board=chess.Board();pg=chess.pgn.Game();pn=pg
   for u in row['moves_uci']:
    mv=chess.Move.from_uci(u);assert board.is_legal(mv);pn=pn.add_variation(mv);board.push(mv)
   assert board.fen(en_passant='fen')==row['fen']and not excluded(digest(board))
   mr=ms[k];assert len(mr)==int(q['plies']);hit=False;tn=cn=0;over=0
   for j,m in enumerate(mr):
    assert board.fen(en_passant='fen')==m['fen']and j==int(m['ply'])and int(m['candidate'])==int(board.turn==cw)
    if excluded(digest(board)):hit=True
    mv=chess.Move.from_uci(m['move']);assert board.is_legal(mv);nd=int(m['nodes']);assert nd>0;over=max(over,nd-20000)
    if board.turn==cw:tn+=nd
    else:cn+=nd
    pn=pn.add_variation(mv);board.push(mv)
   if excluded(digest(board)):hit=True
   assert tn==int(q['candidate_nodes'])and cn==int(q['control_nodes'])and over==int(q['max_node_overrun']);nodes+=tn+cn
   result=board.outcome(claim_draw=False)
   if result is None and (board.is_fifty_moves()or board.is_repetition(3)):score=.5;res='1/2-1/2'
   elif result is not None:score=.5 if result.winner is None else float(result.winner==cw);res=result.result()
   else:score=None;res='*';assert len(mr)==300
   assert (score is None and q['result_candidate']=='*')or(score is not None and float(q['result_candidate'])==score)
   pg.headers.update({'White':str(b.name if cw else a.name),'Black':str(a.name if cw else b.name),'Result':res,'Round':f'{pair}.{int(cw)}'})
   path=tuple(x.uci()for x in pg.mainline_moves());paths.add(path)
   if hit or over:bad.add(pair)
   recs.append(dict(pair=pair,score=score,known_path_hit=hit,overrun=over,pgn=str(pg)))
 assert len(seen)==2*len(ids) and seen=={(i,c)for i in ids for c in(0,1)}
 # identical deterministic paths within contrast are not counted as independent beyond unique paired openings.
 actual=out/'ACTUAL.pgn';atomic(actual,'\n\n'.join(r['pgn']for r in recs)+'\n')
 report=dict(seed=seed,contrast=label,netA_sha256=sha(a),netB_sha256=sha(b),raw=summarize(recs,ids),strict=summarize(recs,[i for i in ids if i not in bad]),strict_excluded_pairs=len(bad),known_path_hit_games=sum(r['known_path_hit']for r in recs),overrun_games=sum(bool(r['overrun'])for r in recs),actual_nodes=nodes,unique_full_paths=len(paths),pgn_sha256=sha(actual),worker_receipts=wr,wall_s=time.monotonic()-start)
 atomic(out/'REPORT.json',js(report));print('SCREEN RESULT',seed,label,report['raw'],report['strict'],flush=True);return report
allr=[]
for seed in (79,83):
 for label,a,b in [('output2x-vs-Gen13',baseline,nets[seed,'candidate']),('output2x-vs-uniform',nets[seed,'control'],nets[seed,'candidate'])]:
  allr.append(match(seed,label,a,b))
atomic(root/'SUMMARY.json',js(dict(scope=plan['scope'],results=allr,official_rating_claim=False,champion_approved=False)));print('SCREEN COMPLETE',flush=True)
