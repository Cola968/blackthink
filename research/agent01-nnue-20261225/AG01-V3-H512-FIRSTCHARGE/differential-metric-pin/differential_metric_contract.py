#!/usr/bin/env python3
"""Synthetic-only reference for the prospective differential target gate.

No CLI/data loading, training, or admission. Preregistered metric semantics
only; actual admission/provenance and independent lease remain mandatory.
"""
import math
import random
import statistics

SCALE = 400.0
EPS = 1e-6
TEACHER_CLIP = 1000.0
AG01_CLIP = 10000.0  # numerical cap in pinned audit_e096.py; not label clipping
AG06_CLIP = 1000.0   # separate retrospective diagnostic ONLY
BOOTSTRAP_SEED = 74141
BOOTSTRAP_DRAWS = 4000


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def clip(v, cap):
    return min(cap, max(-cap, v))


def sigmoid_cp(v, cap=AG01_CLIP):
    need(math.isfinite(v), 'nonfinite cp')
    return 1.0 / (1.0 + math.exp(-clip(v, cap) / SCALE))


def target(base, t20, t40):
    need(all(math.isfinite(x) for x in (base, t20, t40)), 'nonfinite cp')
    need(abs(t20) < 31872 and abs(t40) < 31872, 'mate-like label')
    # Match the existing differential_target.py operation order exactly.
    raw_p = sigmoid_cp(base) + sigmoid_cp(clip(t40, TEACHER_CLIP)) - sigmoid_cp(clip(t20, TEACHER_CLIP))
    p = min(1.0 - EPS, max(EPS, raw_p))
    implied = SCALE * math.log(p / (1.0 - p))
    return raw_p, p, implied


def probability_sqerror(pred, ref, cap=AG01_CLIP):
    return (sigmoid_cp(pred, cap) - sigmoid_cp(ref, cap)) ** 2


def compare_rows(pred, base, ref):
    """Row-level differences: <0 means improvement; raw cp remains unbounded."""
    need(all(len(v) == len(ref) and len(v) > 0 for v in (pred, base)), 'unmatched rows')
    need(all(math.isfinite(x) for v in (pred, base, ref) for x in v), 'nonfinite score')
    raw_d = [abs(p-r)-abs(b-r) for p,b,r in zip(pred,base,ref)]
    mse01_d = [probability_sqerror(p,r)-probability_sqerror(b,r) for p,b,r in zip(pred,base,ref)]
    mse06_d = [probability_sqerror(p,r,AG06_CLIP)-probability_sqerror(b,r,AG06_CLIP) for p,b,r in zip(pred,base,ref)]
    # The audit diagnostic labels are intentionally not interchangeable.
    return raw_d, mse01_d, mse06_d


def bootstrap95(d):
    """Reuse E096 matched_dev_gate.py draw contract; one unique game/row."""
    need(len(d)>0 and all(math.isfinite(v) for v in d), 'empty or nonfinite bootstrap')
    rng = random.Random(BOOTSTRAP_SEED)
    draw = sorted(statistics.mean(rng.choices(d,k=len(d))) for _ in range(BOOTSTRAP_DRAWS))
    return [draw[99],draw[3899]]


def validate_slots(ids, games, ref):
    n=len(ref)
    need(n>=512 and len(ids)==len(games)==n, 'requires >=512 matched fresh rows')
    need(len(set(ids))==len(set(games))==n, 'requires unique id and one reference position/game')
    need(all(isinstance(x,str) and bool(x) for x in list(ids)+list(games)), 'reference keys missing')
    need(all(type(v) is int and abs(v)<30000 for v in ref), 'reference not finite exact nonmate integer')
    return n


def algebraic_feasibility(ids, games, base, t20, t40, ref):
    """Mathematical gate ONLY, not a provenance verifier or launch approval.

    Call only after AG07 frozen game-disjoint/full-path/actual node checks; see
    prereg. Mate-like and nonexact teacher labels are excluded upstream. This
    helper requires integer cp labels and static scores, does not recompute.
    """
    n=validate_slots(ids,games,ref)
    need(all(len(v)==n and all(type(x) is int for x in v) for v in (base,t20,t40)), 'matched exact integer arrays required')
    targets=[target(b,a,c) for b,a,c in zip(base,t20,t40)]
    implied=[x[2] for x in targets]
    raw_d,mse01_d,mse06_d=compare_rows(implied,base,ref)
    raw=statistics.mean(raw_d); ci=bootstrap95(raw_d)
    m01=statistics.mean(mse01_d); m06=statistics.mean(mse06_d)
    # Equivalently compare p_target directly to sigmoid(ref), since |implied|
    # <= 5527cp for EPS=1e-6, but use same transform as audit_e096.py.
    diagnostic = {}
    for name,pred in (('all',lambda r:True),('near_equal_absref_lt100',lambda r:abs(r)<100),('absref_100_to_lt300',lambda r:100<=abs(r)<300),('absref_300_to_lt1000',lambda r:300<=abs(r)<1000),('tail_absref_ge1000',lambda r:abs(r)>=1000)):
        idx=[i for i,r in enumerate(ref) if pred(r)]
        diagnostic[name] = dict(n=len(idx),raw_delta_sum_cp=math.fsum(raw_d[i] for i in idx),sigmoid01_delta_sum=math.fsum(mse01_d[i] for i in idx),sigmoid06_delta_sum=math.fsum(mse06_d[i] for i in idx),teacher20_clip_changed=sum(abs(t20[i])>TEACHER_CLIP for i in idx),teacher40_clip_changed=sum(abs(t40[i])>TEACHER_CLIP for i in idx),teacher_diff_erased=sum(t20[i]!=t40[i] and clip(t20[i],TEACHER_CLIP)==clip(t40[i],TEACHER_CLIP) for i in idx),base_abs_gt1000=sum(abs(base[i])>1000 for i in idx),ref_abs_gt1000=sum(abs(ref[i])>1000 for i in idx),lower_clamp_changed=sum(targets[i][0]<EPS for i in idx),upper_clamp_changed=sum(targets[i][0]>1-EPS for i in idx),at_lower_bound=sum(targets[i][1]==EPS for i in idx),at_upper_bound=sum(targets[i][1]==1-EPS for i in idx))
    return dict(n=n,raw_mae_delta_cp=raw,paired_game_bootstrap95=ci,prospective_sigmoid01_mse_delta=m01,retrospective_sigmoid06_mse_delta_diagnostic_only=m06,pass_algebraic_only=raw<=-1 and ci[1]<0 and m01<=0,diagnostic=diagnostic)


def candidate_dev_contrasts(ids, games, base, controls, candidates, ref):
    """Numerical portion of preregistered two-seed dev-only gate, no launch.

    Controls must separately prove same-seed E096 absolute40k BNNs and
    candidates new exact exports; checkpoints/UCI/Q3 proofs live upstream.
    Soft MSE must be nonworse on EACH seed in EACH contrast, not pooled.
    """
    n=validate_slots(ids,games,ref)
    need(len(controls)==len(candidates)==2, 'seed order exactly 79,83')
    need(all(len(v)==n and all(type(x) is int for x in v) for v in [base,*controls,*candidates]), 'matched integer predictions required')
    reports={}
    for name,baselines in (('E096_same_seed_absolute40k',controls),('original_Gen13',[base,base])):
        raw=[]; results=[]
        for seed,p,b in zip((79,83),candidates,baselines):
            raw_d,m01,m06=compare_rows(p,b,ref);raw.append(raw_d)
            delta=statistics.mean(raw_d); changed=sum(x!=y for x,y in zip(p,b)); mag=statistics.mean(abs(x-y) for x,y in zip(p,b)); soft=statistics.mean(m01)
            results.append(dict(seed=seed,mae_delta_cp=delta,changed=changed,mean_abs_eval_change_cp=mag,prospective_sigmoid01_mse_delta=soft,retrospective_sigmoid06_mse_delta_diagnostic_only=statistics.mean(m06),seed_gate=(changed>=max(50,math.ceil(.1*n)) and mag>=1 and delta<=-1 and soft<=0)))
        # Same game appears across both seeds, so pool by game, not 2N IID.
        ci=bootstrap95([(a+b)/2 for a,b in zip(*raw)])
        reports[name]=dict(seed_results=results,pooled_game_bootstrap95=ci,contrast_pass=all(x['seed_gate'] for x in results) and ci[1]<0)
    return dict(n=n,pass_numerical_dev_gate_only=all(x['contrast_pass'] for x in reports.values()),contrasts=reports)


def selftest():
    import json
    checks=[]
    def ck(name, ok):
        assert ok,name
        checks.append(name)
    def approx(a,b):
        return math.isclose(a,b,abs_tol=1e-15,rel_tol=1e-12)
    # Independent exact scalar expectations: sigma(1000/400)=1/(1+exp(-2.5)).
    s1000=1/(1+math.exp(-2.5));s1600=1/(1+math.exp(-4.0))
    ck('AG01 prediction and reference numeric cap is 10000',approx(probability_sqerror(1000,1600),(s1000-s1600)**2) and sigmoid_cp(12000)==sigmoid_cp(10000))
    ck('AG06 prediction AND reference clip is 1000',probability_sqerror(1000,1600,AG06_CLIP)==0 and approx(probability_sqerror(0,1600,AG06_CLIP),(.5-s1000)**2))
    ck('AG01 baseline static >1000 is retained, no label clip',target(1600,2000,3000)[2]>1500 and approx(target(1600,2000,3000)[1],s1600))
    ck('±1000 teacher clip erases raw same-tail corrections',approx(target(-1600,-2000,-3000)[1],sigmoid_cp(-1600)) and approx(target(0,1000,9000)[1],.5))
    lo=target(-1800,1000,-1000); hi=target(1800,-1000,1000)
    ck('lower bound and upper bound cannot exceed valid probabilities',lo[0]<EPS and lo[1]==EPS and hi[0]>1-EPS and hi[1]==1-EPS)
    ck('implied target finite near ±5526cp, no extra clipping for raw MAE',abs(lo[2]+hi[2])<2e-8 and 5526<hi[2]<5527)
    ck('AG01 transform implied logit equals clamped p* including endpoints',approx(sigmoid_cp(lo[2]),lo[1]) and approx(sigmoid_cp(hi[2]),hi[1]))
    # Two synthetic rows with opposing effects: AG06 hides a tail gain and
    # therefore changes the sign of the aggregate probability MSE difference.
    d,a,b=compare_rows([1600,10],[1000,0],[1600,0]);ck('sign disagreement demonstrates non-equivalence of metric conventions',statistics.mean(a)<0<statistics.mean(b) and d==[-600,10])
    ids=[f'synthetic-id-{i}' for i in range(512)];games=[f'synthetic-game-{i}' for i in range(512)]
    ok=algebraic_feasibility(ids,games,[0]*512,[0]*512,[100]*512,[100]*512)
    ck('synthetic all-row correction satisfies exact raw≥1cp/CI upper<0/AG01 nonworse gate',ok['pass_algebraic_only'] and approx(ok['raw_mae_delta_cp'],-100) and ok['paired_game_bootstrap95'][1]<0 and ok['prospective_sigmoid01_mse_delta']<0)
    unchanged=algebraic_feasibility(ids,games,[0]*512,[0]*512,[0]*512,[100]*512)
    ck('synthetic identity target cannot pass even with nonworse MSE',not unchanged['pass_algebraic_only'] and unchanged['raw_mae_delta_cp']==0 and unchanged['prospective_sigmoid01_mse_delta']==0)
    # A giant implied shift can worsen raw cp even when saturating probabilities
    # conceal errors; guard retains the raw cp gate.
    bound=algebraic_feasibility(ids,games,[1800]*512,[-1000]*512,[1000]*512,[1900]*512)
    ck('clamped upper bound is counted; raw-MAE-worse stops even if transformed score seems plausible',not bound['pass_algebraic_only'] and bound['raw_mae_delta_cp']>0 and bound['diagnostic']['tail_absref_ge1000']['upper_clamp_changed']==512)
    post=candidate_dev_contrasts(ids,games,[0]*512,[[20]*512,[25]*512],[[100]*512,[100]*512],[100]*512)
    ck('both paired seeds and both contrasts positive in synthetic numerical dev gate',post['pass_numerical_dev_gate_only'])
    fail=candidate_dev_contrasts(ids,games,[0]*512,[[20]*512,[25]*512],[[100]*512,[25]*512],[100]*512)
    ck('one seed cannot rescue the nonmoving second seed even with favorable pooled CI',not fail['pass_numerical_dev_gate_only'] and fail['contrasts']['E096_same_seed_absolute40k']['pooled_game_bootstrap95'][1]<0 and not fail['contrasts']['E096_same_seed_absolute40k']['seed_results'][1]['seed_gate'])
    for name, args in [('duplicate_game',(ids,games[:-1]+games[-2:-1],[0]*512,[0]*512,[100]*512,[100]*512)),('short_panel',(ids[:-1],games[:-1],[0]*511,[0]*511,[100]*511,[100]*511)),('mate_like_label',(ids,games,[0]*512,[31872]*512,[100]*512,[100]*512)),('mate_like_ref',(ids,games,[0]*512,[0]*512,[100]*512,[30000]*512))]:
        try: algebraic_feasibility(*args)
        except ValueError: checks.append(name+' rejected')
        else: raise AssertionError(name)
    print(json.dumps(dict(scope='SYNTHETIC ONLY; no actual reference, no data admission or training',passed=len(checks),checks=checks,examples={'opposite_sign_mse_delta_AG01':statistics.mean(a),'opposite_sign_mse_delta_AG06':statistics.mean(b),'positive_feasibility':{k:v for k,v in ok.items() if k!='diagnostic'},'identity_fails':{k:v for k,v in unchanged.items() if k!='diagnostic'},'upper_clamp_fails':{k:v for k,v in bound.items() if k!='diagnostic'}}),sort_keys=True,indent=2))


if __name__=='__main__':
    selftest()
