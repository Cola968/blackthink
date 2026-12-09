import json,math,random,statistics,glob
from pathlib import Path
import chess
root=Path(__file__).parent
out={}
def elo(p):return 400*math.log10(p/(1-p)) if 0<p<1 else None
for f in root.glob('V14-*-vs-V14-base-*.json'):
 d=json.loads(f.read_text()); games=d['games']; vals=[x['candidate_score'] for x in games]
 for g in games:
  b=chess.Board(g['fen'])
  for m in g['moves']:
   assert chess.Move.from_uci(m) in b.legal_moves,(f,g['pair'],m)
   b.push_uci(m)
  if g['reason']=='referee terminal':
   outcome=b.outcome(claim_draw=True)
   assert outcome and outcome.result()==g['result'],(f,g['pair'],b.fen(),g['result'],outcome)
  elif g['reason']=='flag (wall clock)':assert min(g['end_clocks_ms'])<=0
  else:assert g['result']=='*'
 pairs=[]
 for i in sorted(set(x['pair'] for x in games)):
  v=[x['candidate_score'] for x in games if x['pair']==i]
  if len(v)==2 and None not in v:pairs.append(sum(v)/2)
 if not pairs:continue
 p=statistics.mean(pairs);n=len(pairs);rng=random.Random(20261209)
 means=sorted(statistics.mean(rng.choices(pairs,k=n)) for _ in range(12000))
 res={'games':len(games),'WDL':[vals.count(x) for x in [1,.5,0]],'unfinished':vals.count(None),'complete_pairs':n,'pair_score':p,'elo':elo(p),'ci95_bootstrap':[elo(means[299]),elo(means[11699])], 'all_game_score_bounds':[sum(x for x in vals if x is not None)/len(vals),(sum(x for x in vals if x is not None)+vals.count(None))/len(vals)],'legal_verified':True}
 out[f.stem]=res
 print(f.stem,res)
(root/'match_v14_summary.json').write_text(json.dumps(out,indent=2))
