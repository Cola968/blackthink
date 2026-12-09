"""Verify game legality and score paired matches; style statistics are NOT EAS."""
import json, math, random, statistics
from pathlib import Path
import chess
root=Path(__file__).parent
def elo(p):return 400*math.log10(p/(1-p)) if 0<p<1 else None
def profile(g):
    b=chess.Board(g['fen'])
    winner=chess.WHITE if g['result']=='1-0' else chess.BLACK if g['result']=='0-1' else None
    run=0; debt=0; checks=0
    values={chess.PAWN:1,chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9}
    for m in g['moves']:
        assert chess.Move.from_uci(m) in b.legal_moves
        mover=b.turn;b.push_uci(m)
        if winner is not None and mover==winner:
            checks+=b.is_check()
            delta=sum(v*(len(b.pieces(t,winner))-len(b.pieces(t,not winner))) for t,v in values.items())
            run=run+1 if delta<=-1 else 0
            debt=max(debt,run)
    if g['reason']=='referee terminal':
        outcome=b.outcome(claim_draw=True);assert outcome and outcome.result()==g['result']
    elif g['reason']=='flag (wall clock)':assert min(g['end_clocks_ms'])<=0
    else:assert g['result']=='*'
    return {'moves':b.fullmove_number-1+int(b.turn==chess.BLACK),'checks':checks,'sustained_material_deficit':debt>=3}
out={}
for f in sorted(root.glob('V18-*-vs-V18-base-*.json')):
    d=json.loads(f.read_text());games=d['games']; vals=[g['candidate_score'] for g in games]
    profiles=[profile(g) for g in games]
    pairs=[]
    for i in sorted(set(g['pair'] for g in games)):
        v=[g['candidate_score'] for g in games if g['pair']==i]
        if len(v)==2 and None not in v:pairs.append(sum(v)/2)
    if not pairs:continue
    p=statistics.mean(pairs);n=len(pairs);rng=random.Random(15)
    means=sorted(statistics.mean(rng.choices(pairs,k=n)) for _ in range(12000))
    s={'games':len(games),'WDL':[vals.count(x) for x in [1,.5,0]],'unfinished':vals.count(None),'complete_pairs':n,'elo':elo(p),'ci95_bootstrap':[elo(means[299]),elo(means[11699])]}
    for label,score in [('candidate',1),('base',0)]:
        w=[x for g,x in zip(games,profiles) if g['candidate_score']==score and g['reason']=='referee terminal']
        s[label+'_style_proxy']={'board_wins':len(w),'wins_le40':sum(x['moves']<=40 for x in w),'mean_moves':statistics.mean(x['moves'] for x in w) if w else None,'sustained_deficit_wins':sum(x['sustained_material_deficit'] for x in w),'mean_checks':statistics.mean(x['checks'] for x in w) if w else None}
    total=len(vals); known=sum(x for x in vals if x is not None)
    s['all_game_score_bounds']=[known/total,(known+vals.count(None))/total]
    s['net_sha256']=d['net_sha256'];s['params']=d['params'];s['baseline_params']=d['baseline_params']
    s['mode']=d['mode'];s['budget']=d['budget'];s['increment_ms']=d.get('increment_ms')
    s['manifest']=d.get('manifest')
    out[f.stem]=s;print(f.stem,s)
(root/'match_v18_summary.json').write_text(json.dumps(out,indent=2))
