"""Research-only expected-points BCE with explicit independently verified provenance.

No WDL byte, filename, GID prefix, score sign or other proxy is used to infer
provenance.  The caller must pass the provenance/score from independently
verified exact row-id or game receipts. Unknown rows contribute no outcomes.
One cluster must denote the independent source/game/root, not merely the
continuation GID for repeated games from a common root. This helper does not
grant WDL training clearance or establish game-strength/three-class WDL.
"""
from __future__ import annotations
import numpy as np

CLASSES = ("natural", "adjudicated", "unknown")

def _validate(pred, outcome, class_, cluster, other=None):
    if any(v is None for v in (pred,outcome,class_,cluster)):
        raise ValueError("explicit prediction, outcome, provenance and source cluster required")
    p=np.asarray(pred,dtype=np.float64)
    y=np.asarray(outcome,dtype=np.float64)
    c=np.asarray(class_,dtype=object)
    g=np.asarray(cluster,dtype=object)
    if p.ndim!=1 or any(v.shape!=p.shape for v in (y,c,g)) or p.size==0:
        raise ValueError("inputs must be nonempty aligned 1-D rows")
    if not np.isfinite(p).all() or ((p<0)|(p>1)).any():
        raise ValueError("predictions must be finite probabilities")
    if any(not isinstance(v,str) or v not in CLASSES for v in c):
        raise ValueError("unrecognized or missing explicit provenance")
    if any(not isinstance(v,str) or not v.strip() for v in g):
        raise ValueError("every row needs an independent source cluster ID")
    unknown=c=="unknown"
    if not np.isnan(y[unknown]).all() or not np.isin(y[~unknown],[0.,.5,1.]).all():
        raise ValueError("verified outcomes must be 0,.5,1 and unknown must be NaN")
    q=None
    if other is not None:
        q=np.asarray(other,dtype=np.float64)
        if q.shape!=p.shape or not np.isfinite(q).all() or ((q<0)|(q>1)).any():
            raise ValueError("paired model predictions must have identical rows and finite probabilities")
    return p,y,c,g,q

def _bce(p,y):
    p=np.clip(p,1e-4,1-1e-4)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))

def _aggregate(values,groups,*,min_clusters,replicates,seed):
    n=len(values)
    empty=dict(rows=0,clusters=0,mean=None,ci95=None,ci_status="no_verified_outcomes")
    if n==0:
        return empty
    # Invariant to row ordering within machine-precision summation.
    keys,idx=np.unique(groups.astype(str),return_inverse=True)
    k=len(keys)
    sums=np.bincount(idx,weights=values,minlength=k)
    counts=np.bincount(idx,minlength=k)
    if (counts<=0).any():
        raise AssertionError("eligible source clusters must have positive denominator")
    mean=float(sums.sum()/counts.sum())
    if k<min_clusters:
        return dict(rows=n,clusters=k,mean=mean,ci95=None,ci_status="too_few_independent_clusters")
    rng=np.random.default_rng(seed)
    boot=np.empty(replicates,dtype=np.float64)
    # Bound index matrix size for large exams.
    batch=max(1,min(128,1_000_000//k))
    for st in range(0,replicates,batch):
        end=min(st+batch,replicates)
        chosen=rng.integers(0,k,size=(end-st,k))
        den=counts[chosen].sum(1)
        if (den<=0).any():
            raise AssertionError("zero-valid bootstrap draw; cannot impute zero loss")
        boot[st:end]=sums[chosen].sum(1)/den
    return dict(rows=n,clusters=k,mean=mean,ci95=[float(v) for v in np.quantile(boot,[.025,.975])],ci_status="cluster_percentile_bootstrap")

def score_expected_points(prediction, outcome, provenance, source_cluster, *,
                          paired_prediction=None, row_ids=None, paired_row_ids=None, min_clusters=10,
                          replicates=2000, seed=5):
    """Report separate natural/adjudicated expected-points BCE.

    With paired_prediction, both models and their A-minus-B loss differences use
    the exact same rows and cluster resamples (same deterministic seed).
    For a paired comparison, explicit unique row_ids and paired_row_ids must
    match exactly in order. The caller must bind these IDs to the immutable
    exact payload, predictions and provenance (e.g. hash+source+row offset);
    this helper verifies identity alignment but cannot establish provenance.
    Outcome uses the side-to-move's expected score, not White score; draw=.5.
    The estimate is row-weighted; bootstrap resamples whole source clusters,
    retaining all within-cluster rows. This assumes independent source clusters.
    Returns undefined CI below min_clusters, never a fabricated lower bound.
    """
    if not isinstance(min_clusters,int) or min_clusters<2 or not isinstance(replicates,int) or replicates<100:
        raise ValueError("min_clusters >=2 and replicates >=100 required")
    p,y,c,g,q=_validate(prediction,outcome,provenance,source_cluster,paired_prediction)
    def ids(values):
        if values is None:
            raise ValueError("explicit immutable row IDs required for paired comparison")
        a=np.asarray(values,dtype=object)
        if a.shape!=p.shape or any(not isinstance(v,str) or not v.strip() for v in a) or len(set(a))!=len(a):
            raise ValueError("row IDs must be nonempty unique aligned strings")
        return a
    if row_ids is not None:
        ids(row_ids)
    if q is not None:
        if not np.array_equal(ids(row_ids),ids(paired_row_ids)):
            raise ValueError("paired row order/identity mismatch")
    elif paired_row_ids is not None:
        raise ValueError("paired row IDs without paired prediction")
    report=dict(metric="expected_points_binary_cross_entropy_not_3class_wdl",
                total_rows=len(p),unknown_rows=int((c=="unknown").sum()),
                min_clusters=min_clusters,bootstrap_replicates=replicates,seed=seed,
                weighting="row_weighted_source_cluster_bootstrap")
    args=dict(min_clusters=min_clusters,replicates=replicates,seed=seed)
    for kind in ("natural","adjudicated"):
        m=c==kind;a=_bce(p[m],y[m]);section=dict(model_a=_aggregate(a,g[m],**args))
        if q is not None:
            b=_bce(q[m],y[m]);section.update(model_b=_aggregate(b,g[m],**args),
                paired_a_minus_b=_aggregate(a-b,g[m],**args))
        report[kind]=section
    return report
