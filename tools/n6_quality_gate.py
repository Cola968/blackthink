#!/usr/bin/env python3
"""Compare NNUE widths on one frozen search; never start training or matches.
Run scoring ONLY after exclusive CPU ownership has been established.
"""
import argparse
import collections
import hashlib
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITES = {
    "dev": ("n5-recovery-504.csv", 504, "a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76"),
    "holdout": ("n51_prospective_515.csv", 515, "4555d25df74f59a2ca18612dff17c7669fd95452a2740102f99bd28be0f5cc2c"),
}


def sha(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def paired(items, name):
    """Same positions for both arms; exact two-sided McNemar sign test."""
    old = sum(r["A"]["gross"] for r in items)
    new = sum(r[name]["gross"] for r in items)
    rescued = sum(r["A"]["gross"] and not r[name]["gross"] for r in items)
    regressed = sum(not r["A"]["gross"] and r[name]["gross"] for r in items)
    n = rescued + regressed
    p = min(1., 2 * sum(math.comb(n, k) for k in range(min(rescued, regressed)+1)) / (2**n)) if n else 1.
    return {"positions":len(items), "baseline":old, "candidate":new,
            "rescued":rescued, "new_errors":regressed, "net_reduction":old-new,
            "relative_reduction":None if old==0 else (old-new)/old,
            "mcnemar_exact_two_sided_p":p}


FOCUS_CATEGORIES = frozenset(("quiet_defence", "convert"))
MILESTONES = {
    "stage_1": {"max_gross": 11, "max_new": 2, "min_focus_reduction_pct": 50},
    "stage_2": {"max_gross": 5, "max_new": 1, "min_focus_reduction_pct": 75},
}


def milestones(items, name):
    """Fixed 504-position development goals, relative to paired WDL15 A.

    Unknown categories or an empty baseline cannot prove a reduction.
    Target achievement is separate from the advancement and release gates.
    """
    categories = {r["category"] for r in items}
    if len(items) != SUITES["dev"][1] or not FOCUS_CATEGORIES <= categories:
        raise ValueError("Milestones require the complete categorized 504 suite")
    overall = paired(items, name)
    focus = paired([r for r in items if r["category"] in FOCUS_CATEGORIES], name)
    result = {}
    for tier, target in MILESTONES.items():
        checks = {
            "gross": overall["candidate"] <= target["max_gross"],
            "new_errors": overall["new_errors"] <= target["max_new"],
            "focus_reduction": (
                100 * focus["net_reduction"] >= target["min_focus_reduction_pct"] * focus["baseline"]
                if focus["baseline"] else None
            ),
        }
        result[tier] = {"target": dict(target), "checks": checks,
                        "achieved": all(v is True for v in checks.values())}
    return {"focus_categories": sorted(FOCUS_CATEGORIES),
            "focus": focus, "milestones": result}


def score(a):
    import chess
    import chess.engine
    from contextlib import ExitStack
    from n51_release_holdout import rows, key, checked_move, cp, write_new
    from n6_judge_cache import JudgeCache, adjudicate

    filename, count, digest = SUITES[a.stage]
    suite = ROOT / "tests" / "data" / filename
    if sha(suite) != digest:
        raise ValueError("Frozen suite hash mismatch")
    positions = rows(suite)
    if len(positions) != count or len({key(chess.Board(r["fen"])) for r in positions}) != count:
        raise ValueError("Wrong suite size or duplicate positions")
    cfg = json.loads(Path(a.config).read_text())
    names = ["A"] + a.candidate
    if len(set(names)) != len(names):
        raise ValueError("Duplicate arm")
    if a.stage == "holdout":
        if len(a.candidate) != 1 or not a.audit or not a.dev_report:
            raise ValueError("Select exactly one candidate before opening holdout")
        audit = json.loads(Path(a.audit).read_text())
        if not audit["pass"] or audit["overlaps"] or audit["suite_sha256"] != digest or not audit["packs"]:
            raise ValueError("Holdout provenance audit failed")
        dev = json.loads(Path(a.dev_report).read_text())
        if dev["stage"] != "dev" or dev["suite_sha256"] != SUITES["dev"][2]:
            raise ValueError("Missing or stale dev report")
    if Path(a.out).exists():
        raise FileExistsError(a.out)
    # Same binary and options for each network, including both widths.
    exe = Path(cfg["exe"]).resolve()
    exe_sha = sha(exe)
    nets = {n: Path(cfg["nets"][n]).resolve() for n in names}
    net_hashes = {n:sha(p) for n,p in nets.items()}
    opts = {"Threads":1,"Hash":128,"Move Overhead":0,"OwnBook":False,**cfg.get("options",{})}
    if any(opts[k]!=v for k,v in {"Threads":1,"Hash":128,"Move Overhead":0,"OwnBook":False}.items()) or "EvalFile" in opts:
        raise ValueError("Invalid shared options; EvalFile is per arm")
    judge_path = Path(cfg["judge"]).resolve()
    judge_sha = sha(judge_path)
    if a.stage == "holdout":
        if (dev["exe_sha256"] != exe_sha or dev["judge_sha256"] != judge_sha or
            dev["options"] != opts or any(dev["nets"][n] != h for n,h in net_hashes.items())):
            raise ValueError("Candidate, baseline or judge changed since dev scoring")
    report = {"stage":a.stage,"suite_sha256":digest,"exe_sha256":exe_sha,
              "judge_sha256":judge_sha, "nets":net_hashes,"options":opts,
              "audit_sha256":sha(a.audit) if a.audit else None,"results":{}}
    ref_cache = JudgeCache()
    cache_enabled = getattr(a,"cache_judge",False)
    with ExitStack() as stack:
        ref=stack.enter_context(chess.engine.SimpleEngine.popen_uci(str(judge_path),timeout=60))
        if "stockfish" not in ref.id.get("name","").lower():
            raise ValueError("Require independent Stockfish judge")
        ref.configure({"Threads":1,"Hash":128})
        engines={}
        for n in names:
            e=stack.enter_context(chess.engine.SimpleEngine.popen_uci(str(exe),timeout=60))
            e.configure({**opts,"EvalFile":str(nets[n])})
            e.ping()
            engines[n]=e
        for mode,limit in (("25k",chess.engine.Limit(nodes=25000)),("12ms",chess.engine.Limit(time=.012))):
            items=[]
            for i,r in enumerate(positions):
                b=chess.Board(r["fen"])
                if not b.is_valid() or b.is_game_over():
                    raise ValueError(f"Invalid test position {i}")
                # Rotate order to mitigate systematic thermal/timing drift.
                order=names[i%len(names):]+names[:i%len(names)]
                selected={n:checked_move(engines[n],b,limit) for n in order}
                # Fixed nodes, one judge thread, fresh game per query. Only reuse
                # within this run with identical reference executable/options.
                def evaluate(nodes, move):
                    def run():
                        opts = {} if move is None else {"root_moves":[move]}
                        return cp(ref.analyse(b,chess.engine.Limit(nodes=nodes),game=object(),**opts),b.turn)
                    if not cache_enabled:
                        return run()
                    return ref_cache.get(b.fen(en_passant="fen"), nodes,
                                         None if move is None else move.uci(), run)
                best, values=adjudicate({m for m,pv in selected.values()},evaluate)
                items.append({"fen":b.fen(),"category":r.get("category",r.get("phase","unknown")),
                              "judge_best_cp":best,**{
                    n:{"move":m.uci(),"completed_pv":pv,"loss_cp":best-values[m],
                       "gross":best>=-150 and best-values[m]>=150}
                    for n,(m,pv) in selected.items()}})
            bycat={cat:[r for r in items if r["category"]==cat] for cat in sorted({r["category"] for r in items})}
            comparisons={n:{**paired(items,n),"by_category":{c:paired(rs,n) for c,rs in bycat.items()}} for n in a.candidate}
            if a.stage == "dev":
                for n in a.candidate:
                    comparisons[n]["quality_milestones"] = milestones(items, n)
            report["results"][mode]={"rows":items,"comparisons":comparisons,
                "no_pv":{n:sum(not r[n]["completed_pv"] for r in items) for n in names}}
            print(mode, json.dumps({n:{k:v for k,v in d.items() if k!="by_category"} for n,d in comparisons.items()}),flush=True)
    # This is an advance-to-match signal, not release approval or proof of Elo.
    report["quality_screen"] = {n:all(report["results"][mode]["comparisons"][n]["net_reduction"] > 0
                                     for mode in ("25k","12ms")) for n in a.candidate}
    report["dev_target_11_at_25k"]={n:report["results"]["25k"]["comparisons"][n]["candidate"]<=11 for n in a.candidate} if a.stage=="dev" else None
    # Fixed-node milestone is the primary target; time-budget milestone
    # remains separately visible in results, never summed with node results.
    report["dev_milestones_at_25k"] = {
        n: report["results"]["25k"]["comparisons"][n]["quality_milestones"]["milestones"]
        for n in a.candidate
    } if a.stage == "dev" else None
    report["judge_cache"]={"enabled":cache_enabled, **ref_cache.stats()}
    report["release_approved"]=False
    write_new(a.out,report)


def candidate_name(value):
    if value == "A" or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,31}", value):
        raise argparse.ArgumentTypeError("candidate must be a distinct uppercase arm name, e.g. N6_H512_5M")
    return value

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage",choices=SUITES,required=True)
    p.add_argument("--candidate",type=candidate_name,nargs="+",required=True)
    p.add_argument("--config",required=True)
    p.add_argument("--audit")
    p.add_argument("--dev-report")
    p.add_argument("--out",required=True)
    p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    p.add_argument("--cache-judge",action="store_true",help="opt-in same-run deterministic reference cache; validate on pinned judge first")
    a=p.parse_args()
    if not a.exclusive_cpu_confirmed:
        p.error("Do not start until all other time tests/training are finished")
    score(a)


if __name__=="__main__":
    main()

