#!/usr/bin/env python3
"""Read-only aggregate deduction; no model/tensor/engine loading or timing."""
import hashlib,json,math,statistics
from pathlib import Path
R=Path('day25-expansion');P=R/'agent01-nnue/e081-night-h512/E096-DIAGNOSTIC-AGGREGATE.json';V=R/'agent06-research/QB128-VIRTUAL-INFERENCE.json';L=R/'fresh-pilot/RESEARCH-ONLY-E058-SCREEN/SUMMARY.json'
PINS={str(P):'864f5c647b59d576b452332513cb01ab55e956f4a2c6e67e0639f0ca8dd5b605',str(V):'2354d8e393a6086dad2b8628e30cac5057c2ab43f41d229a0503b5fd022ca337',str(L):'f3330e898ae0e5178f8cda9bebcdb2d5a9bfd294773f8b8680a9c654350401b5'}
def get(p):
 b=p.read_bytes();assert hashlib.sha256(b).hexdigest()==PINS[str(p)];return json.loads(b)
def bound(n,r,k,p):
 # r is final float-grid rounding residual, in old QB64 units.  Integer head
 # unchanged, so new lifted fine grid round(k*(qold+r)) - k*qold = round(k*r)
 # (even k*qold; nearest ties-even). A negative crossing requires |r|>=.5/k.
 th=.5/k;q=r['p95']if p==.95 else r['p50'];assert q>th
 mass=n*(r['mean_abs']-r['mean'])/2
 # Quantile uses np.quantile default linear; if q>th, all values from ceil
 # of fractional order-statistic index through end are strictly >th.
 lower=n-math.ceil((n-1)*p)
 # Ceiling is conservative under summarized float arithmetic, incl threshold ties.
 negmax=math.ceil(max(0,mass)/th+1e-8)
 return dict(new_QB=64*k,coarse_residual_crossing_threshold=th,total_crossings_lower=lower,negative_crossings_upper=negmax,positive_crossings_lower=max(0,lower-negmax),positive_fraction_lower=max(0,1-negmax/lower),negative_residual_l1_mass=mass,abs_fine_step_max=math.ceil(k*r['max_abs']-.5))
def main():
 p=get(P);v=get(V);l=get(L);out={};assert p['matched_rows']==2876 and p['ref_rows']==716
 for k,a in p['arms'].items():
  w=a['layer_vs_init']['w1'];r=w['float_grid_rounding_residual'];assert w['integer_changed']==0 and w['n']==8192 and r['max_abs']<.5
  out[k]=dict(coarse_integer_changes=0,grid_residual=r,plain_vs_integer_mean_abs_cp=a['float_plain_vs_integer']['mean_abs'],plain_vs_integer_signed_mean_cp=a['float_plain_vs_integer']['mean'],qat_grid_vs_integer_max_cp=a['grid_vs_integer']['max_abs'],bounds=[bound(8192,r,2,.95),bound(8192,r,4,.5)])
 prior=[]
 for m in v['models']:
  # Prior report scope only; keys can vary, read only its already computed JSON metadata.
  prior.append(m['seed'] if 'seed'in m else list(m)[:4])
 # Four prior independent reported game screens, not combined rating.
 matches=[dict(seed=x['seed'],contrast=x['contrast'],strict=x['strict'])for x in l['results']]
 print(json.dumps(dict(scope='E096 summary-only deterministic bounds on hypothetical weight crossings, NO actual new fine export/eval or project tensors; old diagnostic not strength',pins=PINS,arms=out,prior_AG06_virtual_rows=v['rows'],prior_AG06_virtual_reference_rows=v['reference_rows'],prior_E058_match_screens=matches,decision='DEFER QB128/QB256 format or training; already tested virtual inference E071, negative E058, no new position-specific evidence; no new run'),indent=2,sort_keys=True))
if __name__=='__main__':main()
