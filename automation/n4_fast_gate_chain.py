#!/usr/bin/env python3
"""Second overnight chain (restartable): idle-machine NPS, engine non-regression, LazyLegal A/B, N4b seed-2 STC.

Runs only after the N4b night runner has ended (checked via its lock). Results go to
n4b-night-2026-12-11/gate/*.json|log. SPRTs: claim_draw=False inside tools/sprt.py, no Syzygy,
no pondering, paired balanced openings. Hard stop at CUTOFF; unfinished SPRTs are marked preliminary.
"""
import datetime as dt, json, os, re, statistics, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve(); REPO = HERE.parents[1]; WORK = HERE.parents[2]
OUT = WORK / "n4b-night-2026-12-11"; G = OUT / "gate"; LOG = G / "chain.log"
PY = WORK / "pytorch-v05-cu132/Scripts/python.exe"
Q = WORK / "bt-lazylegal-build/outq/bt-q-static-lto.exe"          # quality-safety release candidate (static)
V5 = WORK / "n4-fastgen-ryzen-2026-12-09/branch-builds/candidate-v5/blackthink.exe"
N4 = WORK / "blackthink-n4-fast-v5-2026-12-09/milestones/25m-final/n4-night-run-2026-12-10-runtime-fix/training/A2-mat-h256-scratch.bnn"
B1, B2 = OUT / "N4b-B1.bnn", OUT / "N4b-B2.bnn"
OPEN = REPO / "tools/openings/balanced_8ply_confirm.txt"
CUTOFF = dt.datetime(2026, 12, 11, 4, 45)


def log(m):
    line = f"{dt.datetime.now():%H:%M:%S} {m}"; print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f: f.write(line + "\n")


def runner_alive():
    import msvcrt
    p = OUT / "runner.lock"
    if not p.exists(): return False
    f = p.open("a+b"); f.seek(0)
    try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1); return False
    except OSError: return True
    finally: f.close()


def nps(exe, net, opts=(), reps=5):
    vals, nodes = [], None
    for _ in range(reps):
        inp = f"setoption name EvalFile value {net}\n" + "".join(f"setoption name {k} value {v}\n" for k, v in opts) + "bench 8\nquit\n"
        out = subprocess.run([str(exe)], input=inp, capture_output=True, text=True, timeout=300).stdout
        nodes = int(re.search(r"Nodes searched: (\d+)", out).group(1)); vals.append(int(re.search(r"NPS: (\d+)", out).group(1)))
    return {"nodes": nodes, "nps_median": int(statistics.median(vals)), "nps_all": vals}


def sprt(key, cand, cand_opts, base, base_opts, budget, conc, pairs, elo0, elo1):
    if (G / f"{key}.done.json").exists(): return
    left = (CUTOFF - dt.datetime.now()).total_seconds()
    if left < 300: log(f"skip {key}: out of time"); return
    cmd = [str(PY), str(REPO / "tools/sprt.py"), "--candidate", str(cand), "--baseline", str(base),
           "--openings", str(OPEN), "--concurrency", str(conc), "--max-pairs", str(pairs), "--min-pairs", "40",
           "--elo0", str(elo0), "--elo1", str(elo1), "--alpha", ".05", "--beta", ".05", *budget,
           "--state", str(G / f"{key}.jsonl"), "--pgn", str(G / f"{key}.pgn")]
    for k, v in cand_opts: cmd += ["--cand-opt", f"{k}={v}"]
    for k, v in base_opts: cmd += ["--base-opt", f"{k}={v}"]
    log(f"start {key}")
    done = True
    with (G / f"{key}.log").open("a", encoding="utf-8") as f:
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)
        try: p.wait(timeout=left)
        except subprocess.TimeoutExpired:
            done = False; subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True); p.wait()
    t = (G / f"{key}.log").read_text(encoding="utf-8", errors="replace").splitlines()
    verdict = next((l for l in reversed(t) if l.startswith("verdict:")), None)
    last = next((l for l in reversed(t) if l.startswith("pairs ")), None)
    (G / f"{key}.done.json").write_text(json.dumps({"verdict": verdict, "last": last, "preliminary": verdict is None, "timed_out": not done}, indent=2), encoding="utf-8")
    log(f"{key}: {verdict or 'PRELIMINARY'} | {last}")


def main():
    G.mkdir(exist_ok=True)
    while runner_alive():
        time.sleep(20)
    log("runner finished; machine idle -> start chain")
    r = G / "nps.json"
    if not r.exists():
        res = {"quality_static_lto_LazyLegal0": nps(Q, B1, [("LazyLegal", 0)]), "quality_static_lto_LazyLegal1": nps(Q, B1, [("LazyLegal", 1)]),
               "candidate_v5": nps(V5, B1), "note": "bench depth 8, 1 thread (engine has no Threads option), idle machine, 5 reps"}
        r.write_text(json.dumps(res, indent=2), encoding="utf-8"); log(f"nps {json.dumps(res)}")
    stc = ["--tc", "3+0.03"]
    # 1) engine non-regression: quality build vs the engine that produced the N4b evidence, same net (H0 -10, H1 0)
    sprt("engine-quality-vs-v5-B1-stc", Q, [("EvalFile", B1), ("Hash", 128), ("LazyLegal", 0)], V5, [("EvalFile", B1), ("Hash", 128)], stc, 6, 400, -10, 0)
    # 2) LazyLegal on/off, same binary and net (speed shows only under a clock)
    sprt("lazylegal-on-vs-off-B1-stc", Q, [("EvalFile", B1), ("Hash", 128), ("LazyLegal", 1)], Q, [("EvalFile", B1), ("Hash", 128), ("LazyLegal", 0)], stc, 6, 600, 0, 10)
    # 3) N4b seed 2 vs frozen N4 under a clock (seed-1 already has STC)
    sprt("B2-vs-N4-stc", V5, [("EvalFile", B2), ("Hash", 128)], V5, [("EvalFile", N4), ("Hash", 128)], stc, 6, 400, 0, 5)
    # 4) deployment build + N4b vs frozen N4 (the exact artifact that would go on Lichess)
    sprt("deploy-Q-B1-vs-v5-N4-stc", Q, [("EvalFile", B1), ("Hash", 128), ("LazyLegal", 0)], V5, [("EvalFile", N4), ("Hash", 128)], stc, 6, 400, 0, 5)
    log("chain end")


if __name__ == "__main__":
    main()
