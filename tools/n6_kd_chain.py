#!/usr/bin/env python3
"""Single chain for the king-deflection candidate: PGO build -> speed A/B vs RC1 -> judged 504 dev gate (candidate with GuardQSEEKingDeflection=1)
-> judged 515 holdout for candidate and RC1 -> automatic non-regression SPRT only if the pre-registered quality criteria hold.
Criteria (pre-registered): candidate gross <= RC1 gross at 25k and 12 ms on 504 AND on 515, and no more new errors than rescued at 25k on either suite."""
import csv, json, math, subprocess as sp, sys, time, queue, threading
from pathlib import Path
W = Path(r"C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work")
P = W / "n51-night-2026-12-12/n6pilot"; OUT = P / "kd"; PY = str(W / "pytorch-v05-cu132/Scripts/python.exe")
RC1 = P / "rc-package1/package/blackthink.exe"; NET = P / "runs/h512-scratch-25m.bnn"; N51 = W / "blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13/C_R2-calibrated.bnn"
JUDGE = json.load(open(P / "rc-quality/config.json"))["judge"]; SUITE = W / "bt-n6/tests/data/n5-recovery-504.csv"
KD = OUT / "kdbuild/kd/kd.exe"; log = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)

def run(*cmd, **kw):
    log("RUN", " ".join(str(c) for c in cmd)[:200]); r = sp.run([str(c) for c in cmd], creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS, **kw)
    if r.returncode: raise SystemExit(f"FAILED rc={r.returncode}: {cmd[:3]}")

def uci_depth(exe, fen, depth, opts):
    p = sp.Popen([str(exe)], stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL, text=True, bufsize=1)
    q = queue.Queue(); threading.Thread(target=lambda: [q.put(l) for l in p.stdout] + [q.put(None)], daemon=True).start()
    cmds = ["uci", f"setoption name EvalFile value {NET}", "setoption name Hash value 128"] + [f"setoption name {o}" for o in opts] + ["isready", f"position fen {fen}"]
    p.stdin.write("\n".join(cmds) + "\n"); p.stdin.flush(); t0 = time.perf_counter(); p.stdin.write(f"go depth {depth}\n"); p.stdin.flush(); nodes = 0
    while True:
        l = q.get()
        if l is None: break
        if l.startswith("info depth") and " nodes " in l: t = l.split(); nodes = int(t[t.index("nodes") + 1])
        if l.startswith("bestmove"): break
    dt = time.perf_counter() - t0; p.stdin.write("quit\n"); p.stdin.flush(); p.wait(5); return nodes, dt

def speed():
    fens = [r["fen"] for r in csv.DictReader(open(SUITE, encoding="utf-8"))][::21][:24]
    arms = {"RC1": (RC1, []), "KD_off": (KD, []), "KD_on": (KD, ["GuardQSEEKingDeflection value 1"])}
    tot = {k: [0, 0.0] for k in arms}; reps = []
    for rep in range(3):
        for k, (exe, o) in arms.items():
            n = t = 0
            for f in fens: a, b = uci_depth(exe, f, 13, o); n += a; t += b
            tot[k][0] += n; tot[k][1] += t; reps.append((rep, k, n, round(t, 2)))
    res = {k: {"nodes": v[0], "seconds": round(v[1], 2)} for k, v in tot.items()}
    for k in ("KD_off", "KD_on"): res[k]["nodes_vs_RC1"] = round(res[k]["nodes"] / res["RC1"]["nodes"], 4); res[k]["time_vs_RC1"] = round(res[k]["seconds"] / res["RC1"]["seconds"], 4)
    res["note"] = "depth 13, 24 dev positions x 3 interleaved reps, H512; time-to-depth (trees differ when the guard is on, so NPS is not the metric)"
    json.dump({"summary": res, "reps": reps}, open(OUT / "speed.json", "w"), indent=1); log("SPEED", json.dumps(res))

def gate(stage, exe_tag, exe, opts, cand_net_key="A0"):
    d = OUT / f"gate-{exe_tag}"; d.mkdir(exist_ok=True)
    cfg = {"exe": str(exe), "judge": JUDGE, "nets": {"A": str(N51), "A0": str(NET)}, "options": opts}
    json.dump(cfg, open(d / "config.json", "w"), indent=1)
    out = d / f"{stage}.json"
    if out.exists(): return out
    a = [PY, "-u", W / "bt-kd/tools/n6_quality_gate_kd.py", "--stage", stage, "--candidate", cand_net_key, "--config", d / "config.json", "--out", out, "--exclusive-cpu-confirmed"]
    if stage == "holdout": a += ["--dev-report", d / "dev.json"]
    run(*a, stdout=open(d / f"{stage}.log", "w"), stderr=open(d / f"{stage}.err", "w")); return out

def cmp(old, new, bud, k="A0"):
    g = lambda r: bool(r[k]["gross"]); o = {r["fen"]: r for r in old["results"][bud]["rows"]}; n = {r["fen"]: r for r in new["results"][bud]["rows"]}
    res = sum(g(o[f]) and not g(n[f]) for f in n); reg = sum((not g(o[f])) and g(n[f]) for f in n); m = res + reg
    p = min(1, 2 * sum(math.comb(m, i) for i in range(min(res, reg) + 1)) / 2 ** m) if m else 1
    return {"rc1_gross": sum(g(r) for r in o.values()), "kd_gross": sum(g(r) for r in n.values()), "rescued": res, "new": reg, "p": round(p, 4), "changed_moves": sum(o[f][k]["move"] != n[f][k]["move"] for f in n),
            "mean_loss_rc1": round(sum(r[k]["loss_cp"] for r in o.values()) / len(o), 2), "mean_loss_kd": round(sum(r[k]["loss_cp"] for r in n.values()) / len(n), 2)}

def main():
    OUT.mkdir(exist_ok=True)
    if not KD.exists(): run(PY, W / "bt-rc/tools/n6_pgo_build_release.py", "--src-root", W / "bt-kd", "--out", OUT / "kdbuild", "--name", "kd", "--train-net", W / "n5-experiments/wdl-ablation/wdl-15.bnn", "--cpu-released-confirmed")
    log("KD exe sha", __import__("hashlib").sha256(KD.read_bytes()).hexdigest())
    if not (OUT / "speed.json").exists(): speed()
    kd_dev = gate("dev", "kd", KD, {"GuardQSEEKingDeflection": 1})
    rc_dev = P / "rc-quality/dev-504-A-A0-rc1.json"
    (OUT / "gate-rc1").mkdir(exist_ok=True)
    if not (OUT / "gate-rc1/dev.json").exists(): __import__("shutil").copy(rc_dev, OUT / "gate-rc1/dev.json")
    (OUT / "gate-kd/dev.json").exists()
    summary = {"dev504": {b: cmp(json.load(open(rc_dev)), json.load(open(kd_dev)), b) for b in ("25k", "12ms")}}
    json.dump(summary, open(OUT / "summary.json", "w"), indent=1); log("DEV", json.dumps(summary["dev504"]))
    hk = gate("holdout", "kd", KD, {"GuardQSEEKingDeflection": 1}); hr = gate("holdout", "rc1", RC1, {})
    summary["holdout515"] = {b: cmp(json.load(open(hr)), json.load(open(hk)), b) for b in ("25k", "12ms")}
    json.dump(summary, open(OUT / "summary.json", "w"), indent=1); log("HOLDOUT", json.dumps(summary["holdout515"]))
    ok = all(v["kd_gross"] <= v["rc1_gross"] for s in ("dev504", "holdout515") for v in summary[s].values()) and all(summary[s]["25k"]["new"] <= summary[s]["25k"]["rescued"] for s in ("dev504", "holdout515"))
    summary["criteria_met"] = ok; json.dump(summary, open(OUT / "summary.json", "w"), indent=1); log("CRITERIA", ok)
    if not ok: log("DONE no-sprt (criteria not met)"); return
    run(PY, "-u", W / "bt-rc/tools/sprt.py", "--candidate", KD, "--baseline", RC1, "--cand-opt", f"EvalFile={NET}", "--base-opt", f"EvalFile={NET}", "--cand-opt", "GuardQSEEKingDeflection=1",
        "--cand-opt", "Move Overhead=0", "--base-opt", "Move Overhead=0", "--tc", "3+0.03", "--concurrency", "3", "--max-pairs", "400", "--elo0", "-5", "--elo1", "0", "--alpha", "0.05", "--beta", "0.05",
        "--pgn", OUT / "sprt.pgn", "--state", OUT / "sprt-state.jsonl", stdout=open(OUT / "sprt.txt", "w"), stderr=open(OUT / "sprt.err", "w"))
    log("DONE sprt")

main()
