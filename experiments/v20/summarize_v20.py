"""Recompute paired results; verify all moves and terminal outcomes independently."""
import chess, glob, math, json, statistics, random
from pathlib import Path
def elo(x):
    return 400*math.log10(x/(1-x)) if 0 < x < 1 else None
def summarize(path):
    d=json.loads(Path(path).read_text()); games=d['games']; pairs={}
    for g in games:
        b=chess.Board(g['fen'])
        for m in g['moves']:
            m=chess.Move.from_uci(m); assert m in b.legal_moves; b.push(m)
        if g['reason']=='referee terminal':
            o=b.outcome(claim_draw=True); assert o and o.result()==g['result']
        elif g['reason']=='flag (wall clock)':
            assert min(g['end_clocks_ms']) <= 0
            assert g['result'] == ('0-1' if g['end_clocks_ms'][0]<=0 else '1-0')
        else:
            assert g['result']=='*'
        actual=None if g['result']=='*' else 0.5 if g['result']=='1/2-1/2' else float(
            (g['result']=='1-0' and g['white']==d['candidate']) or
            (g['result']=='0-1' and g['black']==d['candidate']))
        assert actual==g['candidate_score']
        pairs.setdefault(g['pair'],[]).append(actual)
    assert all(len(p)==2 for p in pairs.values())
    values=[g['candidate_score'] for g in games]
    paired=[sum(p)/2 for p in pairs.values() if None not in p]
    rng=random.Random(15)
    boot=sorted(statistics.mean(rng.choices(paired,k=len(paired))) for _ in range(12000)) if paired else []
    known=sum(v for v in values if v is not None)
    return dict(attempted=len(values),scheduled=2*d['manifest']['pairs'],
       WDL=[values.count(x) for x in (1,.5,0)],unfinished=values.count(None),
       complete_pairs=len(paired),elo=elo(statistics.mean(paired)) if paired else None,
       ci95_bootstrap=[elo(boot[299]),elo(boot[11699])] if boot else None,
       all_game_score_bounds=[known/len(values),(known+values.count(None))/len(values)],
       manifest=d['manifest'],independently_verified=True)
if __name__=='__main__':
    out={Path(p).stem:summarize(p) for p in sorted(glob.glob('V18-*-vs-V18-base-n3-v20-*.json'))}
    for k,v in out.items():print(k,{x:y for x,y in v.items() if x not in ('manifest',)})
    Path('v20-results.json').write_text(json.dumps(out,indent=2)+'\n')
