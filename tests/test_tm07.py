#!/usr/bin/env python3
"""TM07 behaviour tests over real UCI (no mocks): usage test_tm07.py ENGINE.exe [NET.bnn]
1. TM07 does not change untimed searches (go depth / go nodes give the same bestmove and node count with TM07 0 and 1).
2. Timed searches never exceed the hard limit (min(avail, min(3*base, t/3+inc)) + slack), with TM07 1.
3. A forced mate stops early (no extra time) with TM07 1.
4. go ponder + ponderhit and go infinite + stop behave (bestmove arrives; stop answers fast) with TM07 1.
"""
import queue, subprocess, sys, threading, time

import os
exe = os.path.abspath(sys.argv[1]); net = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
FENS = ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "r1bq1rk1/pp2ppbp/2np1np1/8/3NP3/2N1BP2/PPPQ2PP/R3KB1R w KQ - 0 1",
        "2r3k1/pp3ppp/3p4/q2P4/4P3/P1Q2P2/1P4PP/2R3K1 b - - 0 1"]
MATE = "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"       # Rd8# in one
fails = 0


def check(ok, what):
    global fails
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    fails += 0 if ok else 1


class Eng:
    def __init__(self, tm07):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.q = queue.Queue(); threading.Thread(target=self._rd, daemon=True).start()
        self.send("uci"); self.wait("uciok")
        if net: self.send(f"setoption name EvalFile value {net}"); self.send("isready"); self.wait("readyok")
        self.send(f"setoption name TM07 value {tm07}"); self.send("setoption name Hash value 16"); self.send("isready"); self.wait("readyok")

    def _rd(self):
        for l in self.p.stdout: self.q.put(l.rstrip())

    def send(self, s): self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def wait(self, prefix, timeout=30):
        t0 = time.time(); last = []
        while time.time() - t0 < timeout:
            try: l = self.q.get(timeout=0.05)
            except queue.Empty: continue
            last.append(l)
            if l.startswith(prefix): return l, last
        raise TimeoutError(prefix)

    def go(self, fen, cmd, timeout=30):
        self.send("ucinewgame"); self.send("isready"); self.wait("readyok")
        self.send(f"position fen {fen}"); t0 = time.time(); self.send(cmd)
        l, lines = self.wait("bestmove", timeout); return l, lines, (time.time() - t0) * 1000

    def close(self):
        try: self.send("quit"); self.p.wait(timeout=5)
        except Exception: self.p.kill()


def last_nodes(lines):
    for l in reversed(lines):
        if l.startswith("info depth") and " nodes " in l: return int(l.split(" nodes ")[1].split()[0])


a, b = Eng(0), Eng(1)
for fen in FENS[:3]:
    la, ia, _ = a.go(fen, "go depth 9"); lb, ib, _ = b.go(fen, "go depth 9")
    check(la.split()[1] == lb.split()[1] and last_nodes(ia) == last_nodes(ib), f"go depth 9 identical on/off ({la.split()[1]}, nodes {last_nodes(ia)}) {fen[:20]}")
la, ia, _ = a.go(FENS[1], "go nodes 60000"); lb, ib, _ = b.go(FENS[1], "go nodes 60000")
check(la.split()[1] == lb.split()[1] and last_nodes(ia) == last_nodes(ib), "go nodes 60000 identical on/off")
T, INC = 2000, 20
base = T // 30 + INC * 3 // 4; avail = T - 30; hard = min(avail, min(base * 3, T // 3 + INC))
for tm, e in ((0, a), (1, b)):
    ms = []
    for fen in FENS:
        _, _, el = e.go(fen, f"go wtime {T} btime {T} winc {INC} binc {INC}"); ms.append(el)
    print(f"TM07={tm}: mean {sum(ms)/len(ms):.0f} ms, max {max(ms):.0f} ms, hard limit {hard} ms", flush=True)
    check(max(ms) <= hard + 120, f"TM07={tm}: all timed searches within the hard limit + 120 ms slack (max {max(ms):.0f} <= {hard + 120})")
_, _, el = b.go(MATE, "go wtime 5000 btime 5000 winc 0 binc 0")
check(el < 400, f"TM07=1: forced mate returns early ({el:.0f} ms)")
# ponder + ponderhit, then infinite + stop
b.send("ucinewgame"); b.send("isready"); b.wait("readyok"); b.send(f"position fen {FENS[1]}"); b.send("go ponder wtime 2000 btime 2000 winc 20 binc 20")
time.sleep(0.4); t0 = time.time(); b.send("ponderhit"); l, _ = b.wait("bestmove", 10); el = (time.time() - t0) * 1000
check(el <= hard + 120, f"ponderhit: bestmove after {el:.0f} ms (<= {hard + 120})")
b.send("ucinewgame"); b.send("isready"); b.wait("readyok"); b.send(f"position fen {FENS[1]}"); b.send("go infinite")
time.sleep(0.5); t0 = time.time(); b.send("stop"); l, _ = b.wait("bestmove", 5); el = (time.time() - t0) * 1000
check(el < 200, f"stop answers in {el:.0f} ms")
a.close(); b.close()
print("FAILED" if fails else "all passed"); sys.exit(1 if fails else 0)
