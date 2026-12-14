#!/usr/bin/env python3
"""Score an independent QA suite (n6_indep_suite_build.py output) the same way as the 504 quality gate: for every arm and budget
(25k nodes, 100k nodes, 12 ms with Move Overhead 0) one move per position; an independent Stockfish judge (assessment only, no
labels) gives the best score and the loss of each chosen move; gross = best >= -150 and loss >= 150 cp. Reports gross counts per
category and arm, rescued/new errors versus the first arm, and a paired exact sign-test p. Needs an exclusive CPU slot.
Config JSON: {"exe","judge","nets":{"A":..,"B":..},"options":{}} (first net = baseline). Never reads the 504/515 suites."""
import argparse, csv, hashlib, json, math, sys
from pathlib import Path
import chess, chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bt-n6" / "tools"))
from n51_release_holdout import checked_move, judge, write_new  # noqa: E402


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sign_p(res, reg):
    n = res + reg
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(res, reg) + 1)) / 2 ** n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True); ap.add_argument("--suite-sha256", required=True); ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--budgets", nargs="+", default=["25k", "100k", "12ms"])
    ap.add_argument("--cpu-released-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.cpu_released_confirmed: raise SystemExit("exclusive released CPU slot required")
    if sha(a.suite) != a.suite_sha256: raise SystemExit("suite hash mismatch")
    if Path(a.out).exists(): raise FileExistsError(a.out)
    rows = list(csv.DictReader(open(a.suite, encoding="utf-8")))
    cfg = json.loads(Path(a.config).read_text()); names = list(cfg["nets"])
    opts = {"Threads": 1, "Hash": 128, "Move Overhead": 0, "OwnBook": False, **cfg.get("options", {})}
    lim = {"25k": chess.engine.Limit(nodes=25000), "100k": chess.engine.Limit(nodes=100000), "500k": chess.engine.Limit(nodes=500000), "12ms": chess.engine.Limit(time=.012)}
    rep = {"suite_sha256": a.suite_sha256, "exe_sha256": sha(cfg["exe"]), "judge_sha256": sha(cfg["judge"]), "nets": {n: sha(p) for n, p in cfg["nets"].items()}, "options": opts, "results": {}}
    ref = chess.engine.SimpleEngine.popen_uci(cfg["judge"], timeout=60); ref.configure({"Threads": 1, "Hash": 128})
    engs = {}
    try:
        for n in names:
            e = chess.engine.SimpleEngine.popen_uci(cfg["exe"], timeout=60); e.configure({**opts, "EvalFile": cfg["nets"][n]}); e.ping(); engs[n] = e
        for bud in a.budgets:
            items = []
            for i, r in enumerate(rows):
                b = chess.Board(r["fen"])
                order = names[i % len(names):] + names[:i % len(names)]
                sel = {n: checked_move(engs[n], b, lim[bud]) for n in order}
                best, vals = judge(ref, b, {m for m, pv in sel.values()})
                items.append({"fen": r["fen"], "category": r["category"], "judge_best_cp": best,
                              **{n: {"move": m.uci(), "loss_cp": best - vals[m], "gross": best >= -150 and best - vals[m] >= 150} for n, (m, pv) in sel.items()}})
            cats = sorted({x["category"] for x in items}); out = {"gross": {n: sum(x[n]["gross"] for x in items) for n in names}, "by_category": {}, "paired_vs_first": {}}
            for c in cats: out["by_category"][c] = {"n": sum(x["category"] == c for x in items), **{n: sum(x[n]["gross"] for x in items if x["category"] == c) for n in names}}
            for n in names[1:]:
                res = sum(x[names[0]]["gross"] and not x[n]["gross"] for x in items); reg = sum(x[n]["gross"] and not x[names[0]]["gross"] for x in items)
                out["paired_vs_first"][n] = {"rescued": res, "new_errors": reg, "p_two_sided": sign_p(res, reg)}
            rep["results"][bud] = {"summary": out, "rows": items}
            print(bud, json.dumps(out["gross"]), flush=True)
    finally:
        ref.quit()
        for e in engs.values(): e.quit()
    write_new(a.out, rep)


if __name__ == "__main__":
    main()
