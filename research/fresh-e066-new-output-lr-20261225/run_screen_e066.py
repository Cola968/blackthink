"""E050 actual fixed-node paired comparisons. Same profile, 64 distinct starts per seed; no pooled duplicated starts."""
from pathlib import Path
import collections,json,hashlib,numpy as np,chess,chess.pgn,sys,csv,subprocess,concurrent.futures,math,random,statistics,time,os
P=Path(__file__).resolve().parent;B=P.parents[2];F=P.parent.parent/'fresh-pilot';R=P/'RESEARCH-ONLY-E066-runs'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'))+'\n'
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
C=P.parent/'real-pilot'
g=json.load((F/'FRESH-RESEARCH-GATE.json').open());tr=json.load((P/'RESULT.json').open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS' and sha(F/'FRESH-RESEARCH-GATE.json')=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4' and tr['status']=='FRESH_ONLY_NEW_OUTPUT_LR2_TRAINED_EXPORTED' and not tr['champion_approved'] and tr['width_effect_gate']=={'768':True}
assert sha(P/'PLAN.json')==tr['plan_sha256']
nets={}
for q in tr['results']:
 f=R/q['bnn'];assert sha(f)==q['bnn_sha256'] and q['engine_parity']=={'positions':16,'mismatches':0} and q['q3_max_cp']<=1.1 and q['epoch']==tr['matched_epoch'] and q['individual_effect_gate'];nets[q['seed'],q['width']]=f
c=json.load((C/'RESULT.json').open());assert sha(C/'RESULT.json')=='c9f5baebc10e1c12b5b1b120ceff53c7329936f7c233de27be7efb0f8c4f95a4'
for q in c['results']:
 if q['width']==512:
  f=C/'RESEARCH-ONLY-E062-runs'/q['bnn'];assert sha(f)==q['bnn_sha256'];nets[q['seed'],512]=f
assert set(nets)=={(s,h)for s in(79,83)for h in(512,768)}
panel=json.load((P/'WIDTH-OPENINGS-PLAN.json').open());pf=P/'node-screen-openings.jsonl';assert sha(pf)==panel['opening_sha256']['node-screen'];reserve=list(map(json.loads,pf.open()));assert len(reserve)==128
allocated={79:reserve[:64],83:reserve[64:]}
arr=[]
for f,h in json.load((F/'OPENINGS-PLAN.json').open())['known_lists'].items():p=B/f;assert sha(p)==h;arr.append(np.fromfile(p,'<u8'))
union=np.unique(np.concatenate(arr));assert len(union)==panel['known_union']
new={q['canonical_sha256']for q in map(json.loads,(F/'MATCHED-ROWS.jsonl').open())};assert len(new)==sum(g['matched_rows'].values())
prior_path=P/'PRIOR-KEYS-LOCAL.txt';assert sha(prior_path)==panel['local_prior_sha256'];prior=set(prior_path.read_text().splitlines());assert len(prior)==panel['local_prior_keys']
def excluded(k):
 v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v)
 return k in new or k in prior or (i<len(union)and union[i]==v)
selected={seed:[r for r in rs if not any(excluded(k)for k in r['suffix_keys'])]for seed,rs in allocated.items()};assert all(len(rs)==64 for rs in selected.values())
root=P/'RESEARCH-ONLY-E066-SCREEN';root.mkdir(exist_ok=True)
plan=dict(scope='Fresh E066 A3 H768 new-output-LR2 vs matched H512; both seeds fixed64 pairs; independent frozen positions exclude E062 paths; no official Elo/Champion. Independent time confirmation only if both strict seed point estimates >50% and pooled strict midpoint >50%, no stop at positive interim. Pair bootstrap, whole-pair path exclusions, raw bounds.',source_gate_sha256=sha(F/'FRESH-RESEARCH-GATE.json'),result_sha256=sha(P/'RESULT.json'),opening_sha256=sha(pf),screen_binary_sha256=sha(C/'screen'),screen_source_sha256=sha(C/'screen.cpp'),local_prior_sha256=sha(prior_path),node_cap=20000,threads=1,hash_mb=64,workers=6,seed_pairs={str(seed):[r['index']for r in rs]for seed,rs in selected.items()},contrasts=['H768-new-output-LR2-vs-H512'],unknown_historical_overlap=g['unknown_historical_overlap'])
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
  prefix=out/f'worker{i}';cmd=[str(C/'screen'),str(opening),str(a),str(b),str(prefix),str(i),'6']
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
 for label,a,b in [('H768-LR2-vs-H512',nets[seed,512],nets[seed,768])]:
  allr.append(match(seed,label,a,b))
atomic(root/'SUMMARY.json',js(dict(scope=plan['scope'],results=allr,official_rating_claim=False,champion_approved=False)));print('SCREEN COMPLETE',flush=True)
