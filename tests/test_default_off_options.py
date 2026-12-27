#!/usr/bin/env python3
"""Regression test for default-off search options (run only after 09:00, needs built exes).
1) DEFAULT EQUALITY: candidate build with all options at defaults must produce the same bestmove, score and node count as the RC1 build for 10 FENs (go nodes N, 1 thread, same net).
2) SMOKE: for each option set (one at a time ON) the engine must return a LEGAL bestmove on every FEN and not crash/hang (timeout 60 s).
Requires an explicit successful EvalFile load and waits for bestmove before sending quit.
usage: test_default_off_options.py RC1_EXE CAND_EXE NET [nodes=30000]"""
import queue
import subprocess
import sys
import threading
import time
FENS=["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1","r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - - 0 9",
"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1","8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1","4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
"rnbqkb1r/pp1p1ppp/4pn2/2p5/2PP4/2N5/PP2PPPP/R1BQKBNR w KQkq - 0 4","r2q1rk1/ppp2ppp/2n1bn2/3pp3/1b2P3/2NP1N2/PPP1BPPP/R1BQ1RK1 w - - 0 8",
"2rr3k/pp3pp1/1nnqbN1p/3pN3/2pP4/2P3Q1/PPB4P/R4RK1 w - - 0 1","6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1","r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"]
OPTS=["IIR=1","TTEval=1","TTEval=2","ImprovingFallback=1","RFPImp=1","NMPEvalR=200","FutLmr=1","HistPrune=1","HistPruneSafe=1","LmrAdapt=1","ContHist=1","LmrHist=1","BadCaptOrder=1","Singular=1","ProbCut=1","LMP=1","LmrCut=1","Razor=1","QDelta=1","LiteLegal=1","QStaleLazy=1"]
def run(exe, net, fen, nodes, opts=(), timeout=60):
    """Wait for UCI completion before quit; reject fallback, missing info and unknown options."""
    argv = [exe] if isinstance(exe, str) else list(exe)
    deadline = time.monotonic() + timeout
    with subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, bufsize=1) as p:
        lines = queue.Queue()
        def reader():
            try:
                for line in p.stdout:
                    lines.put(line.strip())
            finally:
                lines.put(None)
        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        def send(command):
            p.stdin.write(command + "\n")
            p.stdin.flush()
        def receive():
            try:
                line = lines.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty as exc:
                raise TimeoutError("UCI response timed out") from exc
            if line is None:
                raise RuntimeError("engine exited before UCI response")
            if "EvalFile rejected" in line or "using classical evaluation" in line:
                raise RuntimeError("network not loaded: " + line)
            return line
        def wait_for(token):
            seen = []
            while True:
                line = receive()
                if line == token:
                    return seen
                seen.append(line)
        try:
            send("uci")
            advertised = {line[len("option name "):].split(" type ", 1)[0]
                          for line in wait_for("uciok") if line.startswith("option name ")}
            settings = [("EvalFile", net), ("Threads", "1"), ("Hash", "16")]
            settings += [o.split("=", 1) for o in opts]
            for name, value in settings:
                if name not in advertised:
                    raise RuntimeError("engine does not advertise requested option: " + name)
                send(f"setoption name {name} value {value}")
            send("isready")
            ready = wait_for("readyok")
            if not any(line.startswith("info string EvalFile loaded:") for line in ready):
                raise RuntimeError("missing positive EvalFile load acknowledgement")
            send("ucinewgame")
            send("isready")
            wait_for("readyok")
            send(f"position fen {fen}")
            send(f"go nodes {nodes}")
            last = None
            while True:
                line = receive()
                tokens = line.split()
                if line.startswith("info ") and "nodes" in tokens and "score" in tokens:
                    k = tokens.index("score")
                    n = tokens.index("nodes")
                    if k + 2 < len(tokens) and n + 1 < len(tokens) and tokens[k + 1] in ("cp", "mate"):
                        int(tokens[k + 2])
                        int(tokens[n + 1])
                        last = (tokens[k + 1:k + 3], tokens[n + 1])
                elif line.startswith("bestmove "):
                    if last is None:
                        raise RuntimeError("bestmove without completed search info")
                    if len(tokens) < 2:
                        raise RuntimeError("malformed bestmove")
                    best = tokens[1]
                    break
            send("quit")
            if p.wait(timeout=max(0.01, deadline - time.monotonic())) != 0:
                raise RuntimeError(f"engine exited with code {p.returncode}")
            return best, *last
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            thread.join(timeout=1)

def main():
    import chess
    rc1,cand,net=sys.argv[1:4];nodes=int(sys.argv[4]) if len(sys.argv)>4 else 30000;bad=0
    for f in FENS:
        a=run(rc1,net,f,nodes);b=run(cand,net,f,nodes)
        if a!=b:bad+=1;print("DEFAULT MISMATCH",f,a,b)
    print("default equality:",len(FENS)-bad,"/",len(FENS))
    for option_set in [[o] for o in OPTS] + [["HistPrune=1", "HistPruneSafe=1"]]:
        o = ",".join(option_set)
        for f in FENS:
            try:
                best,_,_=run(cand,net,f,min(nodes,10000),option_set);bd=chess.Board(f)
                if chess.Move.from_uci(best) not in bd.legal_moves:bad+=1;print("ILLEGAL",o,f,best)
            except Exception as e:bad+=1;print("FAIL",o,f,e)
    print("RESULT","PASS" if bad==0 else f"FAIL ({bad})");sys.exit(1 if bad else 0)
if __name__ == "__main__":
    main()

