#!/usr/bin/env python3
"""Reference validation set V_ref for the PCR experiment (docs/V0.5/STRENGTH-PLAN.md section 3).

  pcr_vref.py label --games DIR --engine BIN --out V.jsonl [--nodes 8000] [--workers 4]
        every sampled position of the self-play games in DIR is searched with `go nodes N` by the (classical) engine;
        label = score of the side to move (cp). Mate scores and |cp| > 1000 are dropped like the exporter does, and counted.
  pcr_vref.py eval  --vref V.jsonl --engine BIN [--net X.bnn ...] --out report.json
        MSE of sigmoid(eval/400) against sigmoid(label/400) for the classical static evaluation and for every net
        (the engine's own `eval`, i.e. the INTEGER network that is played).
The labels are produced by the same engine family as the training labels but with 4x the nodes of the B0 label and independent games
(seed disjoint from every training seed); no arm's validation split is used for the comparison.
"""
import argparse
import json
import math
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


def sig(x):
    return 1.0 / (1.0 + math.exp(-x / 400.0))


class Engine:
    def __init__(self, binary, net=None, hash_mb=16):
        self.p = subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.send("uci"); self.wait("uciok")
        self.send(f"setoption name Hash value {hash_mb}")
        if net:
            self.send(f"setoption name EvalFile value {net}")
            line = self.wait("info string EvalFile")
            if "loaded" not in line:
                raise SystemExit(f"net rejected: {line}")
        self.send("isready"); self.wait("readyok")

    def send(self, s):
        self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def wait(self, prefix):
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise SystemExit("engine closed")
            if line.startswith(prefix):
                return line

    def close(self):
        self.send("quit"); self.p.wait(timeout=10)


def _label_chunk(job):
    binary, nodes, fens = job
    e = Engine(binary)
    out = []
    for fen in fens:
        e.send("ucinewgame"); e.send(f"position fen {fen}"); e.send(f"go nodes {nodes}")
        score = None
        while True:
            line = e.p.stdout.readline()
            if line.startswith("info depth") and " score " in line:
                t = line.split()
                i = t.index("score")
                score = (t[i + 1], int(t[i + 2]))
            if line.startswith("bestmove"):
                break
        out.append((fen, score))
    e.close()
    return out


def cmd_label(a):
    fens = []
    for p in sorted(Path(a.games).glob("games/*.json")):
        fens += [s["fen"] for s in json.loads(p.read_text())["samples"]]
    chunks = [fens[i::a.workers * 8] for i in range(a.workers * 8)]
    t0 = time.time()
    kept = dropped_mate = dropped_big = dropped_none = 0
    with ProcessPoolExecutor(a.workers) as pool, open(a.out, "w") as f:
        for res in pool.map(_label_chunk, [(a.engine, a.nodes, c) for c in chunks]):
            for fen, sc in res:
                if sc is None:
                    dropped_none += 1
                elif sc[0] == "mate":
                    dropped_mate += 1
                elif abs(sc[1]) > 1000:
                    dropped_big += 1
                else:
                    kept += 1
                    f.write(json.dumps({"fen": fen, "cp": sc[1]}) + "\n")
    print(json.dumps({"positions": len(fens), "kept": kept, "dropped_mate": dropped_mate, "dropped_abs_cp_gt_1000": dropped_big,
                      "dropped_no_score": dropped_none, "seconds": round(time.time() - t0, 1), "label_nodes": a.nodes}))


def evals(binary, rows, net=None, mode=None):
    e = Engine(binary, net)
    if mode:
        e.send(f"setoption name EvalMode value {mode}")
    nn, cl = [], []
    for r in rows:
        e.send(f"position fen {r['fen']}"); e.send("eval")
        a = e.wait("info string eval ").split()
        nn.append(int(a[3]))
        if net:
            cl.append(int(e.wait("info string eval classical").split()[4]))
    e.close()
    return nn, cl


def cmd_eval(a):
    rows = [json.loads(l) for l in open(a.vref)]
    lab = [sig(r["cp"]) for r in rows]
    mse = lambda v: sum((sig(x) - y) ** 2 for x, y in zip(v, lab)) / len(lab)
    rep = {"vref": str(a.vref), "positions": len(rows), "engine": str(a.engine), "nets": {}}
    classical, _ = evals(a.engine, rows)
    rep["classical_static_mse"] = mse(classical)
    for spec in a.net:
        net, _, mode = spec.partition("@")  # NET or NET@hybrid
        nn, _ = evals(a.engine, rows, net, mode or None)
        rep["nets"][spec] = {"mse": mse(nn), "ratio_to_classical": mse(nn) / rep["classical_static_mse"]}
    Path(a.out).write_text(json.dumps(rep, indent=1, sort_keys=True))
    print(json.dumps(rep, sort_keys=True))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("label"); l.add_argument("--games", required=True); l.add_argument("--engine", required=True)
    l.add_argument("--out", required=True); l.add_argument("--nodes", type=int, default=8000); l.add_argument("--workers", type=int, default=4)
    e = sub.add_parser("eval"); e.add_argument("--vref", required=True); e.add_argument("--engine", required=True)
    e.add_argument("--net", action="append", default=[]); e.add_argument("--out", required=True)
    a = ap.parse_args()
    {"label": cmd_label, "eval": cmd_eval}[a.cmd](a)


if __name__ == "__main__":
    main()
