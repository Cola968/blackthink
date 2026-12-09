"""Descriptive pooled paired estimates across independent opening blocks."""
import json,statistics,random,math
from pathlib import Path
def elo(x):return 400*math.log10(x/(1-x)) if 0<x<1 else None
out={}
for name in ['fast','unstable']:
    blocks=[]; vals=[]; seen=set()
    for tag in ['clock','replication']:
        d=json.loads(Path(f'V18-{name}-vs-V18-base-n3-v20-{tag}.json').read_text())
        by={}
        for g in d['games']:
            by.setdefault(g['pair'],[]).append(g['candidate_score'])
            vals.append(g['candidate_score'])
        assert not seen.intersection(by)
        seen.update(by)
        blocks.append([sum(v)/2 for v in by.values() if len(v)==2 and None not in v])
    paired=[v for b in blocks for v in b]
    rng=random.Random(2020)
    boot=sorted(statistics.mean([v for b in blocks for v in rng.choices(b,k=len(b))]) for _ in range(12000))
    known=sum(v for v in vals if v is not None)
    out[name]=dict(attempted=len(vals),WDL=[vals.count(x) for x in [1,.5,0]],unfinished=vals.count(None),complete_pairs=len(paired),elo=elo(statistics.mean(paired)),ci95_bootstrap=[elo(boot[299]),elo(boot[11699])],all_game_score_bounds=[known/len(vals),(known+vals.count(None))/len(vals)],note='Exploratory pooled same-control estimate; selected first screen, not confirmatory SPRT.')
print(json.dumps(out,indent=2))
Path('v20-pooled.json').write_text(json.dumps(out,indent=2)+'\n')
