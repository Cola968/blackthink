"""Eval curves (candidate POV, Stockfish 8k nodes, capped +-1000) by move number and outcome + pre-turn error statistics."""
import json,sys,collections,statistics as S
from pathlib import Path
H=Path(__file__).parent;tag=sys.argv[1];C=lambda x:max(-1000,min(1000,x))
out={}
for f in sorted(H.glob(f'scan-{tag}-*.jsonl')):
    opp=f.stem.split('-',2)[2];R=[json.loads(l) for l in f.open(encoding='utf-8')]
    G=collections.defaultdict(list)
    for r in R:G[r['g']].append(r)
    cur=collections.defaultdict(lambda:collections.defaultdict(list));nob=0;nl=0;pre_small=[];first50=[];opening_hit=0
    for g,mv in G.items():
        k='L' if mv[0]['res']==0 else 'W' if mv[0]['res']==1 else 'D'
        for r in mv:
            if r['move_no'] in(9,12,15,20,25,30,40,50):cur[k][r['move_no']].append(C(r['eval_before']))
        if k!='L':continue
        nl+=1;ev=[C(r['eval_after']) for r in mv];ti=next((i for i,e in enumerate(ev) if e<=-150 and all(x<=-50 for x in ev[i:])),len(mv)-1)
        pre=mv[:ti+1]
        if not any(r['eval_before']>=-150 and r['loss']>=150 for r in pre):nob+=1
        pre_small.append(sum(1 for r in pre if 50<=r['loss']<150 and r['eval_before']>-150))
        f50=next((r['move_no'] for r in pre if r['loss']>=50 and r['eval_before']>-150),None);first50.append(f50)
        e12=[C(r['eval_before']) for r in mv if r['move_no']==12]
        if e12 and e12[0]<=-60:opening_hit+=1
    out[opp]={'losses':nl,'losses_without_single_blunder_before_turn':nob,'mean_50to150_errors_before_turn':round(S.mean(pre_small),1) if pre_small else None,
      'median_move_of_first_50cp_loss':S.median([x for x in first50 if x]) if first50 else None,'losses_with_eval<=-60_at_move12':opening_hit,
      'median_eval':{k:{m:int(S.median(v)) for m,v in sorted(d.items()) if len(v)>=3} for k,d in cur.items()}}
(H/f'curves-{tag}.json').write_text(json.dumps(out,indent=1))
for o,d in out.items():print(o,json.dumps(d)[:650])
