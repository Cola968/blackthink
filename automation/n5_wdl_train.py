#!/usr/bin/env python3
"""N5 WDL ablation (planner tools/n5_wdl_ablation_plan.py, commit aa980bc): three arms lambda 0 / 0.15 / 0.25 on the same own teacher-label pack B,
same B1 final checkpoint as init, same B1 reference config (batch 8192, wd 0.1, final-LR ratio 0.1, QAT, material buckets), 6 epochs, lr 1e-4, seed 2.
Serial GPU jobs; each arm exported with the A2-compatible engine. Waits for the A3 control run (GPU) first. Restartable."""
import json, subprocess, sys, time, hashlib
from pathlib import Path
HERE = Path(__file__).resolve(); REPO = HERE.parents[1]; WORK = HERE.parents[2]
NIGHT = WORK / "n4b-night-2026-12-11"; PY = WORK / "pytorch-v05-cu132/Scripts/python.exe"
ROOT = WORK / "n5-experiments/wdl-ablation"; ENGINE = WORK / "bt-v5-a3/out/bt-v5a3-static.exe"
A3LOG = WORK / "n5-experiments/a3-h256-d2clean/chain.log"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def log(m):
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "chain.log").open("a", encoding="utf-8") as f: f.write(time.strftime("%H:%M:%S ") + m + "\n")


if __name__ == "__main__":
    while not (A3LOG.exists() and "export rc=" in A3LOG.read_text()): time.sleep(30)
    pack = NIGHT / "packB"; init = NIGHT / "run-B1/checkpoint.pt"
    import numpy as np
    cov = {}
    for split in ("train", "validation"):
        c = [0, 0, 0, 0]
        for f in sorted(pack.glob(f"{split}-*.btd")):
            w = np.fromfile(f, dtype=np.uint8).reshape(-1, 32)[:, 26]
            for i, v in enumerate((0, 1, 2, 255)): c[i] += int((w == v).sum())
        cov[split] = {"rows": sum(c), "wdl_loss_draw_win_unknown": c}
    ROOT.mkdir(parents=True, exist_ok=True)
    audit = ROOT / "wdl-coverage-audit.json"
    if not audit.exists():
        audit.write_text(json.dumps({"pack_manifest_sha256": sha(pack / "manifest.json"), "splits": cov,
                                     "source": "pack-level count of BTDATA1 byte 26 (stand-in for the raw-source audit; no raw-game mapping)"}, indent=1))
    plan = ROOT / "plan.json"; out_root = ROOT / "runs"
    if not plan.exists():
        r = subprocess.run([str(PY), str(REPO / "tools/n5_wdl_ablation_plan.py"), "--pack", str(pack), "--audit", str(audit), "--init", str(init),
                            "--init-sha", sha(init), "--reference-config", str(NIGHT / "run-B1/config.json"), "--trainer", str(REPO / "tools/nnue_train.py"),
                            "--python", str(PY), "--output-root", str(out_root), "--out", str(plan)], capture_output=True, text=True)
        log(f"plan rc={r.returncode} {r.stderr.strip()[-300:]}")
        if r.returncode: sys.exit(1)
    P = json.loads(plan.read_text())
    for arm in P["arms"]:
        name = arm["name"]; net = ROOT / f"{name}.bnn"
        if net.exists(): continue
        argv = arm["argv"] if "--save-best" in arm["argv"] else arm["argv"] + ["--save-best"]
        log(f"train {name}")
        with (ROOT / f"{name}.train.log").open("a") as f: rc = subprocess.run(argv, stdout=f, stderr=subprocess.STDOUT).returncode
        log(f"train {name} rc={rc}")
        if rc: continue
        r = subprocess.run([str(PY), str(REPO / "tools/nnue_export.py"), "--run", arm["out"], "--pack", str(pack), "--out", str(net),
                            "--report", str(ROOT / f"{name}-export.json"), "--engine", str(ENGINE), "--checkpoint", "checkpoint.pt"],
                           capture_output=True, text=True)
        (ROOT / f"{name}.export.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        log(f"export {name} rc={r.returncode} sha={sha(net)[:12] if net.exists() else None}")
    log("wdl arms done")
