#!/usr/bin/env python3
"""CorrHist default-off test. usage: test_corrhist_default.py OLD_EXE NEW_EXE NET [depth=9]
1) OLD vs NEW with default options AND with CorrHist=1: bestmove, score, nodes must be identical (12 FENs, 1 thread, fixed depth).
2) NEW with CorrHist=2 / 3 (/3+CorrMinor=1) must return a bestmove, and |score cp| must stay below the mate range (smoke; counts printed)."""
import subprocess,sys
FENS=["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1","r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - - 0 9",
"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1","8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1","4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
"rnbqkb1r/pp1p1ppp/4pn2/2p5/2PP4/2N5/PP2PPPP/R1BQKBNR w KQkq - 0 4","r2q1rk1/ppp2ppp/2n1bn2/3pp3/1b2P3/2NP1N2/PPP1BPPP/R1BQ1RK1 w - - 0 8",
"2rr3k/pp3pp1/1nnqbN1p/3pN3/2pP4/2P3Q1/PPB4P/R4RK1 w - - 0 1","6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1","r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
"r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10","3r2k1/pp3ppp/2p5/4p3/4P3/2P2N2/PP3PPP/3R2K1 b - - 0 20"]
def run(exe,net,fen,depth,opts=()):
    cmds=["uci",f"setoption name EvalFile value {net}","setoption name Threads value 1","setoption name Hash value 16"]+[f"setoption name {o.split('=')[0]} value {o.split('=')[1]}" for o in opts]+["isready","ucinewgame",f"position fen {fen}",f"go depth {depth}"]
    p=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    p.stdin.write("\n".join(cmds)+"\n");p.stdin.flush()
    best=None;last=None  # wait for bestmove before quit: an early quit aborts the search
    for l in p.stdout:
        if l.startswith("info") and " nodes " in l and " score " in l:last=l
        if l.startswith("bestmove"):best=l.split()[1];break
    p.stdin.write("quit\n");p.stdin.flush();p.wait(timeout=20)
    if best is None:raise RuntimeError(f"no bestmove {exe} {fen} {opts}")
    return best,last.split(" score ")[1].split()[:2],last.split(" nodes ")[1].split()[0]
old,new,net=sys.argv[1:4];depth=int(sys.argv[4]) if len(sys.argv)>4 else 9;bad=0
for opts in [(),("CorrHist=1",)]:
    ok=0
    for f in FENS:
        a=run(old,net,f,depth,opts);b=run(new,net,f,depth,opts)
        if a==b:ok+=1
        else:bad+=1;print("MISMATCH",opts,f,a,b)
    print("identical",opts or "(defaults)",ok,"/",len(FENS))
for opts in [("CorrHist=2",),("CorrHist=3",),("CorrHist=3","CorrMinor=1")]:
    diff=0;nd=0;nn=0
    for f in FENS:
        a=run(new,net,f,depth);b=run(new,net,f,depth,opts)
        diff+=a[0]!=b[0];nd+=int(a[2]);nn+=int(b[2])
        if b[1][0]=="cp" and abs(int(b[1][1]))>=20000:bad+=1;print("SCORE RANGE",opts,f,b)
    print(opts,"bestmove changes",diff,"/",len(FENS),"nodes default",nd,"opt",nn)
print("RESULT","PASS" if bad==0 else f"FAIL ({bad})");sys.exit(1 if bad else 0)
