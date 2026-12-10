"""Reproduce the fixed-node transport timing/byte-parity pilot (no Elo claim)."""
import argparse,hashlib,json,statistics,subprocess,sys,time
from pathlib import Path
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","net","openings","out"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--nodes",type=int,nargs="+",default=[1000,4000])
    p.add_argument("--pairs",type=int,default=6)
    p.add_argument("--repeats",type=int,default=3)
    a=p.parse_args()
    if min(a.nodes+[a.pairs,a.repeats])<1:p.error("positive parameters")
    a.out.mkdir(parents=True,exist_ok=False)
    hashes={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in (a.engine,a.net,a.openings)}
    report={"input_sha256":hashes,"runs":[]}
    runner=Path(__file__).with_name("sprt.py")
    for nodes in a.nodes:
        for i in range(a.repeats):
            pg={}
            for arm in (("standard","fast") if i%2==0 else ("fast","standard")):
                stem=a.out/f"{nodes}-{i}-{arm}"
                cmd=[sys.executable,str(runner),"--candidate",str(a.engine.resolve()),"--baseline",str(a.engine.resolve()),
                     "--cand-opt","EvalFile="+str(a.net.resolve()),"--base-opt","EvalFile="+str(a.net.resolve()),
                     "--cand-opt","Threads=1","--base-opt","Threads=1","--cand-opt","Hash=1","--base-opt","Hash=1",
                     "--openings",str(a.openings),"--nodes",str(nodes),"--concurrency","1","--max-pairs",str(a.pairs),
                     "--no-sprt-stop","--state",str(stem)+".jsonl","--pgn",str(stem)+".pgn"]
                if arm=="fast":cmd.append("--fast-node-uci")
                t=time.perf_counter()
                r=subprocess.run(cmd,capture_output=True,text=True,check=True)
                elapsed=time.perf_counter()-t
                Path(str(stem)+".log").write_text(r.stdout+r.stderr)
                data=[json.loads(line) for line in Path(str(stem)+".jsonl").read_text().splitlines()]
                if len(data)!=a.pairs or any(x["forfeits"] for x in data):raise ValueError("incomplete or forfeited match")
                for x in data:x.pop("fast_node_uci",None)
                pg[arm]=data
                report["runs"].append(dict(nodes=nodes,trial=i,arm=arm,seconds=elapsed))
            if pg["standard"]!=pg["fast"]:raise ValueError("complete pair evidence differs")
            print(nodes,i,"complete state/PGN parity",flush=True)
    report["median_ratios"]={str(n):statistics.median(r["seconds"] for r in report["runs"] if r["nodes"]==n and r["arm"]=="standard")/
        statistics.median(r["seconds"] for r in report["runs"] if r["nodes"]==n and r["arm"]=="fast") for n in a.nodes}
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h for p,h in hashes.items()):raise ValueError("input changed")
    (a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report["median_ratios"])
if __name__=="__main__":main()
