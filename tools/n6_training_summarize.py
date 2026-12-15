"""Summarize exported-net static scores and counterfactual teacher labels; not actual train labels."""
import csv,json
from pathlib import Path
import numpy as np
p=Path(__file__).resolve().parents[1]/'diagnostics/n6-training-pipeline'
suite=list(map(json.loads,open(p.parent/'n6-eval-role/suite.jsonl')))
rows={};roots={};pure={}
for h in (256,512):
 r=list(csv.DictReader(open(p/f'h{h}-probe.tsv'),delimiter='\t'))
 rows[h]={(int(x['idx']),x['move']):-int(x['score']) for x in r if x['kind']=='child' and x['idx'].isdigit()}
 roots[h]={int(x['idx']):int(x['score']) for x in r if x['kind']=='root' and x['idx'].isdigit()}
 pure[h]={(int(x['idx']),x['move']):int(x['d3']) for x in csv.DictReader(open(p.parent/'n6-eval-role'/f'pure{h}.tsv'),delimiter='\t')}
 assert len(roots[h])==504
replay={(int(z['idx']),z['role'],int(z['budget'])):int(z['parent_value']) for z in csv.DictReader(open(p/'teacher-replay.tsv'),delimiter='\t')}
assert len(replay)==192
budgets=[7000,20000,40000,100000]
pairs=[]
for s in suite:
 good,bad=s['known'],s['base']
 if good['gross']==bad['gross']:continue
 gross='H512' if bad['gross'] else 'H256'
 if good['gross']:good,bad=bad,good
 i=s['idx'];g,b=good['move'],bad['move']
 r={'idx':i,'gross_net':gross,'good':g,'bad':b,'judge_gap_cp':bad['loss_cp']-good['loss_cp']}
 for h in (256,512):
  r[f'raw_delta_h{h}']=rows[h][i,g]-rows[h][i,b]
  r[f'pure_d3_delta_h{h}']=pure[h][i,g]-pure[h][i,b]
 for n in budgets:r[f'teacher_delta_{n}']=replay[i,'good',n]-replay[i,'bad',n]
 pairs.append(r)
with (p/'paired-rankings.tsv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=pairs[0].keys(),delimiter='\t');w.writeheader();w.writerows(pairs)
def summarize(rs,field):
 a=np.array([r[field] for r in rs])
 return {'n':len(a),'correct_positive':int((a>0).sum()),'ties':int((a==0).sum()),'wrong_negative':int((a<0).sum()),
         'median_delta_cp':float(np.median(a)),'wrong_cases':[r['idx'] for r in rs if r[field]<0]}
fields=[k for k in pairs[0] if k.startswith(('raw_','pure_','teacher_'))]
summary={name:{k:summarize([r for r in pairs if r['gross_net']==name],k) for k in fields} for name in ('H256','H512')}
summary['root_raw_vs_searched_judge']={}
for h in roots:
 pred=np.array([roots[h][s['idx']] for s in suite]);ref=np.array([s['ref'] for s in suite]);a=pred-ref
 summary['root_raw_vs_searched_judge'][str(h)]={'mean_abs_cp':float(abs(a).mean()),'median_abs_cp':float(np.median(abs(a))),'mean_signed_cp':float(a.mean()),'raw_score_std_cp':float(pred.std()),'pearson':float(np.corrcoef(pred,ref)[0,1])}
# Root raw values differ from searched judge: descriptive only, not causal classification.
(p/'paired-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
