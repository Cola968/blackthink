#!/usr/bin/env python3
"""UCI stress / consistency test for a packaged engine: abort handling, PV validity, mate-score consistency, SMP stability, time overshoot.
For many positions (suite FENs + random playouts) and modes (tiny node limits, 1-3 ms movetime, tiny game clock, fixed depth) with Threads 1 and 4:
bestmove must be legal (or 0000 only without legal moves); the last PV must be a legal move chain; a PV longer than 2N-1 plies after 'score mate N' must end in checkmate
after 2N-1 plies; the engine must survive (no crash, no hang). Reports counts and the maximal movetime overshoot; exit 1 on any hard failure.
usage: n6_uci_stress.py <exe> <net> <fens.csv> [n_fens=150] [seed=1]"""
import csv, random, subprocess, sys, threading, queue, time
import chess

exe, net, fens_csv = sys.argv[1], sys.argv[2], sys.argv[3]
n_fens = int(sys.argv[4]) if len(sys.argv) > 4 else 150; seed = int(sys.argv[5]) if len(sys.argv) > 5 else 1
rng = random.Random(seed)
fens = [r["fen"] for r in csv.DictReader(open(fens_csv, encoding="utf-8"))]
rng.shuffle(fens); fens = fens[:n_fens]
for _ in range(60):  # random playouts incl. endgames
    b = chess.Board()
    for _ in range(rng.randint(10, 140)):
        mv = list(b.legal_moves)
        if not mv or b.is_game_over(): break
        b.push(rng.choice(mv))
    if not b.is_game_over(): fens.append(b.fen())
fens += ["7k/8/6K1/8/8/8/8/R7 w - - 100 80", "8/8/8/8/4b3/4r3/R4k2/K7 b - - 97 143", "7k/8/8/8/8/8/R7/K7 w - - 99 50", "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"]
MODES = ["go nodes 1", "go nodes 50", "go movetime 1", "go movetime 3", "go depth 3", "go wtime 15 btime 15 winc 0 binc 0"]


class Eng:
    def __init__(self, threads):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.q = queue.Queue(); threading.Thread(target=lambda: [self.q.put(l.rstrip("\n")) for l in self.p.stdout] + [self.q.put(None)], daemon=True).start()
        self.send("uci"); self.wait("uciok")
        for k, v in {"Threads": threads, "Hash": 16, "Move Overhead": 0, "EvalFile": net}.items(): self.send(f"setoption name {k} value {v}")
        self.send("isready"); self.wait("readyok")

    def send(self, s): self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def wait(self, tok, to=30):
        out = []; t0 = time.time()
        while time.time() - t0 < to:
            try: l = self.q.get(timeout=0.5)
            except queue.Empty: continue
            if l is None: raise RuntimeError("engine died")
            out.append(l)
            if l.startswith(tok): return out
        raise TimeoutError(tok)


fails = []; stats = {"searches": 0, "pv_prefix_ne_best": 0, "max_over_ms": 0.0, "mate_checked": 0}
for threads in (1, 4):
    e = Eng(threads)
    for fen in fens:
        try: board = chess.Board(fen)
        except ValueError: continue
        legal = {m.uci() for m in board.legal_moves}
        for mode in MODES:
            e.send("ucinewgame"); e.send("isready"); e.wait("readyok")
            e.send(f"position fen {fen}"); t0 = time.time(); e.send(mode)
            try: lines = e.wait("bestmove", 20)
            except Exception as ex: fails.append((threads, fen, mode, f"no bestmove: {ex}")); break
            el = (time.time() - t0) * 1000; stats["searches"] += 1
            best = lines[-1].split()[1]
            if mode.startswith("go movetime"): stats["max_over_ms"] = max(stats["max_over_ms"], el - int(mode.split()[-1]))
            if legal and best not in legal: fails.append((threads, fen, mode, f"illegal bestmove {best}")); continue
            if not legal and best != "0000": fails.append((threads, fen, mode, f"bestmove {best} without legal moves")); continue
            infos = [l.split() for l in lines if l.startswith("info depth") and " pv " in l]
            if infos:
                t = infos[-1]; pv = t[t.index("pv") + 1:]
                b2 = board.copy()
                try:
                    for u in pv: b2.push_uci(u)
                except Exception: fails.append((threads, fen, mode, f"illegal PV {' '.join(pv)}")); continue
                if pv and pv[0] != best: stats["pv_prefix_ne_best"] += 1
                if "mate" in t and int(t[t.index("mate") + 1]) > 0:
                    n = int(t[t.index("mate") + 1])
                    if len(pv) >= 2 * n - 1:
                        b3 = board.copy()
                        for u in pv[:2 * n - 1]: b3.push_uci(u)
                        stats["mate_checked"] += 1
                        if not b3.is_checkmate(): fails.append((threads, fen, mode, f"score mate {n} but PV prefix is not mate: {' '.join(pv)}"))
    e.send("quit")
print(stats); print("FAILURES:", len(fails))
for f in fails[:25]: print(f)
sys.exit(1 if fails else 0)
