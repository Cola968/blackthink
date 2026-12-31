import numpy as np
from natural_exam import score_expected_points as score
import math
# Original bug: 400 rows, 1 valid. No CI, no zero pseudo-loss.
p=np.full(400,.2);y=np.full(400,np.nan);y[0]=1.;c=['natural']+['unknown']*399;g=[str(i) for i in range(400)]
r=score(p,y,c,g)
a=r['natural']['model_a'];assert a['rows']==1 and a['clusters']==1 and a['ci95'] is None and abs(a['mean']-math.log(5))<1e-12
assert r['adjudicated']['model_a']['mean'] is None
# Provenance classes cannot be combined, and unknown predictions have no effect.
p=[.8,.7,.03,.9,.99,.99];y=[1,0,.5,1,np.nan,np.nan];c=['natural','natural','adjudicated','adjudicated','unknown','unknown'];g=list('abcdef')
r=score(p,y,c,g,min_clusters=2)
assert abs(r['natural']['model_a']['mean']-.7135581778200728)<1e-12
assert abs(r['adjudicated']['model_a']['mean']-(-.5*math.log(.03)-.5*math.log(.97)-math.log(.9))/2)<1e-12
p[-2:]=[0,1];assert score(p,y,c,g,min_clusters=2)==r
# Repeated root is one cluster even if many rows or games.
r=score([.2]*120,[1]*120,['natural']*120,['rootA']*120,min_clusters=2)
assert r['natural']['model_a']['clusters']==1 and r['natural']['model_a']['ci95'] is None
# paired identical models must give exact zero difference at all replicates.
g=['A']*40+['B']*3+['C']*9;p=np.linspace(.1,.8,len(g));y=np.ones(len(g))
r=score(p,y,['natural']*len(g),g,paired_prediction=p,row_ids=list(map(str,range(len(g)))),paired_row_ids=list(map(str,range(len(g)))),min_clusters=2)
a=r['natural']['paired_a_minus_b'];assert a['clusters']==3 and a['mean']==0 and a['ci95']==[0,0]
# paired unequal predictions: compare row-weighted model A minus B and exact resampling from known clusters.
q=np.full(len(g),.65); r=score(p,y,['natural']*len(g),g,paired_prediction=q,row_ids=list(map(str,range(len(g)))),paired_row_ids=list(map(str,range(len(g)))),min_clusters=2,replicates=1000,seed=7)
v=-np.log(p)+np.log(q); S=np.array([v[:40].sum(),v[40:43].sum(),v[43:].sum()]); N=np.array([40,3,9]);I=np.random.default_rng(7).integers(0,3,size=(1000,3));vboot=S[I].sum(1)/N[I].sum(1)
a=r['natural']['paired_a_minus_b'];assert abs(a['mean']-v.mean())<1e-12 and np.allclose(a['ci95'],np.quantile(vboot,[.025,.975]))
# All unknown => no denominator, CI undefined; never zero.
r=score([.1,.9],[np.nan,np.nan],['unknown','unknown'],['A','B'],paired_prediction=[.9,.1],row_ids=["a","b"],paired_row_ids=["a","b"])
assert all(r[k]['paired_a_minus_b']['ci95'] is None and r[k]['paired_a_minus_b']['mean'] is None for k in ('natural','adjudicated'))
# Invalid/missing provenance, unknown result mistakenly provided, unknown NaN in known, misaligned pair etc rejected.
bad=[
([.1],[1],None,['A'],{}),([.1],[1],[''],['A'],{}),([.1],[1],['natural'],[None],{}),
([.1],[1],['unknown'],['A'],{}),([.1],[np.nan],['natural'],['A'],{}),
([.1],[.3],['adjudicated'],['A'],{}),([1.2],[1],['natural'],['A'],{}),
([.1],[1],['natural'],['A'],{'paired_prediction':[.2,.3]}),
([.1],[1],['natural'],['A'],{'min_clusters':1}),
([.1],[1],['natural'],['A'],{'paired_prediction':[.2]}),
([.1,.2],[1,0],['natural','natural'],['A','B'],{'paired_prediction':[.2,.3],'row_ids':['x','y'],'paired_row_ids':['y','x']}),
([.1,.2],[1,0],['natural','natural'],['A','B'],{'paired_prediction':[.2,.3],'row_ids':['x','x'],'paired_row_ids':['x','x']})]
for p,y,c,g,kw in bad:
 try:score(p,y,c,g,**kw)
 except ValueError:pass
 else:raise AssertionError((p,y,c,g,kw))
print('PASS: sparse-valid, explicit provenance separation, unknown exclusion, cluster independence, paired identical and unequal, no denominator, twelve invalid inputs incl missing/reordered/duplicate pair IDs')
