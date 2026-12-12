#!/usr/bin/env python3
"""Static evaluation scale check (no games): the same positions are scored by several nets through the engine's `eval` command; reports mean, std, percentiles,
extremes, mean |eval| and a least-squares slope / correlation of each net against the first one. A slope clearly above 1 means the net spreads centipawns wider,
which moves fixed search margins (RFP, Futility, aspiration window) relative to the position.
usage: n5_eval_scale_check.py ENGINE POSITIONS.jsonl OUT.json NAME=NET [NAME=NET ...] [--limit N]"""
import json, math, statistics, subprocess, sys
args = [x for x in sys.argv[1:] if not x.startswith("--")]; engine, posf, outp = args[:3]; nets = [x.split("=", 1) for x in args[3:]]
lim = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 0
fens = [json.loads(l)["fen"] for l in open(posf, encoding="utf-8")]
if lim: fens = fens[:lim]
def evals(net):
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    send = lambda s: (p.stdin.write(s + "\n"), p.stdin.flush())
    send("uci")
    for l in p.stdout:
        if l.startswith("uciok"): break
    send(f"setoption name EvalFile value {net}"); send("isready")
    for l in p.stdout:
        if l.startswith("readyok"): break
    out = []
    for f in fens:
        send(f"position fen {f}"); send("eval")
        for l in p.stdout:
            if l.startswith("info string eval ") and "NNUE" in l: out.append(int(l.split()[3])); break
    send("quit"); p.wait(timeout=30); return out
res = {n: evals(p) for n, p in nets}
def pct(v, q): s = sorted(v); return s[min(len(s) - 1, int(q * len(s)))]
ref = next(iter(res)); rep = {"positions": len(fens), "source": posf, "nets": {}}
for n, v in res.items():
    d = {"mean": round(statistics.fmean(v), 2), "std": round(statistics.pstdev(v), 2), "min": min(v), "max": max(v), "mean_abs": round(statistics.fmean(abs(x) for x in v), 2),
         "p01": pct(v, .01), "p10": pct(v, .1), "p50": pct(v, .5), "p90": pct(v, .9), "p99": pct(v, .99), "share_abs_gt_300": round(sum(abs(x) > 300 for x in v) / len(v), 4)}
    r = res[ref]; mx, my = statistics.fmean(r), statistics.fmean(v)
    sxx = sum((a - mx) ** 2 for a in r); sxy = sum((a - mx) * (b - my) for a, b in zip(r, v)); syy = sum((b - my) ** 2 for b in v)
    d[f"slope_vs_{ref}"] = round(sxy / sxx, 4); d[f"correlation_vs_{ref}"] = round(sxy / math.sqrt(sxx * syy), 4)
    d[f"mean_abs_diff_vs_{ref}"] = round(statistics.fmean(abs(a - b) for a, b in zip(r, v)), 2)
    rep["nets"][n] = d
json.dump(rep, open(outp, "w"), indent=1); print(json.dumps(rep, indent=1))
