#!/usr/bin/env python3
"""Node-based pre-screen for search candidates (own engine only, no external labels): two option sets, same exe/net, fixed nodes on a CSV of FENs
(columns fen[,category]); positions whose best move differs are re-judged with a deeper own search that is forced to each of the two moves
(go nodes D searchmoves m) and unrestricted. A "gross miss" = confirmed loss >= 150 cp while the unrestricted deep score is >= -150 cp.
Quick regression filter only: the strength decision is the timed SPRT.
usage: n51_prescreen.py EXE NET CSV [--base 'Opt=1,Opt2=0'] [--cand 'Opt=1'] [--nodes 25000] [--deep 500000] [--limit N] [--out FILE.json]"""
import argparse, csv, json, queue, subprocess, threading, time

ap = argparse.ArgumentParser()
ap.add_argument("exe"); ap.add_argument("net"); ap.add_argument("csv")
ap.add_argument("--base", default=""); ap.add_argument("--cand", default="")
ap.add_argument("--nodes", type=int, default=25000); ap.add_argument("--deep", type=int, default=500000)
ap.add_argument("--limit", type=int, default=0); ap.add_argument("--out", default="")
a = ap.parse_args()


class Eng:
    def __init__(self, opts):
        self.p = subprocess.Popen([a.exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.q = queue.Queue(); threading.Thread(target=self._rd, daemon=True).start()
        self.send("uci"); self.wait("uciok"); self.send(f"setoption name EvalFile value {a.net}"); self.send("setoption name Hash value 64")
        for kv in filter(None, opts.split(",")):
            k, v = kv.split("="); self.send(f"setoption name {k} value {v}")
        self.send("isready"); self.wait("readyok")

    def _rd(self):
        for l in self.p.stdout: self.q.put(l.rstrip())

    def send(self, s): self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def wait(self, pre, timeout=300):
        t0 = time.time(); seen = []
        while time.time() - t0 < timeout:
            try: l = self.q.get(timeout=0.1)
            except queue.Empty: continue
            seen.append(l)
            if l.startswith(pre): return l, seen
        raise TimeoutError(pre)

    def search(self, fen, nodes, moves=None):
        self.send("ucinewgame"); self.send("isready"); self.wait("readyok"); self.send(f"position fen {fen}")
        self.send(f"go nodes {nodes}" + (f" searchmoves {moves}" if moves else "")); bm, seen = self.wait("bestmove")
        score = 0
        for l in reversed(seen):
            if " score " in l and l.startswith("info depth"):
                t = l.split(" score ")[1].split(); v = int(t[1]); score = (10000 - abs(v)) * (1 if v > 0 else -1) if t[0] == "mate" else v; break
        return bm.split()[1], score

    def close(self):
        try: self.send("quit"); self.p.wait(timeout=5)
        except Exception: self.p.kill()


rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
if a.limit: rows = rows[: a.limit]
base, cand, judge = Eng(a.base), Eng(a.cand), Eng("")
res = {"base_opts": a.base, "cand_opts": a.cand, "nodes": a.nodes, "deep": a.deep, "positions": len(rows), "changed": 0, "gross_base": 0, "gross_cand": 0, "better": 0, "worse": 0, "by_category": {}, "details": []}
for r in rows:
    fen = r["fen"]; cat = r.get("category", "all")
    mb, sb = base.search(fen, a.nodes); mc, sc = cand.search(fen, a.nodes)
    cc = res["by_category"].setdefault(cat, {"changed": 0, "gross_base": 0, "gross_cand": 0})
    if mb == mc: continue
    res["changed"] += 1; cc["changed"] += 1
    best_m, best_s = judge.search(fen, a.deep)
    _, vb = judge.search(fen, a.deep, mb); _, vc = judge.search(fen, a.deep, mc)
    gb = best_s >= -150 and best_s - vb >= 150; gc = best_s >= -150 and best_s - vc >= 150
    res["gross_base"] += gb; res["gross_cand"] += gc; cc["gross_base"] += gb; cc["gross_cand"] += gc
    res["better"] += (vc - vb >= 50); res["worse"] += (vb - vc >= 50)
    res["details"].append({"fen": fen, "cat": cat, "base": mb, "cand": mc, "deep_best": best_s, "deep_base": vb, "deep_cand": vc})
for e in (base, cand, judge): e.close()
print(json.dumps({k: v for k, v in res.items() if k != "details"}, indent=1))
if a.out: open(a.out, "w", encoding="utf-8").write(json.dumps(res, indent=1))
