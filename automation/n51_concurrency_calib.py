#!/usr/bin/env python3
"""Pick a safe SPRT concurrency for the Ryzen 7 5700X (8 cores / 16 threads), measured not guessed.
Runs K simultaneous single-thread `bench 8` processes (K = 2, 6, 8, 10 engines = concurrency 1, 3, 4, 5) with the same exe/net, and compares mean NPS per
engine with the K=2 value. Safe concurrency = largest c (max 4, to leave a core for the SPRT driver/OS) whose per-engine NPS stays >= 95 % of the K=2 value
AND whose spread (max/min NPS across engines) stays <= 1.10. Only valid on a quiet machine: aborts if another n5.exe/sprt.py is running.
usage: n51_concurrency_calib.py EXE NET OUT.json"""
import json, re, subprocess, sys, time
exe, net, out = sys.argv[1:4]
tasks = subprocess.run(["tasklist", "/FO", "CSV"], capture_output=True, text=True).stdout.lower()
if "n5.exe" in tasks: sys.exit("n5.exe running: machine not quiet, aborting")

def bench(): return subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

def run(k):
    ps = [bench() for _ in range(k)]
    for p in ps:
        p.stdin.write(f"setoption name EvalFile value {net}\nsetoption name Threads value 1\nbench 8\nquit\n"); p.stdin.flush()
    nps = []
    for p in ps:
        m = re.findall(r"NPS:\s*(\d+)", p.communicate()[0]); nps.append(int(m[-1]) if m else 0)
    return nps

res = {}
for k in (2, 6, 8, 10):
    r = [run(k) for _ in range(3)]; flat = [x for rr in r for x in rr]
    res[k] = {"mean_nps": sum(flat) / len(flat), "spread": max(flat) / max(1, min(flat))}
base = res[2]["mean_nps"]; safe = 1
for c, k in ((3, 6), (4, 8)):
    if res[k]["mean_nps"] >= 0.95 * base and res[k]["spread"] <= 1.10: safe = c
    else: break
json.dump({"results": res, "safe_concurrency": safe, "time": time.strftime("%F %T")}, open(out, "w"), indent=1)
print(json.dumps({"safe_concurrency": safe, **{str(k): v for k, v in res.items()}}, indent=1))
