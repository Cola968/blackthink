#!/usr/bin/env python3
"""Measure engine throughput vs. Windows 'maximum processor state' (AC) and number of parallel engine instances.
Restores the original AC value at the end. Instances run at IDLE priority so a live Lichess bot always wins the CPU."""
import json, subprocess, sys, time, re
from pathlib import Path
WORK = Path(__file__).resolve().parents[2]
EXE = WORK / "bt-v5-clean/out/bt-v5-static.exe"; NET = WORK / "n4b-night-2026-12-11/N4b-B1.bnn"
OUT = WORK / "n5-experiments/cpu-scaling.json"; NODES = 12_000_000; IDLE = 0x40
def pc(*a): return subprocess.run(["powercfg", *a], capture_output=True, text=True, encoding="mbcs", errors="replace")
def get_ac():
    t = pc("/q", "SCHEME_CURRENT", "SUB_PROCESSOR", "PROCTHROTTLEMAX").stdout
    return int(re.search(r"Wechselstrom\w*:\s*0x([0-9a-fA-F]+)", t).group(1), 16)
def set_ac(v):
    r = pc("/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PROCTHROTTLEMAX", str(v)); pc("/setactive", "SCHEME_CURRENT")
    if r.returncode: raise SystemExit("powercfg refused: " + r.stdout + r.stderr)
def run_n(n):
    inp = f"setoption name EvalFile value {NET}\nsetoption name Hash value 64\nposition startpos\ngo nodes {NODES}\n"
    t0 = time.time(); ps = []
    for _ in range(n):
        p = subprocess.Popen([str(EXE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, creationflags=IDLE)
        p.stdin.write(inp); p.stdin.flush(); ps.append(p)
    nodes = 0
    for p in ps:
        for line in p.stdout:
            if line.startswith("bestmove"): break
            m = re.search(r" nodes (\d+)", line)
            if m: last = int(m.group(1))
        nodes += last; p.stdin.write("quit\n"); p.stdin.flush(); p.wait(10)
    return nodes / (time.time() - t0)
if __name__ == "__main__":
    orig = get_ac(); res = {"original_ac_max_state": orig, "nodes_per_instance": NODES, "runs": []}
    try:
        for lim in (100, 90, 85, 75):
            set_ac(lim); time.sleep(4)
            for n in (4, 8, 12, 16):
                v = [run_n(n) for _ in range(2)]
                res["runs"].append({"limit": lim, "workers": n, "total_nps": [round(x) for x in v]}); print(lim, n, [round(x) for x in v], flush=True)
    finally:
        set_ac(orig); res["restored"] = get_ac(); OUT.write_text(json.dumps(res, indent=1)); print("restored", res["restored"])
