import subprocess,sys,random,re,chess,hashlib
base,new,net=sys.argv[1:4]
rng=random.Random(20261225); fens=[]; seen=set()
while len(fens)<200:
    b=chess.Board()
    for _ in range(rng.randint(8,60)):
        m=list(b.legal_moves)
        if not m: break
        # prefer captures sometimes so material leaves the board
        c=[x for x in m if b.is_capture(x)]
        b.push(rng.choice(c) if c and rng.random()<0.4 else rng.choice(m))
    if b.is_game_over() or b.fen() in seen: continue
    seen.add(b.fen()); fens.append(b.fen())
def run(exe,go,opts):
    p=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    def w(s): p.stdin.write(s+"\n"); p.stdin.flush()
    for o in opts: w(o)
    out=[]
    for f in fens:
        w("ucinewgame"); w("position fen "+f); w(go)
        lines=[]
        for l in p.stdout:
            l=l.strip()
            if l.startswith("info depth"): lines.append(re.sub(r" (nps|time|hashfull) \d+","",l))
            if l.startswith("info string EvalFile rejected"): sys.exit("net rejected")
            if l.startswith("bestmove"): lines.append(l); break
        out.append(lines)
    w("quit"); p.wait(); return out
def nodes(o): return sum(int(re.search(r" nodes (\d+)",x[-2]).group(1)) for x in o)
MAX="PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1 Hash=64"
for evname,ev in (("max-a2",["setoption name EvalFile value "+net]+["setoption name %s value %s"%tuple(o.split("=")) for o in MAX.split()]),):
    for go in ("go depth 10","go nodes 100000"):
        a=run(base,go,ev); b=run(new,go,ev); c=run(new,go,ev+["setoption name LmrCutoffCnt value 0"])
        on=run(new,go,ev+["setoption name LmrCutoffCnt value 1"])
        h=hashlib.sha256(repr(a).encode()).hexdigest()[:16]
        print(f"{evname:9s} {go:15s} positions={len(fens)} off_identical={a==b==c} info_lines={sum(map(len,a))} nodes_base={nodes(a)} nodes_on={nodes(on)} bestmove_changed_on={sum(x[-1].split()[1]!=y[-1].split()[1] for x,y in zip(a,on))} digest={h}")
