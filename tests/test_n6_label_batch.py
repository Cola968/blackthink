"""Verify direct and UCI fixed-node label identity on the same binary/net.
Run with: python tests/test_n6_label_batch.py ENGINE NET FENS [count] [nodes]
"""
import subprocess,sys,time,json
from pathlib import Path

def native(exe,net,fens,nodes,policy,hash_mb=16):
    jobs="".join(f"{i}\t{fen}\n" for i,fen in enumerate(fens))
    t=time.perf_counter()
    r=subprocess.run([exe,"label-batch",net,str(nodes),str(hash_mb),policy],
                     input=jobs,text=True,capture_output=True,check=True,timeout=300)
    dt=time.perf_counter()-t
    rows=[]
    for i,line in enumerate(r.stdout.splitlines()):
        id,score,depth,move,actual=line.split("\t")
        assert int(id)==i and int(actual)>0
        rows.append((score,int(depth),move))
    assert len(rows)==len(fens)
    return rows,dt

def uci(exe,net,fens,nodes,policy,hash_mb=16):
    t=time.perf_counter()
    with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as p:
        def send(s):
            p.stdin.write(s+"\n");p.stdin.flush()
        def until(prefix):
            while True:
                line=p.stdout.readline()
                if not line: raise RuntimeError(f"UCI exited waiting for {prefix}")
                if line.startswith(prefix): return line
        send("uci");until("uciok")
        send(f"setoption name Hash value {hash_mb}")
        send("setoption name Threads value 1")
        send(f"setoption name EvalFile value {net}")
        send("isready");until("readyok")
        rows=[]
        for fen in fens:
            if policy=="fresh":
                send("ucinewgame");send("isready");until("readyok")
            send("position fen "+fen);send(f"go nodes {nodes}")
            score=depth=None
            while True:
                line=p.stdout.readline()
                if not line:raise RuntimeError("no bestmove")
                tok=line.split()
                if line.startswith("info depth ") and "score" in tok:
                    j=tok.index("score");score=" ".join(tok[j+1:j+3]);depth=int(tok[2])
                if line.startswith("bestmove "):
                    assert score is not None
                    rows.append((score,depth,tok[1]));break
        send("quit");p.wait(timeout=10)
    return rows,time.perf_counter()-t

def main():
    exe,net,fens=map(lambda x:str(Path(x).resolve()),sys.argv[1:4])
    count=int(sys.argv[4]) if len(sys.argv)>4 else 100
    nodes=int(sys.argv[5]) if len(sys.argv)>5 else 40000
    positions=Path(fens).read_text().splitlines()[:count]
    for policy in ("retain","fresh"):
        a,t1=uci(exe,net,positions,nodes,policy)
        b,t2=native(exe,net,positions,nodes,policy)
        assert a==b, next(((i,x,y) for i,(x,y) in enumerate(zip(a,b)) if x!=y), "count mismatch")
        print(json.dumps({"policy":policy,"nodes":nodes,"positions":len(positions),
                          "parity":len(positions),"uci_seconds":t1,"direct_seconds":t2,
                          "speedup":t1/t2}),flush=True)
    bad=subprocess.run([exe,"label-batch",net,str(nodes),"16","fresh"],
                       input="2\tbad fen\n",text=True,capture_output=True)
    assert bad.returncode!=0 and not bad.stdout
if __name__=="__main__":main()
