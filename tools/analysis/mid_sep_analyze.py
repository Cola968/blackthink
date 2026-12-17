import json,statistics as S,sys
from pathlib import Path
H=Path(__file__).parent;R=[json.loads(l) for l in open(H/'mid-sep.jsonl',encoding='utf-8')]
B=[1,2500,5000,10000,25000,64000];ref='sf64k'
def ols(x,y):
    mx,my=S.mean(x),S.mean(y);sxx=sum((a-mx)**2 for a in x);sl=sum((a-mx)*(b-my) for a,b in zip(x,y))/sxx;return sl,my-sl*mx
def mae(d):return round(S.mean(abs(v) for v in d),1)
out={'n':len(R)}
for grp,f in(('all',lambda r:True),('lost',lambda r:r['res']==0),('drawn',lambda r:r['res']==.5)):
    Q=[r for r in R if f(r)]
    g={'n':len(Q),'budget':{}}
    for n in B:
        d=[r[f'a{n}']-r[ref] for r in Q];g['budget'][n]={'bias_vs_sf64k':round(S.mean(d),1),'median':S.median(d),'MAE':mae(d),'share_over_+50':round(sum(x>50 for x in d)/len(d),3)}
    d=[r['sf8k']-r[ref] for r in Q];g['sf8k_vs_sf64k']={'bias':round(S.mean(d),1),'MAE':mae(d)}
    d=[r['a64000']-r['a1'] for r in Q];g['search_correction_a64k_minus_static']={'mean':round(S.mean(d),1),'MAE':mae(d)}
    out[grp]=g
x=[r['a64000'] for r in R];y=[r[ref] for r in R];sl,ic=ols(x,y)
out['scale_fit_sf64k_on_a64k']={'slope':round(sl,3),'intercept':round(ic,1),'note':'slope<1 means A8F cp scale is stretched vs SF'}
mid=[r for r in R if abs(r[ref])<200];sl2,ic2=ols([r['a64000'] for r in mid],[r[ref] for r in mid]);out['scale_fit_quiet(|sf|<200)']={'n':len(mid),'slope':round(sl2,3),'intercept':round(ic2,1)}
# after rescale, remaining bias at 2500/8k-ish budgets
for n in(1,2500,10000,64000):
    d=[sl2*r[f'a{n}']+ic2-r[ref] for r in mid];out[f'quiet_rescaled_err_a{n}']={'bias':round(S.mean(d),1),'MAE':mae(d)}
# features
def bucket(name,fn):
    t={}
    for r in R:
        t.setdefault(fn(r),[]).append(r['a10000']-r[ref])
    out[name]={str(k):{'n':len(v),'bias_a10k':round(S.mean(v),1),'MAE':mae(v)} for k,v in sorted(t.items(),key=lambda kv:str(kv[0]))}
bucket('by_min_king_shield',lambda r:min(r['shield_w'],r['shield_b']))
bucket('by_queens',lambda r:r['queens'])
bucket('by_pawns',lambda r:'<=10' if r['pawns']<=10 else '11-13' if r['pawns']<=13 else '14+')
bucket('by_material',lambda r:'<=40' if r['material']<=40 else '41-55' if r['material']<=55 else '56+')
bucket('by_side_to_move',lambda r:'white' if r['turn'] else 'black')
bucket('by_result',lambda r:r['res'])
(H/'mid-sep-report.json').write_text(json.dumps(out,indent=1));print(json.dumps(out,indent=1))
