#!/usr/bin/env python3
"""Compatibility check of an external BTNN net against the Python integer reference and the C++ engine.

Samples positions from random playouts of opening lines (seeded), evaluates each with
(a) the independent Python reference (tools/nnue_export.ref_cp_fen) and (b) the engine `eval` command
(one engine process, EvalFile set once), and reports mismatches. Also prints header facts.
"""
import argparse, hashlib, json, random, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import chess
import nnue_export as ex


def sample_fens(openings, n, seed):
    rnd = random.Random(seed)
    lines = [l.strip() for l in Path(openings).read_text().splitlines() if l.strip() and not l.startswith("#")]
    fens = []
    while len(fens) < n:
        line = rnd.choice(lines)
        b = chess.Board()
        try:
            for tok in line.split():
                b.push_uci(tok) if tok[0].isalpha() and len(tok) >= 4 and tok[1].isdigit() else b.push_san(tok)
        except Exception:
            b = chess.Board()
        for _ in range(rnd.randint(0, 80)):
            if b.is_game_over():
                break
            b.push(rnd.choice(list(b.legal_moves)))
            if rnd.random() < 0.15 and not b.is_check():
                fens.append(b.fen())
        if not b.is_game_over() and not b.is_check():
            fens.append(b.fen())
    return fens[:n]


def engine_evals(engine, net, fens):
    cmds = [f"setoption name EvalFile value {net}"]
    for f in fens:
        cmds += [f"position fen {f}", "eval"]
    cmds.append("quit")
    p = subprocess.run([engine], input="\n".join(cmds) + "\n", capture_output=True, text=True, timeout=600)
    loaded = [l for l in p.stdout.splitlines() if "EvalFile" in l or "loaded" in l.lower()][:2]
    vals = [int(l.split()[3]) for l in p.stdout.splitlines() if l.startswith("info string eval ") and "NNUE" in l]
    return loaded, vals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", required=True)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--openings", default="tools/openings/balanced_8ply_confirm.txt")
    ap.add_argument("--n", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=20261208)
    ap.add_argument("--out")
    a = ap.parse_args()
    data = Path(a.net).read_bytes()
    q = ex.read_btnn(a.net)  # raises on checksum / header / bounds problems
    fens = sample_fens(a.openings, a.n, a.seed)
    loaded, ev = engine_evals(a.engine, a.net, fens)
    ref = [ex.ref_cp_fen(q, f) for f in fens]
    bad = [(f, r, e) for f, r, e in zip(fens, ref, ev) if r != e]
    rep = dict(net_sha256=hashlib.sha256(data).hexdigest(), hidden=q.hidden, bytes=len(data),
               engine=a.engine, engine_load_lines=loaded, positions=len(fens), engine_values=len(ev),
               mismatches=len(bad) if len(ev) == len(fens) else None, first_mismatches=bad[:5],
               ref_abs_cp_mean=sum(abs(r) for r in ref) / len(ref), ref_abs_cp_max=max(abs(r) for r in ref),
               seed=a.seed, openings=a.openings)
    print(json.dumps(rep, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(rep, indent=1) + "\n")
    sys.exit(0 if rep["mismatches"] == 0 else 1)


if __name__ == "__main__":
    main()
