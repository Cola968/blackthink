#!/usr/bin/env python3
"""Offline gate for future N4-Fast target, never modifies live client config."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import os

N4_SHA="f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1"

def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def missing_options(lines):
    names={m.group(1):m.group(2) for x in lines if (m:=re.match(r"option name (.+?) type (.+)",x))}
    requirements={"EvalFile":"string","EvalMode":"combo","Hash":"spin","Threads":"spin",
                  "Move Overhead":"spin","SyzygyPath":"string","Ponder":"check"}
    bad=[k for k,t in requirements.items() if not names.get(k,"").startswith(t)]
    for k,target in (("Hash",512),("Threads",4),("Move Overhead",200)):
        if k not in bad:
            m=re.search(r" min (-?\d+) max (-?\d+)",names[k])
            if not m or not int(m[1])<=target<=int(m[2]):bad.append(k)
    return bad
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary",type=Path,required=True)
    p.add_argument("--binary-sha256",required=True)
    p.add_argument("--net",type=Path,required=True)
    p.add_argument("--syzygy",type=Path,required=True)
    a=p.parse_args()
    if sha(a.binary)!=a.binary_sha256 or sha(a.net)!=N4_SHA:raise ValueError("unverified binary/net")
    if os.name=="nt":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)
    if any(c in str(a.net.resolve())+str(a.syzygy.resolve()) for c in ("\r","\n")):raise ValueError("invalid path")
    inp="uci\nquit\n"
    def run(inp):
        return subprocess.run([str(a.binary.resolve())],input=inp,text=True,capture_output=True,timeout=30,check=True).stdout.splitlines()
    output=run(inp)
    if "uciok" not in output:raise ValueError("no uciok")
    bad=missing_options(output)
    if bad:raise ValueError("target UCI requirements unavailable: "+", ".join(bad))
    if not any(a.syzygy.rglob("*.rtbw")) or not any(a.syzygy.rglob("*.rtbz")):raise ValueError("no WDL/DTZ files")
    output=run(f"uci\nsetoption name EvalFile value {a.net.resolve()}\nsetoption name EvalMode value nnue\nsetoption name Threads value 4\nsetoption name Hash value 512\nsetoption name SyzygyPath value {a.syzygy.resolve()}\nisready\nquit\n")
    if "info string EvalFile loaded: hidden 256" not in output or "readyok" not in output or any("EvalFile rejected" in l for l in output):
        raise ValueError("N4 load failed")
    print("OPTIONS ONLY PASS — verify full tablebase coverage, root probes, SMP/ponder, live client release gates separately")
if __name__=="__main__":main()
