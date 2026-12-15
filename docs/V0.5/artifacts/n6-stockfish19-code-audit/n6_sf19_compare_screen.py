#!/usr/bin/env python3
"""Replay one independent opt-in search experiment against the pinned RC1 dev gate.
This is a fixed-node screen using cached exact FEN/move SF19 judgements, not a new
judge, time-budget test, holdout or strength test. Unknown/conflicting moves are not green.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

NET_SHA = "38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9"
JUDGE_SHA = "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0"
SUITE_SHA = "a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76"

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def reader(p):
    data = json.loads(Path(p).read_text())
    if data["suite_sha256"] != SUITE_SHA or data["judge_sha256"] != JUDGE_SHA:
        raise ValueError(f"Different official suite or judge: {p}")
    return data

class Engine:
    def __init__(self, path, net, option=None, value=0):
        self.p = subprocess.Popen([str(Path(path).resolve())], text=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=1)
        self.send("uci")
        hello = self.until("uciok")
        if option and not any(l.startswith(f"option name {option} ") for l in hello):
            raise RuntimeError(f"UCI option not present: {option}")
        opts = [("Threads",1),("Hash",128),("Move Overhead",0),("OwnBook","false"),("EvalFile",str(Path(net).resolve()))]
        if option:
            opts.append((option,value))
        for k,v in opts:
            self.send(f"setoption name {k} value {v}")
        self.ready()
    def send(self,s):
        self.p.stdin.write(s+"\n")
        self.p.stdin.flush()
    def until(self,prefix):
        lines = []
        while True:
            l = self.p.stdout.readline()
            if not l:
                raise RuntimeError("Engine EOF")
            lines.append(l.strip())
            if l.startswith(prefix):
                return lines
    def ready(self):
        self.send("isready")
        self.until("readyok")
    def run(self,fen):
        self.send("ucinewgame")
        self.ready()
        self.send("position fen "+fen)
        self.send("go nodes 25000")
        lines = self.until("bestmove")
        info = [l for l in lines if l.startswith("info depth ") and " pv " in l]
        if not info:
            raise RuntimeError("No complete iteration: "+fen)
        m = re.search(r"depth (\d+) seldepth (\d+) score (cp|mate) (-?\d+) nodes (\d+).* pv (.*)",info[-1])
        if not m:
            raise RuntimeError(info[-1])
        return dict(move=lines[-1].split()[1],depth=int(m[1]),seldepth=int(m[2]),
                    score_type=m[3],score=int(m[4]),completed_nodes=int(m[5]),pv=m[6])
    def close(self):
        self.send("quit")
        self.p.wait(timeout=10)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--baseline",required=True)
    p.add_argument("--candidate",required=True)
    p.add_argument("--net",required=True)
    p.add_argument("--official",required=True)
    p.add_argument("--cache",action="append",default=[])
    p.add_argument("--option",required=True,choices=["TTQuietHist","FutilityUpper","PawnThreatOrder"])
    p.add_argument("--output",required=True)
    a=p.parse_args()
    if sha(a.net)!=NET_SHA:
        raise ValueError("Wrong network")
    report=reader(a.official)
    rows=report["results"]["25k"]["rows"]
    if len(rows)!=504 or sum(r["A0"]["gross"] for r in rows)!=24:
        raise ValueError("Wrong RC1 baseline")
    cache={}
    for data in [report]+[reader(p) for p in a.cache]:
        for budget in data["results"].values():
            for r in budget["rows"]:
                for arm in ("A","A0"):
                    v=r.get(arm)
                    if v and v.get("move"):
                        cache.setdefault((r["fen"],v["move"]),set()).add(v["gross"])
    def verdict(fen,move):
        v=cache.get((fen,move),set())
        return next(iter(v)) if len(v)==1 else None
    engines=[]
    results=[]
    try:
        engines.append(Engine(a.baseline,a.net))
        engines.append(Engine(a.candidate,a.net,a.option,0))
        engines.append(Engine(a.candidate,a.net,a.option,1))
        for i,r in enumerate(rows):
            base,off,on=[e.run(r["fen"]) for e in engines]
            if base!=off or base["move"]!=r["A0"]["move"]:
                raise RuntimeError(f"Default parity or historical bestmove mismatch at {i}")
            results.append(dict(i=i,fen=r["fen"],base=base,off=off,on=on,
                                base_gross=r["A0"]["gross"],on_gross=verdict(r["fen"],on["move"])))
    finally:
        for e in engines:
            e.close()
        Path(a.output).write_text(json.dumps(dict(option=a.option, baseline_sha256=sha(a.baseline),
                candidate_sha256=sha(a.candidate), net_sha256=NET_SHA, judge_sha256=JUDGE_SHA,
                suite_sha256=SUITE_SHA, rows=results),indent=2))
    print("known gross,",sum(r["on_gross"] is True for r in results))
    print("unknown,",sum(r["on_gross"] is None for r in results))

if __name__=="__main__":
    main()
