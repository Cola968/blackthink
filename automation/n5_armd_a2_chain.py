#!/usr/bin/env python3
"""Owner's N5 candidate rules (2026-12-12): main candidate ArmD-A2-H256 = BT-A2 hidden 256 bucket_scheme 1, fine-tuned from B1's checkpoint.pt (lr 1e-4) on Arm D packB
(371,195 rows, B1@40k labels). WDL is NOT transferred blindly: if wdl-15 won the 3+0.03 time test (gate9/decision.json), BOTH lambda 0.15 and lambda 0.0 are trained on Arm D;
otherwise only lambda 0.0. Recipe: same number of gradient steps as the WDL ablation arms (~1.5k at batch 8192 -> 33 epochs of 371k rows), seed 2, QAT, wd 0.1, final-lr ratio 0.1,
export of checkpoint.pt (as B1 / the WDL arms) with the Q3 gate enforced by the exporter. Selection by direct 3+0.03 SPRTs (H0 0 / H1 +6, same binary, only the net differs):
  armD-l15 vs armD-l00 (if both) -> winner W (ties/H0 -> l00); W vs B1; if wdl-15 won: W vs wdl-15 and wdl-15 vs B1.
selection.json records every verdict; the net that goes into N5 is the one that is actually strongest in these tests (B1 stays the fallback). Release steps (search winners,
regression, Lichess blunder acceptance by Codex) come after the selection. ArmD-A3-H256 is optional and NOT part of this chain. Restartable (markers)."""
import json, subprocess, importlib.util, datetime as dt, hashlib, sys, time
from pathlib import Path
here = Path(__file__).resolve().parent; REPO = here.parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
c.G = c.OUT / "gate10"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime.now() + dt.timedelta(hours=14); c.G.mkdir(exist_ok=True)
WORK = c.WORK; PACK = WORK / "n5-label-arms/armD/packB"; INIT = c.OUT / "run-B1/checkpoint.pt"; R = WORK / "n5-experiments/armd-a2"; R.mkdir(parents=True, exist_ok=True)
ENG = WORK / "bt-v5-s/out/bt-v5s-static.exe"; XENG = WORK / "bt-v5-a3/out/bt-v5a3-static.exe"; WDL15 = WORK / "n5-experiments/wdl-ablation/wdl-15.bnn"
PY = c.PY; EPOCHS = 33
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verdict(key):
    f = c.G / f"{key}.done.json"; return json.loads(f.read_text()) if f.exists() else None
def train(name, lam):
    net = R / f"{name}.bnn"
    if net.exists(): return net
    out = R / "runs" / name
    argv = [str(PY), str(REPO / "tools/nnue_train.py"), "--pack", str(PACK), "--out", str(out), "--arch", "2", "--hidden", "256", "--bucket-scheme", "1", "--activation", "screlu", "--qat",
            "--init-checkpoint", str(INIT), "--epochs", str(EPOCHS), "--batch", "8192", "--lr", "1e-4", "--lr-final-ratio", "0.1", "--weight-decay", "0.1", "--seed", "2",
            "--device", "cuda", "--threads", "2", "--save-best", "--owner-approved-gpu", "--wdl-lambda", str(lam)]
    c.log(f"train {name} lambda={lam}: " + " ".join(argv[2:]))
    with (R / f"{name}.train.log").open("a") as f: rc = subprocess.run(argv, stdout=f, stderr=subprocess.STDOUT).returncode
    c.log(f"train {name} rc={rc}")
    if rc: return None
    r = subprocess.run([str(PY), str(REPO / "tools/nnue_export.py"), "--run", str(out), "--pack", str(PACK), "--out", str(net), "--report", str(R / f"{name}-export.json"),
                        "--engine", str(XENG), "--checkpoint", "checkpoint.pt"], capture_output=True, text=True)
    (R / f"{name}.export.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    c.log(f"export {name} rc={r.returncode} sha={sha(net)[:12] if net.exists() else 'REJECTED/none'}")
    return net if r.returncode == 0 and net.exists() else None
def duel(key, a, b):
    c.sprt(key, ENG, [("EvalFile", a), ("Hash", 128)], ENG, [("EvalFile", b), ("Hash", 128)], ["--tc", "3+0.03"], 3, 600, 0, 6)
    return verdict(key)
if __name__ == "__main__":
    dec = c.G.parent / "gate9/decision.json"
    while not dec.exists(): time.sleep(30)
    d = json.loads(dec.read_text()); lam15 = d.get("wdl_lambda") == 0.15
    c.log(f"gate9 decision: wdl_lambda={d.get('wdl_lambda')} -> training {'l00 and l15' if lam15 else 'l00 only'} on Arm D")
    nets = {"armD-l00": train("armD-l00", 0.0)}
    if lam15: nets["armD-l15"] = train("armD-l15", 0.15)
    nets = {k: v for k, v in nets.items() if v}
    sel = {"gate9_decision": d, "trained": {k: {"sha256": sha(v), "path": str(v)} for k, v in nets.items()}, "tests": {}}
    if not nets: c.log("no exportable ArmD net (training/Q3 gate failed): B1 stays"); sel["selected"] = "B1"; (c.G / "selection.json").write_text(json.dumps(sel, indent=1)); sys.exit(0)
    W = "armD-l00"
    if "armD-l15" in nets and "armD-l00" in nets:
        v = duel("armD-l15-vs-armD-l00", nets["armD-l15"], nets["armD-l00"]); sel["tests"]["l15_vs_l00"] = v
        if v and "H1 accepted" in (v.get("verdict") or ""): W = "armD-l15"
    elif "armD-l00" not in nets: W = next(iter(nets))
    sel["winner_of_armD_variants"] = W
    sel["tests"]["W_vs_B1"] = duel(f"{W}-vs-B1", nets[W], c.B1)
    if lam15 and WDL15.exists():
        sel["tests"]["W_vs_wdl15"] = duel(f"{W}-vs-wdl15", nets[W], WDL15)
        sel["tests"]["wdl15_vs_B1"] = duel("wdl15-vs-B1", WDL15, c.B1)
    sel["selected"] = "PENDING_REVIEW"; sel["note"] = "decision by the owner's rule: only the net that is actually strongest in these tests; B1 fallback; read verdict/last lines above"
    (c.G / "selection.json").write_text(json.dumps(sel, indent=1)); c.log("selection written: PENDING_REVIEW")
