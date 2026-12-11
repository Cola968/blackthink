#!/usr/bin/env python3
"""Probe fixed positions with several nets/node budgets (single thread, BelowNormal). usage: n5_probe.py OUT.json"""
import json, re, subprocess, sys, time
from pathlib import Path
W = Path(__file__).resolve().parents[2]
EXE = W / "bt-v5-clean/out/bt-v5-static.exe"
NETS = {"N4": W / "blackthink-n4-fast-v5-2026-12-09/milestones/25m-final/n4-night-run-2026-12-10-runtime-fix/training/A2-mat-h256-scratch.bnn",
        "B1": W / "n4b-night-2026-12-11/N4b-B1.bnn", "B2": W / "n4b-night-2026-12-11/N4b-B2.bnn"}
POS = {"zugzwang16": ("8/8/8/2p5/1pp5/brpp4/qpprpK1P/1nkbn3 w - - 0 1", "f2e1"), "fine70": ("8/k7/3p4/p2P1p2/P2P1P2/8/8/K7 w - - 0 1", "a1b1")}
def probe(net, fen, nodes):
    inp = f"setoption name EvalFile value {net}\nsetoption name Hash value 256\nposition fen {fen}\ngo nodes {nodes}\n"
    p = subprocess.Popen([str(EXE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, creationflags=0x4000)
    p.stdin.write(inp); p.stdin.flush(); last = ""; best = ""
    for line in p.stdout:
        if line.startswith("info") and " score " in line: last = line
        if line.startswith("bestmove"): best = line.split()[1]; break
    p.stdin.write("quit\n"); p.stdin.flush(); p.wait(10)
    m = re.search(r"score (cp|mate) (-?\d+)", last); d = re.search(r"depth (\d+)", last)
    return {"best": best, "score": (m.group(1) + " " + m.group(2)) if m else None, "depth": int(d.group(1)) if d else None}
if __name__ == "__main__":
    res = []
    for pn, (fen, want) in POS.items():
        for nn, net in NETS.items():
            if not net.is_file(): continue
            for nodes in (4_000_000, 16_000_000, 64_000_000):
                t = time.time(); r = probe(net, fen, nodes); r.update(pos=pn, net=nn, nodes=nodes, want=want, ok=r["best"] == want, secs=round(time.time() - t, 1))
                res.append(r); print(r, flush=True)
    Path(sys.argv[1]).write_text(json.dumps(res, indent=1))
