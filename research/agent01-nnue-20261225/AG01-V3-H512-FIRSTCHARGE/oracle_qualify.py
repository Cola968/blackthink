"""Read-only V3 teacher statistics from independently checked AG05 receipts.

No new searches, students or approvals. For 80k report the incremental comparison
against 40k on the same conditional IDs, never a population or strength estimate.
"""
import argparse
import json
import math
from pathlib import Path
import random
from statistics import mean

from night_plan import need, sha


def read_checked(path, expected):
    need(sha(path) == expected, "mismatched receipt SHA")
    data = json.loads(path.read_bytes())
    need(data["independent_replay"] is True and data["run"] == "AG05-V3-MATCHED-TEACHER-DEV-20261225"
         and data["status"] == "MATCHED_PROXY_REVIEW_PENDING", "requires AG05 --mode verify")
    for field in ("training_authorized", "production_approved", "champion_approved"):
        need(data[field] is False, "unexpected scope")
    return data


def clip(cp):
    return min(1000, max(-1000, cp))


def loss(cp):
    return 1/(1+math.exp(-clip(cp)/400))


def sign(x):
    return (x>0)-(x<0)


def metrics(rows, low, high):
    n = len(rows)
    need(n > 0 and n == len({r["game_id"] for r in rows}), "need one row per game")
    def error_diff(row, f, power=1):
        target = f(row["ref200"])
        def error(name):
            return abs(f(row[name])-target)**power
        return error(high)-error(low)
    d = [error_diff(r, int) for r in rows]
    rng = random.Random(260125730)
    boot = sorted(sum(d[rng.randrange(n)] for _ in range(n))/n for _ in range(2000))
    def sign_rate(name):
        return mean(int(sign(r[name])==sign(r["ref200"])) for r in rows)
    return dict(rows=n, raw_delta_cp=mean(d), paired_ci95_cp=[boot[49],boot[1949]],
                clipped_delta_cp=mean(error_diff(r,clip) for r in rows),
                soft_mse_delta=mean(error_diff(r,loss,2) for r in rows),
                sign_agreement_delta=sign_rate(high)-sign_rate(low))


def read_panel(folder, report, depth):
    path = folder / "MATCHED-RESULTS.jsonl"
    need(report["candidate_nodes"] == depth and sha(path)==report["matched_sha256"],
         "wrong depth or changed score file")
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    n = len(rows)
    attempts = report["attempts"]
    need(n == report["matched"] and n+sum(report["excluded"].values()) == attempts
         and 0 < n <= attempts <= (768 if depth==40000 else 256)
         and n*depth <= report["actual_nodes"] <= attempts*depth, "invalid row/node accounting")
    need(len({r["id"] for r in rows})==len({r["game_id"] for r in rows})==n,
         "duplicate game/position")
    for r in rows:
        need(r["candidate_nodes"]==depth and r["depth"]>=2 and r["id"] and r["game_id"],
             "nonexact teacher")
        for field in ("cp20","cp40","ref200") + (("cp80",) if depth==80000 else ()):
            need(type(r[field]) is int and abs(r[field])<31872, "invalid or mate score")
        need(r["phase"] in ("opening","middlegame","endgame") and r["stm"] in ("white","black"),
             "invalid stratum")
    return rows


def qualify(rows):
    need(all(r["group"]=="uniform_dev" for r in rows), "conditional sample is not uniform")
    m = metrics(rows, "cp20","cp40")
    checks = dict(sample=len(rows)>=512, raw=m["raw_delta_cp"]<=-5,
                  upper=m["paired_ci95_cp"][1]<0, clipped=m["clipped_delta_cp"]<=0,
                  soft=m["soft_mse_delta"]<=0, sign=m["sign_agreement_delta"]>=0)
    strata = {}
    for key in ("phase","stm","eval_margin20"):
        for val in sorted({r[key] for r in rows}):
            part = [r for r in rows if r[key]==val]
            strata[key+"."+val] = dict(rows=len(part), delta_cp=mean(
                abs(r["cp40"]-r["ref200"])-abs(r["cp20"]-r["ref200"]) for r in part))
    return dict(comparison="40k minus 20k", metrics=m, checks=checks, strata=strata,
                outcome="REVIEW_PHASE_AND_BUCKET_BIAS" if all(checks.values()) else "NO_QUALIFICATION",
                note="Sign check is conservative. Material-bucket data absent. Human review still required.")


def conditional(rows, extra, selection):
    base = {r["id"]:r for r in rows}
    groups = {r["id"]:r["group"] for r in selection}
    need(len(groups)==len(selection) and set(groups)<=set(base), "invalid 80k plan")
    for r in extra:
        need(r["id"] in groups and r["group"]==groups[r["id"]] and
             all(r[k]==base[r["id"]][k] for k in ("game_id","ref200","cp20","cp40","phase","stm")),
             "80k arm changed frozen inputs")
    out={}
    for group in ("high_disagreement","stable_control"):
        subset = [r for r in extra if r["group"]==group]
        need(32<=len(subset)<=128, "insufficient conditional games")
        out[group] = metrics(subset,"cp40","cp80")
    need(sum(m["rows"] for m in out.values())==len(extra), "unexpected conditional group")
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    for k in ("40","80"):
        parser.add_argument("--verify"+k, type=Path, required=k=="40")
        parser.add_argument("--sha"+k, required=k=="40")
    args=parser.parse_args()
    base=args.root/"day25-expansion"
    d40=base/"agent05-v3-compare-40000"
    r40=read_checked(args.verify40,args.sha40)
    rows=read_panel(d40,r40,40000)
    result=qualify(rows)
    need(math.isclose(result["metrics"]["raw_delta_cp"],r40["stats"]["delta_raw"],abs_tol=1e-10)
         and result["metrics"]["paired_ci95_cp"]==r40["stats"]["game_bootstrap95"],
         "recomputed primary result disagrees with AG05")
    result.update(training_authorized=False, champion_approved=False, receipt_sha256=args.sha40,
                  extra_40k_nodes=r40["actual_nodes"], excluded40=r40["excluded"],
                  scope="Dev only against correlated own Gen13 200k reference; no Elo")
    need(bool(args.verify80)==bool(args.sha80), "incomplete optional 80k inputs")
    if args.verify80:
        d80=base/"agent05-v3-compare-80000"
        r80=read_checked(args.verify80,args.sha80)
        path=d40/"OPTIONAL-80K-PLAN.jsonl"
        contract=json.loads((d80/"CONTRACT.json").read_bytes())
        need(r40["pins"]==r80["pins"] and contract["prior40_verify_sha256"]==args.sha40
             and sha(path)==r40["optional80_plan_sha256"], "80k is not paired with this 40k panel")
        extra=read_panel(d80,r80,80000)
        selection=[json.loads(line) for line in path.read_bytes().splitlines()]
        result.update(conditional_80_minus_40=conditional(rows,extra,selection),
                      receipt80_sha256=args.sha80, extra_80k_nodes=r80["actual_nodes"],
                      excluded80=r80["excluded"])
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
