#!/usr/bin/env python3
"""Read-only severity/transition audit of an existing paired quality-gate report.

No engine invocation, no changes to raw rows, no release decision.
Thresholds are diagnostic CP quantities, not calibrated winning probabilities.
"""
import argparse, hashlib, json, math, statistics
from pathlib import Path

THRESHOLDS=(100,150,300,500)
BUDGETS=("25k","12ms")

def integer(x):
    return isinstance(x,int) and not isinstance(x,bool)

def quantile(values,p):
    return sorted(values)[math.ceil(p*len(values))-1] if values else None

def analyze(rows, candidate):
    if not rows or len({r["fen"] for r in rows})!=len(rows):
        raise ValueError("empty or duplicated suite")
    for r in rows:
        best=r["judge_best_cp"]
        if not integer(best):raise ValueError("noninteger judge score")
        for arm in ("A",candidate):
            a=r[arm]
            loss=a["loss_cp"]
            if not integer(loss) or loss<0 or type(a["gross"]) is not bool or a["gross"]!=(best>=-150 and loss>=150):
                raise ValueError("inconsistent score/gross")
            if type(a["completed_pv"]) is not bool:
                raise ValueError("missing completed PV marker")
    eligible=[r for r in rows if r["judge_best_cp"]>=-150]
    def threshold(rs,limit):
        old=sum(r["A"]["loss_cp"]>=limit for r in rs)
        new=sum(r[candidate]["loss_cp"]>=limit for r in rs)
        rescued=sum(r["A"]["loss_cp"]>=limit>r[candidate]["loss_cp"] for r in rs)
        regressed=sum(r[candidate]["loss_cp"]>=limit>r["A"]["loss_cp"] for r in rs)
        return dict(baseline=old,candidate=new,rescued=rescued,new_errors=regressed)
    def transition(rs,from_score,to_score):
        def event(r,arm):
            return r["judge_best_cp"]>=from_score and r["judge_best_cp"]-r[arm]["loss_cp"]<=to_score
        return dict(baseline=sum(event(r,"A") for r in rs),candidate=sum(event(r,candidate) for r in rs),
                    rescued=sum(event(r,"A") and not event(r,candidate) for r in rs),
                    new_errors=sum(not event(r,"A") and event(r,candidate) for r in rs))
    def distribution(rs,arm):
        vals=[r[arm]["loss_cp"] for r in rs]
        return dict(n=len(vals),median=statistics.median(vals) if vals else None,p90=quantile(vals,.90),p95=quantile(vals,.95),
                    worst=max(vals) if vals else None,mean_capped_1000=statistics.mean(min(v,1000) for v in vals) if vals else None)
    pairs=[]
    for r in eligible:
        a,b=r["A"]["loss_cp"],r[candidate]["loss_cp"]
        if b>=150 and (a<150 or b-a>=150):
            pairs.append(dict(fen=r["fen"],category=r["category"],baseline_move=r["A"]["move"],candidate_move=r[candidate]["move"],
                              baseline_loss_cp=a,candidate_loss_cp=b,worsening_cp=b-a))
    pairs.sort(key=lambda r:r["worsening_cp"],reverse=True)
    cats=sorted({r["category"] for r in rows})
    return dict(positions=len(rows),eligible=len(eligible),already_lost=len(rows)-len(eligible),
                severity={str(n):threshold(eligible,n) for n in THRESHOLDS},
                winning_to_nonwinning=transition(rows,150,0),nonlosing_to_losing=transition(rows,-25,-150),
                winning_to_losing=transition(rows,150,-150),
                distribution={a:distribution(eligible,a) for a in ("A",candidate)},
                already_lost_distribution={a:distribution([r for r in rows if r["judge_best_cp"]<-150],a) for a in ("A",candidate)},
                no_completed_pv={a:sum(not r[a]["completed_pv"] for r in rows) for a in ("A",candidate)},
                by_category={c:{str(n):threshold([r for r in eligible if r["category"]==c],n) for n in THRESHOLDS} for c in cats},
                new_or_worsened_gross=pairs)

def audit(report,candidate):
    if candidate=="A" or candidate not in report["nets"]:raise ValueError("unknown candidate")
    stage=report["stage"]
    if stage not in ("dev","holdout"):raise ValueError("wrong stage")
    expected=504 if stage=="dev" else 515
    result={}
    for mode in BUDGETS:
        m=report["results"][mode]
        if len(m["rows"])!=expected:raise ValueError("incomplete suite")
        x=analyze(m["rows"],candidate)
        previous=m["comparisons"][candidate]
        for k,name in (("baseline","baseline"),("candidate","candidate"),("rescued","rescued"),("new_errors","new_errors")):
            if x["severity"]["150"][k]!=previous[name]:raise ValueError("paired count mismatch")
        if x["no_completed_pv"]!={a:m["no_pv"][a] for a in ("A",candidate)}:raise ValueError("PV count mismatch")
        result[mode]=x
    if [r["fen"] for r in report["results"]["25k"]["rows"]]!=[r["fen"] for r in report["results"]["12ms"]["rows"]]:raise ValueError("budget suite mismatch")
    return dict(stage=stage,candidate=candidate,suite_sha256=report["suite_sha256"],nets=report["nets"],
                exe_sha256=report["exe_sha256"],judge_sha256=report["judge_sha256"],results=result,
                lower_gross_both=all(x["severity"]["150"]["candidate"]<x["severity"]["150"]["baseline"] for x in result.values()),
                fewer_severe_or_equal_both=all(x["severity"]["300"]["candidate"]<=x["severity"]["300"]["baseline"] for x in result.values()),
                strict_target_8={mode:x["severity"]["150"]["candidate"]<=8 for mode,x in result.items()},
                strict_target_8_both=all(x["severity"]["150"]["candidate"]<=8 for x in result.values()),
                strict_new_errors_le_2_both=all(x["severity"]["150"]["new_errors"]<=2 for x in result.values()),
                release_approved=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--report",type=Path,required=True);p.add_argument("--candidate",required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    raw=a.report.read_bytes();result=audit(json.loads(raw),a.candidate)
    result["report_sha256"]=hashlib.sha256(raw).hexdigest()
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({m:{k:x[k] for k in ("severity","winning_to_losing","nonlosing_to_losing","no_completed_pv")} for m,x in result["results"].items()},indent=2))
if __name__=="__main__":main()
