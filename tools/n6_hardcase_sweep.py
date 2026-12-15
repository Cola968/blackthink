import argparse, json, pathlib, subprocess, re
ROOT=pathlib.Path(__file__).resolve().parent
CASES=[{"i":209,"fen":"8/5k2/1b6/p5B1/1pP1p3/1P5R/6r1/4K3 w - - 0 51","reference":"g5d2","baseline":{"H512":"g5e3","H256":"g5e3"}},{"i":442,"fen":"8/7p/6pP/2pnk1K1/B7/P7/1P6/8 b - - 1 48","reference":"d5f6","baseline":{"H512":"c5c4","H256":"d5f4"}},{"i":466,"fen":"4b2r/2q1kp1N/1n1p1bpQ/2pB3p/p1P1P3/P3N2P/5PP1/4R1K1 b - - 11 38","reference":"e7d8","baseline":{"H512":"f6d4","H256":"f6c3"}}]
parser=argparse.ArgumentParser()
parser.add_argument("--engine", type=pathlib.Path, required=True)
parser.add_argument("--h256", type=pathlib.Path, required=True)
parser.add_argument("--h512", type=pathlib.Path, required=True)
parser.add_argument("--output", type=pathlib.Path, required=True)
args=parser.parse_args()
NETS={"H256":args.h256.resolve(),"H512":args.h512.resolve()}
def search(net,case,nodes,forced=None,opts=None):
    p=subprocess.Popen([str(args.engine.resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
    def send(s):
        p.stdin.write(s+"\n");p.stdin.flush()
    def read_until(end):
        ret=[]
        while True:
            l=p.stdout.readline()
            if not l: raise RuntimeError("engine ended: "+str(ret[-5:]))
            l=l.strip();ret.append(l)
            if l.startswith(end):return ret
    try:
        send("uci");read_until("uciok")
        for k,v in {"Threads":1,"Hash":128,"Move Overhead":0,"OwnBook":"false","EvalFile":NETS[net],**(opts or {})}.items():send(f"setoption name {k} value {v}")
        send("isready");ready=read_until("readyok")
        send("ucinewgame");send("position fen "+case["fen"])
        send(f"go nodes {nodes}"+(f" searchmoves {forced}" if forced else ""))
        lines=read_until("bestmove")
        infos=[s for s in lines if s.startswith("info depth ")]
        if not infos:raise RuntimeError("no completed iteration")
        last=infos[-1]; m=re.search(r"score (cp|mate) (-?\d+)",last);d=re.search(r"depth (\d+)",last)
        return {"case":case["i"],"net":net,"budget":nodes,"forced":forced,"move":lines[-1].split()[1],"score_type":m[1],"score":int(m[2]),"depth":int(d[1]),"last_info":last,"options":opts or {}}
    finally:
        try:send("quit");p.wait(timeout=5)
        except Exception:p.kill();p.wait()
out=args.output
with out.open("w") as f:
    def one(net,c,n,forced=None,opts=None):
        d=search(net,c,n,forced,opts);print(json.dumps(d),flush=True);f.write(json.dumps(d)+"\n");f.flush();return d
    for c in CASES:
      for net in NETS:
        d=one(net,c,25000)
        if d["move"]!=c["baseline"][net]:raise RuntimeError(f"unmatched 25k control {c['i']} {net} {d['move']} vs {c['baseline'][net]}")
    for c in CASES:
      for net in NETS:
        for n in (100000,400000,1000000,2000000):one(net,c,n)
    for c in CASES:
      for n in (25000,400000,2000000):
        for move in dict.fromkeys((c["reference"],c["baseline"]["H512"])):
          one("H512",c,n,move)
