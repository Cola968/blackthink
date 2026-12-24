#!/usr/bin/env python3
"""Sustained CPU operating-point test: total/per-engine NPS, RAPL package power, effective frequency, NPS per watt, per max-processor-state limit.
usage: n5_cpu_scaling2.py SECONDS limit:workers [limit:workers ...]   Restores the original AC max state at the end. Instances run at IDLE priority."""
import json, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); import n5_cpu_scaling as b
def counter(path):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Counter '{path}').CounterSamples | % {{ $_.CookedValue }}"], capture_output=True, text=True)
    return [float(x.replace(",", ".")) for x in r.stdout.split()]
PKG = "\\Energiemessung(RAPL_Package0_PKG)\\Leistung"; FREQ = "\\Prozessorinformationen(_Total)\\Tatsächliche Frequenz"
def run(n, secs):
    inp = f"setoption name EvalFile value {b.NET}\nsetoption name Hash value 64\nposition startpos\ngo movetime {int(secs*1000)}\n"
    ps = []
    for _ in range(n):
        p = subprocess.Popen([str(b.EXE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, creationflags=b.IDLE)
        p.stdin.write(inp); p.stdin.flush(); ps.append(p)
    t0 = time.time(); watts, mhz = [], []
    time.sleep(5)
    while time.time() - t0 < secs - 3:
        w = counter(PKG); f = counter(FREQ)
        if w: watts.append(w[0] / 1000.0)
        if f: mhz.append(f[0])
    nodes = 0; per = []
    for p in ps:
        last = 0
        for line in p.stdout:
            m = re.search(r" nodes (\d+)", line)
            if m: last = int(m.group(1))
            if line.startswith("bestmove"): break
        per.append(last / secs); nodes += last; p.stdin.write("quit\n"); p.stdin.flush(); p.wait(10)
    return {"workers": n, "total_nps": round(nodes / secs), "nps_per_engine": round(sum(per) / len(per)), "pkg_watts_avg": round(sum(watts) / max(1, len(watts)), 1),
            "mhz_avg": round(sum(mhz) / max(1, len(mhz))), "nps_per_watt": round(nodes / secs / max(1, sum(watts) / max(1, len(watts))))}
if __name__ == "__main__":
    secs = float(sys.argv[1]); cfgs = [tuple(map(int, a.split(":"))) for a in sys.argv[2:]]
    orig = 100; out = Path(b.OUT.parent / f"cpu-scaling2-{int(time.time())}.json"); res = {"original": orig, "secs": secs, "runs": []}
    try:
        for lim, n in cfgs:
            b.set_ac(lim); time.sleep(5); r = run(n, secs); r["limit"] = lim; res["runs"].append(r); print(r, flush=True)
    finally:
        b.set_ac(orig); res["restored"] = b.get_ac(); out.write_text(json.dumps(res, indent=1)); print("restored", res["restored"], out)
