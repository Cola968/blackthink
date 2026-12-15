"""Counterfactual only: how original lambda=.25 objective responds to a half-point
WDL disagreement on 20k H256 proxy labels. No assumptions about actual pack WDL."""
import argparse,csv,json,math,statistics
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pairs',required=True);p.add_argument('--replay',required=True);p.add_argument('--out',required=True);a=p.parse_args()
rr={(r['idx'],r['role']):int(r['parent_value']) for r in csv.DictReader(open(a.replay),delimiter='\t') if r['budget']=='20000'}
sigmoid=lambda v:1/(1+math.exp(-max(-60,min(60,v/400))))
rows=[]
for r in csv.DictReader(open(a.pairs),delimiter='\t'):
    if r['gross_net']!='H512':continue
    ix=r['idx'];g,b=rr[ix,'good'],rr[ix,'bad'];gap=sigmoid(g)-sigmoid(b)
    rows.append({'idx':ix,'teacher_cp_good':g,'teacher_cp_bad':b,'teacher_probability_gap':gap,
                 'mixed_gap_if_half_point_against_good':.75*gap-.125,
                 'lambda_threshold_for_hypothetical_flip':gap/(.5+gap)})
res={'n':len(rows),'median_teacher_probability_gap':statistics.median(r['teacher_probability_gap'] for r in rows),
     'half_point_counterfactual_wdl_flips_at_lambda_025':sum(r['mixed_gap_if_half_point_against_good']<0 for r in rows),
     'rows':rows,'warning':'The WDL of these hypothetical child positions is not available; this is sensitivity only, not a measured training-label reversal.'}
Path(a.out).write_text(json.dumps(res,indent=2)+'\n');print({k:v for k,v in res.items() if k!='rows'})
