#!/usr/bin/env python3
"""No-LMR diagnosis on Codex' verified diagnostic build (DiagNoLMR removes every LMR reduction; verified: 154 -> 0 positive
reductions on idx 138, default LmrFrac). For each position with a gross A0/B0 move at 25k (positions.jsonl of
n6_miss_diagnosis.py):
  * default vs DiagNoLMR=1 at 25k and 100k nodes (move, depth, nodes, Stockfish loss from the existing reference),
  * root trace of the Stockfish reference move (DiagTraceFen/DiagTraceMove, default LmrFrac): per completed depth the move index,
    LMR reduction, child depth and action. The traced run must reproduce the untraced bestmove/nodes, else it is flagged.
Separates: budget/depth problem (default search non-gross at 100k), LMR-implicated (NoLMR non-gross at 25k AND reference was
LMR-reduced at root before the final iteration), other. Needs exclusive CPU. Diagnostic only."""
import argparse, json, subprocess, threading, queue, time
from pathlib import Path

GROSS = 150


class Eng:
    def __init__(self, exe, net, opts):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.q = queue.Queue(); threading.Thread(target=self._rd, daemon=True).start()
        self.send("uci"); self.wait("uciok")
        for k, v in {"Threads": 1, "Hash": 128, "Move Overhead": 0, "OwnBook": "false", "EvalFile": net, **opts}.items():
            self.send(f"setoption name {k} value {v}")
        self.send("isready"); self.wait("readyok")

    def _rd(self):
        for l in self.p.stdout: self.q.put(l.rstrip("\n"))
        self.q.put(None)

    def send(self, s): self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def wait(self, tok, to=120):
        out = []; t0 = time.time()
        while time.time() - t0 < to:
            try: l = self.q.get(timeout=1)
            except queue.Empty: continue
            if l is None: raise RuntimeError("engine died")
            out.append(l)
            if l.startswith(tok): return out
        raise TimeoutError(tok)

    def go(self, fen, nodes, trace=None):
        self.send("ucinewgame"); self.send("isready"); self.wait("readyok")
        self.send(f"position fen {fen}"); self.send(f"go nodes {nodes}")
        lines = self.wait("bestmove", 180)
        info = [l for l in lines if l.startswith("info depth")]
        last = info[-1].split() if info else []
        d = int(last[last.index("depth") + 1]) if "depth" in last else None
        n = int(last[last.index("nodes") + 1]) if "nodes" in last else None
        cp = int(last[last.index("cp") + 1]) if "cp" in last else None
        return {"move": lines[-1].split()[1], "depth": d, "nodes": n, "cp": cp,
                "trace": [json.loads(l.split("searchtrace ", 1)[1]) for l in lines if "searchtrace " in l]}

    def set(self, k, v): self.send(f"setoption name {k} value {v}")

    def quit(self):
        try: self.send("quit"); self.p.wait(10)
        except Exception: self.p.kill()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--diag", required=True); ap.add_argument("--exe", required=True)
    ap.add_argument("--net-A0", required=True); ap.add_argument("--net-B0", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--exclusive-cpu-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.exclusive_cpu_confirmed: raise SystemExit("exclusive CPU slot required")
    recs = [json.loads(l) for l in (Path(a.diag) / "positions.jsonl").read_text().splitlines()]
    res = []
    for k, net in (("A0", a.net_A0), ("B0", a.net_B0)):
        e = Eng(a.exe, net, {})
        try:
            for r in recs:
                if not r["report"][k]["25k"]["gross"]: continue
                sc = r["stockfish"]["move_scores"]; best = max(sc.values()); ref = r["sf_best"]
                lossof = lambda m: (best - sc[m]) if m in sc else None
                row = {"idx": r["idx"], "cat": r["category"], "net": k, "ref": ref, "runs": {}}
                for nl in (0, 1):
                    e.set("DiagNoLMR", nl)
                    for b in (25000, 100000):
                        x = e.go(r["fen"], b); x.pop("trace"); x["sf_loss"] = lossof(x["move"]); row["runs"][f"noLMR{nl}_{b}"] = x
                e.set("DiagNoLMR", 0)
                # root trace of the reference move at 25k (default LmrFrac); compare with untraced result
                e.set("DiagTraceFen", r["fen"]); e.set("DiagTraceMove", ref); e.set("DiagTraceLimit", 2048)
                t = e.go(r["fen"], 25000)
                e.set("DiagTraceFen", ""); e.set("DiagTraceMove", "")
                u = row["runs"]["noLMR0_25000"]
                row["trace_reproduces_untraced"] = (t["move"] == u["move"] and t["nodes"] == u["nodes"])
                ev = [x for x in t["trace"] if x.get("ply") == 0 and x.get("move") == ref and x.get("type") == "move_search"]
                row["ref_root_events"] = [{"depth": x["depth"], "idx": x["move_index"], "red": x["lmr_reduction"], "child": x["child_depth"],
                                           "action": x["action"], "reason": x["reason"]} for x in ev][:40]
                row["ref_reduced_before_final"] = any(x["lmr_reduction"] > 0 for x in ev)
                res.append(row)
                print(f"{k} idx {r['idx']} done", flush=True)
        finally:
            e.quit()
    Path(a.out).write_text(json.dumps(res, indent=1))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
