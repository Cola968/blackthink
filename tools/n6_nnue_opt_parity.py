#!/usr/bin/env python3
"""Bit-exact parity of an NNUE-optimised engine build against the reference build (same network, same options).

For every position:  (1) UCI `eval` integer must be equal,  (2) a single-thread fixed-node search (`go nodes N`, fresh game state,
same Hash) must give the same bestmove, final depth, node count, score and PV -> identical search tree, so the optimisation changed
speed only.  Exit code 0 only if there is no difference.  CPU use: two single-thread engines, run after the owner/Codex released the CPU.
Positions: --positions FILE (one FEN per line or CSV with a `fen` column); default = frozen dev suite 504 (read-only; NOT the 515 holdout)
plus a fixed set of tactical/endgame/castling FENs."""
import argparse, csv, hashlib, json, queue, re, subprocess, threading, time
from pathlib import Path

EXTRA = ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
         "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
         "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
         "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", "8/P6k/8/8/8/8/p6K/8 w - - 0 1", "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
         "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"]
EVAL = re.compile(r"info string eval (-?\d+)")


class Eng:
    def __init__(self, exe, net, extra_opts):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.q = queue.Queue(); threading.Thread(target=lambda: [self.q.put(l.rstrip("\n")) for l in self.p.stdout] + [self.q.put(None)], daemon=True).start()
        self.send("uci"); self.wait("uciok")
        for k, v in {"Threads": 1, "Hash": 64, "Move Overhead": 0, "OwnBook": "false", "EvalFile": net, **extra_opts}.items():
            self.send(f"setoption name {k} value {v}")
        self.send("isready"); self.wait("readyok")

    def send(self, s): self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def wait(self, tok, to=300):
        out = []; t0 = time.time()
        while time.time() - t0 < to:
            try: l = self.q.get(timeout=1)
            except queue.Empty: continue
            if l is None: raise RuntimeError("engine died")
            out.append(l)
            if l.startswith(tok): return out
        raise TimeoutError(tok)

    def probe(self, fen, nodes, search=True):
        self.send("ucinewgame"); self.send("isready"); self.wait("readyok")
        self.send(f"position fen {fen}"); self.send("eval")
        self.send("isready"); ev = self.wait("readyok")
        e = next((int(m.group(1)) for l in ev for m in [EVAL.search(l)] if m), None)
        if not search: return {"eval": e}
        self.send(f"go nodes {nodes}")
        lines = self.wait("bestmove")
        last = [l for l in lines if l.startswith("info depth")]
        info = last[-1].split() if last else []
        g = lambda k: info[info.index(k) + 1] if k in info else None
        pv = info[info.index("pv") + 1:] if "pv" in info else []
        return {"eval": e, "best": lines[-1].split()[1], "depth": g("depth"), "nodes": g("nodes"), "score": g("cp") or ("mate " + str(g("mate"))), "pv": pv}

    def quit(self):
        try: self.send("quit"); self.p.wait(10)
        except Exception: self.p.kill()


def load(path):
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip(): continue
        out.append(line.strip())
    if path.endswith(".csv"):
        out = [r["fen"] for r in csv.DictReader(open(path, encoding="utf-8"))]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-exe", required=True); ap.add_argument("--opt-exe", required=True); ap.add_argument("--net", required=True)
    ap.add_argument("--positions", default=None); ap.add_argument("--nodes", type=int, default=20000); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--opt-option", action="append", default=[], help="NAME=VALUE applied to the optimised engine only (e.g. a lazy switch)")
    ap.add_argument("--eval-only", action="store_true", help="compare only the static evaluation integer (NNUE parity), no search"); ap.add_argument("--out", required=True); ap.add_argument("--cpu-released-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.cpu_released_confirmed: raise SystemExit("run only with a released CPU slot")
    fens = load(a.positions) if a.positions else []
    fens = list(dict.fromkeys(fens + EXTRA))
    if a.limit: fens = fens[:a.limit]
    opts = dict(o.split("=", 1) for o in a.opt_option)
    b, o = Eng(a.base_exe, a.net, {}), Eng(a.opt_exe, a.net, opts)
    diffs = []; ev_diff = best_diff = 0
    try:
        for i, f in enumerate(fens):
            x, y = b.probe(f, a.nodes, not a.eval_only), o.probe(f, a.nodes, not a.eval_only)
            ev_diff += x["eval"] != y["eval"]; best_diff += x.get("best") != y.get("best")
            if x != y: diffs.append({"idx": i, "fen": f, "base": x, "opt": y})
    finally:
        b.quit(); o.quit()
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    rep = {"base_exe_sha256": sha(a.base_exe), "opt_exe_sha256": sha(a.opt_exe), "net_sha256": sha(a.net), "nodes": a.nodes, "positions": len(fens),
           "opt_options": opts, "eval_only": a.eval_only, "eval_differences": ev_diff, "bestmove_differences": best_diff, "differences": len(diffs), "first_differences": diffs[:10], "parity": not diffs}
    Path(a.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("positions", "differences", "parity", "eval_differences", "bestmove_differences")}))
    raise SystemExit(0 if not diffs else 1)


if __name__ == "__main__":
    main()
