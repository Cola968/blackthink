"""Independent PGN terminal legality and paired-start sensitivity, no engine/optimizer run."""
from pathlib import Path
import collections, gzip, hashlib, json, math, numpy as np,chess,chess.pgn
P=Path(__file__).resolve().parent;pins={n:h for h,n in (l.split() for l in (P/'SHA256SUMS').read_text().splitlines())};assert all(hashlib.file_digest((P/n).open('rb'),'sha256').hexdigest()==h for n,h in pins.items());rng=np.random.default_rng(202612251016);summ={};allpairs=collections.defaultdict(list)
for f in sorted(P.glob('*.pgn.gz')):
 counts=collections.Counter();gpair={}
 with gzip.open(f,'rt') as stream:
  while (g:=chess.pgn.read_game(stream)) is not None:
   assert not g.errors;b=g.end().board();h=g.headers;t=h['Termination'];r=h['Result'];p,col=map(int,h['Round'].split('.'));mv=tuple(m.uci() for m in g.mainline_moves());assert len(mv)>=8;score=.5 if r=='1/2-1/2' else float((r=='1-0')==(h['White']=='candidate'));gpair.setdefault(p,{})[col]=(mv[:8],score)
   counts[t]+=1
   if t=='threefold_repetition':
    if b.is_repetition(3):counts['repetition_realized']+=1
    elif b.can_claim_threefold_repetition():counts['repetition_claimable_next']+=1
    elif b.is_repetition(2):counts['repetition_twofold_only']+=1
    else:counts['repetition_not_claimable_or_repeated']+=1
   elif t=='fifty_moves':
    if b.is_fifty_moves():counts['fifty_realized']+=1
    elif b.can_claim_fifty_moves():counts['fifty_claimable_next']+=1
    else:counts['fifty_not_claimable']+=1
   elif t=='insufficient_material' and not b.is_insufficient_material():counts['insufficient_mismatch']+=1
   elif t=='checkmate' and (not b.is_checkmate() or r!=b.result()):counts['checkmate_mismatch']+=1
   elif t=='stalemate' and not b.is_stalemate():counts['stalemate_mismatch']+=1
 for p,v in gpair.items():
  assert set(v)=={1,2} and v[1][0]==v[2][0];allpairs[f.name.rsplit('-s',1)[0]].append((v[1][0],(v[1][1]+v[2][1])/2))
 summ[f.name]=dict(counts);print(f.name,dict(counts),flush=True)
def elo(x):return 400*math.log10(x/(1-x))
combined={}
for n,items in allpairs.items():
 groups=collections.defaultdict(list)
 for pre,v in items:groups[pre].append(v)
 sums=np.array([sum(v) for v in groups.values()]);counts=np.array([len(v) for v in groups.values()]);g=rng.integers(0,len(groups),(10000,len(groups)));bs=sums[g].sum(axis=1)/counts[g].sum(axis=1);combined[n]={'pairs':len(items),'8ply_opening_clusters':len(groups),'reused_clusters':sum(len(v)>1 for v in groups.values()),'opening_cluster95_elo':[elo(x) for x in np.quantile(bs,[.025,.975])]}
report={'status':'TECHNICAL_READONLY_PGN_TERMINATION_AUDIT','training_authorized':False,'files':summ,'combined':combined,'note':'Claimable-next draws separated from realized termination; 8-ply cluster is a conservative inferred opening prefix, not authoritative opening-book ID.'};(P/'TERMINATION.json').write_text(json.dumps(report,indent=2,sort_keys=True));print('REPORT',hashlib.file_digest((P/'TERMINATION.json').open('rb'),'sha256').hexdigest(),json.dumps(combined),flush=True)
