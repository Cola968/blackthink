#!/usr/bin/env python3
"""Label-quality measurement for the self-play generator, CPU only (no training needed).

For several generator settings (fixed nodes, adaptive re-search, fixed nodes scaled to the same total cost) the native generator plays the same opening set; every sampled
label (centipawns) is compared with a deep reference search of the same engine/net on the same position (UCI `go nodes R`). Reported per setting: total search nodes spent
(cost), sampled labels, mean |cp error| (capped at 1000), RMS error in win-probability space (sigmoid(cp/400)), with standard errors. A setting is only better if its error is
lower AT EQUAL COST; whether lower label noise yields a stronger net is a separate (GPU) question.

  label_noise.py --native build/bt_selfplay --engine build/blackthink --net N3.bnn --out DIR [--games 40] [--nodes 1500] [--fast-nodes 300] [--ref-nodes 60000] [--adaptive-mult 4 --adaptive-cp 60]
Restart-safe: per-setting generator output and the reference cache (JSON lines keyed by FEN) live in --out."""
import argparse
import json
import math
import random
import subprocess
import sys
from pathlib import Path

import chess
import chess.engine


def openings(n, plies, seed):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        b, mv = chess.Board(), []
        while len(mv) < plies and not b.is_game_over():
            m = rng.choice(list(b.legal_moves))
            mv.append(m.uci())
            b.push(m)
        if len(mv) == plies and not b.is_game_over():
            out.append(mv)
    return out


def run_setting(a, name, nodes, fast, extra, jobs, out):
    f = out / f"{name}.jsonl"
    if not f.exists() or f.stat().st_size == 0:
        cmd = [a.native, "--nodes", str(nodes), "--fast-nodes", str(fast), "--hash", "16", "--random-plies", str(a.random_plies), "--max-plies", str(a.max_plies),
               "--sample-every", "3", "--eval-file", a.net, *extra]
        inp = "".join(f"{i} {' '.join(m)}\n" for i, m in enumerate(jobs))
        res = subprocess.run(cmd, input=inp, capture_output=True, text=True, check=True)
        f.write_text(res.stdout)
    games = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    cost = sum(g["stats"]["nodes_sampled"] + g["stats"]["nodes_fast"] for g in games)
    samples = []
    for g in games:
        b = chess.Board()
        for ply, mv in enumerate(g["moves"]):
            for s in g["samples"]:
                if s["ply"] == ply and s["cp"] is not None:
                    samples.append((b.fen(), s["cp"]))
            b.push_uci(mv)
    return cost, samples


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--native", required=True)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--net", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--games", type=int, default=40)
    ap.add_argument("--nodes", type=int, default=1500)
    ap.add_argument("--fast-nodes", type=int, default=300)
    ap.add_argument("--ref-nodes", type=int, default=60000)
    ap.add_argument("--adaptive-mult", type=int, default=4)
    ap.add_argument("--adaptive-cp", type=int, default=60)
    ap.add_argument("--random-plies", type=int, default=8)
    ap.add_argument("--max-plies", type=int, default=160)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    jobs = openings(a.games, a.random_plies, a.seed)
    results = {}
    cost_fixed, s_fixed = run_setting(a, "fixed", a.nodes, a.fast_nodes, [], jobs, a.out)
    cost_ad, s_ad = run_setting(a, "adaptive", a.nodes, a.fast_nodes, ["--adaptive-mult", str(a.adaptive_mult), "--adaptive-cp", str(a.adaptive_cp)], jobs, a.out)
    scale = cost_ad / cost_fixed
    cost_eq, s_eq = run_setting(a, "fixed_equal_cost", int(round(a.nodes * scale)), int(round(a.fast_nodes * scale)), [], jobs, a.out)
    settings = {"fixed": (cost_fixed, s_fixed), "adaptive": (cost_ad, s_ad), "fixed_equal_cost": (cost_eq, s_eq)}
    cache_f = a.out / "reference.jsonl"
    cache = {}
    if cache_f.exists():
        for l in cache_f.read_text().splitlines():
            d = json.loads(l)
            cache[d["fen"]] = d["cp"]
    need = sorted({fen for _, s in settings.values() for fen, _ in s} - set(cache))
    if need:
        eng = chess.engine.SimpleEngine.popen_uci(a.engine)
        eng.configure({"EvalFile": a.net, "Hash": 64})
        with open(cache_f, "a") as cf:
            for fen in need:
                info = eng.analyse(chess.Board(fen), chess.engine.Limit(nodes=a.ref_nodes))
                sc = info["score"].pov(chess.Board(fen).turn)
                cp = sc.score(mate_score=3000)
                cache[fen] = cp
                cf.write(json.dumps({"fen": fen, "cp": cp}) + "\n")
                cf.flush()
        eng.quit()
    sig = lambda x: 1 / (1 + math.exp(-x / 400))
    report = {}
    for name, (cost, s) in settings.items():
        ae = [min(1000, abs(cp - cache[fen])) for fen, cp in s]
        se = [(sig(cp) - sig(cache[fen])) ** 2 for fen, cp in s]
        n = len(ae)
        m_ae = sum(ae) / n
        sd_ae = math.sqrt(sum((x - m_ae) ** 2 for x in ae) / (n - 1))
        m_se = sum(se) / n
        sd_se = math.sqrt(sum((x - m_se) ** 2 for x in se) / (n - 1))
        report[name] = {"cost_nodes": cost, "labels": n, "mean_abs_cp_err": round(m_ae, 2), "se_abs": round(sd_ae / math.sqrt(n), 2),
                        "rmse_winprob": round(math.sqrt(m_se), 5), "mse_winprob": round(m_se, 6), "se_mse": round(sd_se / math.sqrt(n), 6)}
    print(json.dumps(report, indent=1))
    (a.out / "report.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    sys.exit(main())
