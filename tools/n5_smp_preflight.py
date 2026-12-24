#!/usr/bin/env python3
"""Preflight for the Lazy SMP SPRT (integration checks B02/W02 of the owner's audit):
  * the engine reports the real number of search threads ('info string smp workers N' == requested Threads),
  * every search is time based (never `go nodes`), bestmoves are legal in 40 random positions,
  * ponder: `go ponder` does not answer by itself, `ponderhit` hands the clock to the main search only (answer within the allowed budget),
  * `stop` during a multi-thread infinite search returns a bestmove promptly and leaves the engine usable.
usage: n5_smp_preflight.py ENGINE NET THREADS OUT.json   (exit 1 on any failure)"""
import json, random, subprocess, sys, time, threading
import chess
exe, net, threads, outp = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
lines = []; lock = threading.Condition()
def reader():
    for l in p.stdout:
        with lock: lines.append(l.rstrip()); lock.notify_all()
threading.Thread(target=reader, daemon=True).start()
def send(s): p.stdin.write(s + "\n"); p.stdin.flush()
def wait(prefix, timeout):
    t0 = time.time(); i = 0
    with lock:
        while True:
            while i < len(lines):
                if lines[i].startswith(prefix): return lines[i], i
                i += 1
            if time.time() - t0 > timeout: return None, i
            lock.wait(0.05)
def mark(): 
    with lock: return len(lines)
def wait_from(start, prefix, timeout):
    t0 = time.time()
    with lock:
        while True:
            for l in lines[start:]:
                if l.startswith(prefix): return l
            if time.time() - t0 > timeout: return None
            lock.wait(0.05)
rep = {"engine": exe, "threads": threads, "checks": {}}
send("uci"); wait("uciok", 10); send(f"setoption name EvalFile value {net}"); send("setoption name Hash value 64"); send(f"setoption name Threads value {threads}"); send("isready"); wait("readyok", 30)
rng = random.Random(11); ok_moves = 0; workers_seen = set(); bad = []
for g in range(4):
    b = chess.Board(); send("ucinewgame"); send("isready"); wait("readyok", 10)
    for _ in range(10):
        if b.is_game_over(): break
        m0 = mark(); send(f"position fen {b.fen()}"); send("go movetime 120")
        l = wait_from(m0, "bestmove", 5)
        if not l: bad.append("no bestmove"); break
        mv = chess.Move.from_uci(l.split()[1])
        if mv not in b.legal_moves: bad.append(f"illegal {l} {b.fen()}")
        else: ok_moves += 1
        for x in lines[m0:]:
            if x.startswith("info string smp workers"): workers_seen.add(int(x.split()[-1]))
        b.push(mv)
        if rng.random() < 0.4 and not b.is_game_over(): b.push(rng.choice(list(b.legal_moves)))
rep["checks"]["legal_bestmoves"] = {"searches": ok_moves, "problems": bad}
rep["checks"]["real_workers"] = {"seen": sorted(workers_seen), "expected": threads if threads > 1 else None, "ok": (workers_seen == {threads}) if threads > 1 else (not workers_seen)}
# ponder / ponderhit
m0 = mark(); send("position startpos"); send("go ponder wtime 3000 btime 3000 winc 0 binc 0")
early = wait_from(m0, "bestmove", 0.8); t1 = time.time(); send("ponderhit"); l = wait_from(m0, "bestmove", 3); dt = time.time() - t1
rep["checks"]["ponder"] = {"bestmove_before_ponderhit": bool(early), "answer_after_ponderhit_s": round(dt, 3) if l else None, "ok": (not early) and bool(l) and dt < 1.5}
# stop during infinite
m0 = mark(); send("position startpos"); send("go infinite"); time.sleep(0.4); t1 = time.time(); send("stop"); l = wait_from(m0, "bestmove", 3)
rep["checks"]["stop_infinite"] = {"stop_latency_s": round(time.time() - t1, 3) if l else None, "ok": bool(l) and time.time() - t1 < 1.0}
send("isready"); rep["checks"]["usable_after_stop"] = {"ok": wait("readyok", 5)[0] is not None}
send("quit"); p.wait(timeout=10)
rep["ok"] = not bad and rep["checks"]["real_workers"]["ok"] and all(v.get("ok", True) for v in rep["checks"].values() if isinstance(v, dict))
json.dump(rep, open(outp, "w"), indent=1); print(json.dumps(rep, indent=1)); sys.exit(0 if rep["ok"] else 1)
