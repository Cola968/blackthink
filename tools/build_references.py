#!/usr/bin/env python3
"""Build exact public reference tags on Linux; generate local opponent/anchor manifests.

Run from a clean workspace with git, gcc, g++, make and python-chess installed.
No third-party binaries or code are copied into Blackthink.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import chess.engine

def cmd(args,cwd=None):
    subprocess.run([str(a) for a in args],cwd=cwd,check=True)

def output(args,cwd=None):
    return subprocess.check_output(args,cwd=cwd,text=True).strip()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--pool",default="docs/calibration/reference_pool.json")
    p.add_argument("--out",required=True)
    args=p.parse_args()
    root=Path(args.out).resolve()
    root.mkdir(parents=True,exist_ok=True)
    refs=json.loads(Path(args.pool).read_text())
    opponents=[]
    for r in refs:
        key=r["id"]; src=root/"src"/key; binary=root/"bin"/key
        src.parent.mkdir(parents=True,exist_ok=True); binary.parent.mkdir(parents=True,exist_ok=True)
        if not src.exists():
            cmd(["git","clone","--depth","1","--branch",r["tag"],r["repo"],src])
        actual=output(["git","rev-parse","HEAD"],src)
        if actual!=r["commit"] or output(["git","status","--porcelain","--untracked-files=no"],src):
            raise RuntimeError(f"{key}: source commit or cleanliness mismatch")
        if key=="pulse":
            cmd(["g++","-std=c++11","-O3","-DNDEBUG","-pthread","-include","exception",*sorted((src/"src/main/cpp").glob("*.cpp")),"-o",binary],src)
        elif key=="badchess":
            cmd(["gcc","-O3","-DNDEBUG","-march=native","-fcommon",*sorted(src.glob("*.c")),"-o",binary,"-lm","-pthread"],src)
        elif key=="zugblitz":
            cmd(["make","CC=gcc","MODE=release"],src)
            binary.write_bytes((src/"zugblitz").read_bytes())
        elif key=="robocide":
            cmd(["make","-C","src"],src)
            binary.write_bytes((src/"src/robocide").read_bytes())
        elif key=="spacedog":
            cmd(["gcc","-O3","-DNDEBUG","-pthread","-I.","-Ifathom/src",*sorted(src.glob("*.c")),"fathom/src/tbprobe.c","-o",binary,"-lm"],src)
        elif key=="cinnamon":
            cmd(["make","-C","src","cinnamon64-modern"],src)
            binary.write_bytes((src/"src/cinnamon").read_bytes())
        else:
            raise ValueError("unknown reference build recipe")
        binary.chmod(0o755)
        with chess.engine.SimpleEngine.popen_uci(str(binary),timeout=10) as engine:
            if r["uci_name"] is not None and engine.id.get("name") != r["uci_name"]:
                raise RuntimeError(f"{key}: unexpected UCI name {engine.id}")
            engine.ping()
            probe=engine.play(chess.Board(),chess.engine.Limit(white_clock=5,black_clock=5,white_inc=.05,black_inc=.05))
            if probe.move not in chess.Board().legal_moves:
                raise RuntimeError(f"{key}: illegal probe move")
            r["observed_uci_id"]=engine.id
        if output(["git","status","--porcelain","--untracked-files=no"],src):
            raise RuntimeError(f"{key}: build changed tracked source")
        r["binary_sha256"]=hashlib.sha256(binary.read_bytes()).hexdigest()
        opponents.append({"id":key,"command":[str(binary)],"options":{"Book":False} if key=="spacedog" else {}})
    (root/"ratings.json").write_text(json.dumps(refs,indent=2)+"\n")
    (root/"opponents.json").write_text(json.dumps(opponents,indent=2)+"\n")
    print(f"Built and probed {len(refs)} exact references; manifests: {root}")

if __name__=="__main__": main()
