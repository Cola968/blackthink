"""Private read-only calibration audit; PGN positions are EVAL_ONLY."""
import collections, hashlib, json, pathlib, sqlite3, math
import chess, chess.pgn
import numpy as np
from verify_night_selfplay import orbit, sha, require
r=pathlib.Path(__file__).parent
p=r/'calibration-20261230.pgn'
assert sha(p)=='87d967aae0c08464cd180b4923cf4e3c6335f53250fa94b5fd073b4b191e1441'
ratings={'stash-37':3421,'stockfish-11':3564,'obsidian-7.0':3573,'koivisto-8.0':3592,'plentychess-0.3.0':3593,'arasan-25.3':3632,'stockfish-12':3657,'stockfish-17':3777}
pairs=collections.defaultdict(list); keys=set(); raw=collections.defaultdict(collections.Counter); term=collections.Counter(); plies=0
with p.open() as f:
 while (g:=chess.pgn.read_game(f)):
  assert not g.errors
  h=g.headers; assert h['TimeControl']=='110.7+0.92' and (h['White']=='G3') != (h['Black']=='G3')
  opp=h['Black'] if h['White']=='G3' else h['White']; assert opp in ratings
  result=h['Result']; assert result in ['1-0','0-1','1/2-1/2']
  score=0.5 if result=='1/2-1/2' else int((result=='1-0')==(h['White']=='G3'))
  term[h['Termination']]+=1; raw[opp][str(score)]+=1
  b=g.board(); keys.add(orbit(b)); opening=[]; n=0
  for node in g.mainline():
   assert node.move in b.legal_moves
   if n<16: assert node.comment.strip()=='book';opening.append(node.move.uci())
   else: assert node.comment.strip()!='book'
   b.push(node.move); keys.add(orbit(b)); n+=1
  assert n==int(h['PlyCount']); plies+=n
  pairs[(opp,h['Round'])].append((h['White']=='G3',tuple(opening),score))
assert len(pairs)==256 and sum(term.values())==512
rows=[]
for (opp,round_),games in pairs.items():
 assert len(games)==2 and games[0][0]!=games[1][0] and games[0][1]==games[1][1]
 rows.append((opp,games[0][1],sum(g[2] for g in games)))
assert all(sum(x[0]==o for x in rows)==32 for o in ratings)
openings=collections.defaultdict(list)
for row in rows: openings[row[1]].append(row)
order=list(ratings); R=np.array(list(ratings.values()))
def solve(scores,ns):
 scores=np.atleast_2d(scores);ns=np.atleast_2d(ns);lo=np.full(scores.shape[0],2500.);hi=np.full(scores.shape[0],4500.);obs=scores.sum(axis=1)
 for _ in range(45):
  m=(lo+hi)/2;expected=np.sum(ns/(1+10**((R[None,:]-m[:,None])/400)),axis=1)
  lo=np.where(expected<obs,m,lo);hi=np.where(expected>=obs,m,hi)
 return (lo+hi)/2
rng=np.random.default_rng(20261230);nboot=20000
scores=np.zeros((nboot,8));ns=np.zeros((nboot,8))
for i,o in enumerate(order):
 s=np.array([v[2] for v in rows if v[0]==o]);scores[:,i]=s[rng.integers(0,32,(nboot,32))].sum(axis=1);ns[:,i]=64
strat=solve(scores,ns)
sc=np.zeros((len(openings),8));nc=np.zeros_like(sc)
for k,vs in enumerate(openings.values()):
 for o,_,s in vs: sc[k,order.index(o)]+=s;nc[k,order.index(o)]+=2
ix=rng.integers(0,len(openings),(nboot,len(openings)))
cluster=solve(sc[ix].sum(axis=1),nc[ix].sum(axis=1))
base=solve(sc.sum(axis=0),nc.sum(axis=0))[0]
db=r.parent/'night/handover-g3/night-dedup.sqlite'
with sqlite3.connect(f'file:{db}?mode=ro',uri=True) as c:
 assert c.execute('SELECT count(*) FROM seen').fetchone()[0]==2744065
 hits={k for k in keys if c.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone()}
existing={bytes.fromhex(line.strip()) for line in (r.parent/'night/eval-overlap-final-20261230/overlap-quarantine-exclude.hex').open()}
for name,ks in [('calibration-eval-only.hex',keys),('calibration-overlap.hex',hits),('combined-known-diagnostic-calibration-overlap.hex',hits|existing)]:
 (r/name).write_text(''.join(k.hex()+'\n' for k in sorted(ks)))
report={'status':'PARTIAL_KNOWN_EVAL_SCOPE_ONLY','pgn_sha256':sha(p),'games':512,'pairs':256,'legal_plies':plies,'by_opponent':raw,'terminations':term,'distinct_full_16ply_openings':len(openings),'opening_multiplicity':dict(collections.Counter(map(len,openings.values()))),'fixed_effect_estimate':base,'paired_stratified_95':np.quantile(strat,[.025,.975]).tolist(),'shared_opening_cluster_95':np.quantile(cluster,[.025,.975]).tolist(),'bootstrap_n':nboot,'calibration_keys':len(keys),'calibration_overlap':len(hits),'overlap_already_diagnostic':len(hits&existing),'combined_overlap':len(hits|existing),'calibration_keys_sha256':sha(r/'calibration-eval-only.hex'),'calibration_overlap_sha256':sha(r/'calibration-overlap.hex'),'combined_overlap_sha256':sha(r/'combined-known-diagnostic-calibration-overlap.hex'),'limitations':'PGN establishes played moves and reported results, not exact engine/network binary hashes, hardware equivalence or adjudication validity. 343 adjudicated. Bootstraps conditional on rating anchors, not official CCRL or random-effects interval. Historical holdouts still missing; no training.'}
(r/'audit.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
