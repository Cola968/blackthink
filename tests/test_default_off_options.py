#!/usr/bin/env python3
"""Regression test for default-off search options (run only after 09:00, needs built exes).
1) DEFAULT EQUALITY: candidate build with all options at defaults must produce the same bestmove, score and node count as the RC1 build for 10 FENs (go nodes N, 1 thread, same net).
2) SMOKE: for each option set (one at a time ON) the engine must return a LEGAL bestmove on every FEN and not crash/hang (timeout 60 s).
usage: test_default_off_options.py RC1_EXE CAND_EXE NET [nodes=30000]"""
import subprocess,sys,threading,chess
FENS=["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1","r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - - 0 9",
"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1","8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1","4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
"rnbqkb1r/pp1p1ppp/4pn2/2p5/2PP4/2N5/PP2PPPP/R1BQKBNR w KQkq - 0 4","r2q1rk1/ppp2ppp/2n1bn2/3pp3/1b2P3/2NP1N2/PPP1BPPP/R1BQ1RK1 w - - 0 8",
"2rr3k/pp3pp1/1nnqbN1p/3pN3/2pP4/2P3Q1/PPB4P/R4RK1 w - - 0 1","6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1","r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"]
OPTS=["IIR=1","TTEval=1","TTEval=2","ImprovingFallback=1","RFPImp=1","NMPEvalR=200","FutLmr=1","HistPrune=1","LmrAdapt=1","ContHist=1","LmrHist=1","BadCaptOrder=1","Singular=1","ProbCut=1","LMP=1","LmrCut=1","Razor=1","QDelta=1","LiteLegal=1","QStaleLazy=1"]
def run(exe,net,fen,nodes,opts=()):
    """Sends 'quit' only AFTER the engine printed 'bestmove' (quit/EOF aborts a running search -> fallback move, no info lines)."""
    cmds=["uci",f"setoption name EvalFile value {net}","setoption name Threads value 1","setoption name Hash value 16"]+[f"setoption name {o.split('=')[0]} value {o.split('=')[1]}" for o in opts]+["isready","ucinewgame",f"position fen {fen}",f"go nodes {nodes}"]
    p=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
    lines=[];timer=threading.Timer(60,p.kill);timer.start()
    try:
        p.stdin.write("\n".join(cmds)+"\n");p.stdin.flush()
        for l in p.stdout:
            lines.append(l.rstrip())
            if l.startswith("bestmove"):break
        try:p.stdin.write("quit\n");p.stdin.flush()
        except OSError:pass
    finally:
        timer.cancel();p.kill()
    best=None;last=None
    for l in lines:
        if l.startswith("info") and " nodes " in l and " score " in l:last=l
        if l.startswith("bestmove"):best=l.split()[1]
    if best is None:raise RuntimeError(f"no bestmove ({exe}, {fen}, {opts})")
    if last is None:raise RuntimeError(f"bestmove without any info line = fallback move ({exe}, {fen}, {opts})")
    sc=last.split(" score ")[1].split()[:2];nd=last.split(" nodes ")[1].split()[0]
    return best,sc,nd
def main():
    rc1,cand,net=sys.argv[1:4];nodes=int(sys.argv[4]) if len(sys.argv)>4 else 30000;bad=0
    for f in FENS:
        a=run(rc1,net,f,nodes);b=run(cand,net,f,nodes)
        if a!=b:bad+=1;print("DEFAULT MISMATCH",f,a,b)
    print("default equality:",len(FENS)-bad,"/",len(FENS))
    for o in OPTS:
        for f in FENS:
            try:
                best,_,_=run(cand,net,f,min(nodes,10000),[o]);bd=chess.Board(f)
                if chess.Move.from_uci(best) not in bd.legal_moves:bad+=1;print("ILLEGAL",o,f,best)
            except Exception as e:bad+=1;print("FAIL",o,f,e)
    print("RESULT","PASS" if bad==0 else f"FAIL ({bad})");sys.exit(1 if bad else 0)
main()
