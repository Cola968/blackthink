#!/usr/bin/env python3
"""Restart-safe SPSA tuning of integer UCI spin options by paired self-play (candidate = theta+, baseline = theta-), same binary and same net.

  spsa.py --engine BIN --net NET --params params.json --state spsa_state.json [--iterations 400] [--pairs 8] [--tc 3+0.03 | --nodes 5000]
          [--concurrency 3] [--openings tools/openings/balanced_8ply.txt] [--seed 1]
  spsa.py --selftest        # optimiser check on a synthetic noisy objective, no engine needed

params.json: [{"name": "RFPMargin", "start": 80, "min": 0, "max": 400, "c": 12, "r": 0.5}, ...]   (c = perturbation size in option units at iteration 1,
r = step size in option units per unit of result at iteration 1; both decay with the usual SPSA exponents 0.101 / 0.602).
Iteration k: Delta_i = +-1 (seeded by k, hence reproducible after a restart); theta+- = clamp(round(theta +- c_i Delta_i)); play `pairs` opening pairs (both colours) of
theta+ vs theta-; R = 2 * (score of theta+ in [0,1]) - 1; theta_i += r_i * R * Delta_i / k^0.602 ... The state file (theta, k, history) is rewritten after every iteration.
SPSA only PROPOSES values: nothing is adopted without the SPRT protocol of the plans (candidate vs unchanged defaults, replication on the confirm opening set, 10+0.1).
"""
import argparse
import json
import math
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

GAMMA, ALPHA = 0.101, 0.602


def clamp_round(v, lo, hi):
    return int(max(lo, min(hi, round(v))))


def propose(params, theta, k, seed):
    """-> (plus, minus, delta) for iteration k (1-based); deterministic in (seed, k)."""
    rng = random.Random(seed * 1000003 + k)
    delta = [rng.choice((-1, 1)) for _ in params]
    ck = k ** (-GAMMA)
    plus = [clamp_round(t + p["c"] * ck * d, p["min"], p["max"]) for p, t, d in zip(params, theta, delta)]
    minus = [clamp_round(t - p["c"] * ck * d, p["min"], p["max"]) for p, t, d in zip(params, theta, delta)]
    return plus, minus, delta


def update(params, theta, k, delta, plus, minus, result):
    """result R in [-1, 1] (theta+ minus theta-); parameters whose +/- values collapsed onto the same integer get no gradient."""
    out = []
    for p, t, d, a, b in zip(params, theta, delta, plus, minus):
        if a == b:
            out.append(t)
            continue
        step = p["r"] * result * d * k ** (-ALPHA)
        out.append(max(p["min"], min(p["max"], t + step)))
    return out


def selftest():
    params = [{"name": "a", "start": 80, "min": 0, "max": 400, "c": 20, "r": 25}, {"name": "b", "start": 300, "min": 0, "max": 600, "c": 30, "r": 40},
              {"name": "flat", "start": 5, "min": 0, "max": 10, "c": 2, "r": 1}]
    opt = [150, 220, 5]
    rng = random.Random(5)

    def strength(v):  # elo-like quadratic with a maximum at `opt` (the flat parameter does not matter)
        return -((v[0] - opt[0]) / 40) ** 2 - ((v[1] - opt[1]) / 60) ** 2

    theta = [p["start"] for p in params]
    for k in range(1, 801):
        plus, minus, delta = propose(params, theta, k, 7)
        diff = (strength(plus) - strength(minus)) * 8  # Elo difference
        pairs = 8
        score = sum(1.0 if rng.random() < 1 / (1 + 10 ** (-diff / 400)) else 0.0 for _ in range(2 * pairs)) / (2 * pairs)
        theta = update(params, theta, k, delta, plus, minus, 2 * score - 1)
    err = [abs(t - o) for t, o in zip(theta, opt)]
    print("selftest theta", [round(t, 1) for t in theta], "optimum", opt, "abs error", [round(e, 1) for e in err])
    assert err[0] < 35 and err[1] < 60, "SPSA did not approach the optimum"
    # determinism after a restart
    assert propose(params, theta, 5, 7) == propose(params, theta, 5, 7)
    print("selftest OK")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--engine")
    ap.add_argument("--net")
    ap.add_argument("--params", type=Path)
    ap.add_argument("--state", type=Path)
    ap.add_argument("--iterations", type=int, default=400)
    ap.add_argument("--pairs", type=int, default=8)
    ap.add_argument("--tc")
    ap.add_argument("--nodes", type=int)
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--openings", default="tools/openings/balanced_8ply.txt")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    for need in ("engine", "net", "params", "state"):
        if getattr(a, need) is None:
            ap.error(f"--{need} is required")
    if (a.tc is None) == (a.nodes is None):
        ap.error("exactly one of --tc / --nodes")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import chess
    import chess.engine
    import sprt
    params = json.loads(a.params.read_text())
    openings = [l.strip() for l in open(a.openings) if l.strip() and not l.startswith("#")]
    if a.state.exists():
        st = json.loads(a.state.read_text())
        if st["params"] != params or st["seed"] != a.seed:
            sys.exit("state file belongs to different parameters/seed")
    else:
        st = {"params": params, "seed": a.seed, "k": 0, "theta": [float(p["start"]) for p in params], "history": []}
    base, inc = (None, None)
    if a.tc:
        b, i = a.tc.split("+")
        base, inc = float(b), float(i)
    local = threading.local()
    engines = []
    lock = threading.Lock()

    def get_engines():
        if not hasattr(local, "e"):
            e = (chess.engine.SimpleEngine.popen_uci(a.engine), chess.engine.SimpleEngine.popen_uci(a.engine))
            with lock:
                engines.extend(e)
            local.e = e
        return local.e

    def play_pair(args):
        plus, minus, opening = args
        cand, basee = get_engines()
        cand.configure({"EvalFile": a.net, **{p["name"]: v for p, v in zip(params, plus)}})
        basee.configure({"EvalFile": a.net, **{p["name"]: v for p, v in zip(params, minus)}})
        pts = 0.0
        for white in (True, False):
            _, result, _, _ = sprt.play({"candidate": cand, "baseline": basee}, white, opening, base, inc, nodes=a.nodes)
            s = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[result]
            pts += s if white else 1.0 - s
        return pts

    while st["k"] < a.iterations:
        k = st["k"] + 1
        plus, minus, delta = propose(params, st["theta"], k, st["seed"])
        rng = random.Random(st["seed"] * 7919 + k)
        ops = [openings[rng.randrange(len(openings))] for _ in range(a.pairs)]
        with ThreadPoolExecutor(max_workers=a.concurrency) as pool:
            pts = list(pool.map(play_pair, [(plus, minus, o) for o in ops]))
        score = sum(pts) / (2 * a.pairs)
        st["theta"] = update(params, st["theta"], k, delta, plus, minus, 2 * score - 1)
        st["k"] = k
        st["history"].append({"k": k, "score_plus": score, "theta": [round(t, 2) for t in st["theta"]]})
        tmp = a.state.with_suffix(".tmp")
        tmp.write_text(json.dumps(st))
        tmp.replace(a.state)
        print(time.strftime("%H:%M:%S"), f"k={k} score(theta+)={score:.3f} theta={[round(t, 1) for t in st['theta']]}", flush=True)
    for e in engines:
        e.quit()
    print("final", {p["name"]: round(t) for p, t in zip(params, st["theta"])})


if __name__ == "__main__":
    main()
