#!/usr/bin/env python3
"""Restart-safe driver of the PCR experiment (docs/V0.5/PCR-PLAN.md, docs/V0.5/STRENGTH-PLAN.md). Every stage writes a marker
<ROOT>/state/<stage>.done after it succeeded and is skipped on a rerun; interrupted stages resume (datagen and SPRT are restart-safe).
Wall time of every stage is appended to <ROOT>/log/stages.jsonl.

  pcr_pipeline.py --group gen:B0 gen:P3 vref eval:B0 eval:P3 ...      stages in the given order (stage = <kind>:<arm> or a global name)
Kinds: gen (pilot + full generation to the nominal budget), build (export, pack, QC, float reference, QAT training, net export with Q3 v2),
       eval (V_ref MSE, SPRT vs seeq at 3+0.03 and 10+0.1; P-arms also vs B0 at 3+0.03), vref (build V_ref), report (summary markdown).
Nothing here changes a decision rule: those are fixed in the plans.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("PCR_ROOT", "/home/user/nnue-data/pcr")).expanduser().resolve()
PY = os.environ.get("PCR_PY", "/home/user/venv-nnue/bin/python")
BIN = Path(os.environ.get("PCR_BIN", "/home/user/nnue-data/bins/blackthink-datagen-c0bc11a")).expanduser().resolve()
SEEQ = Path(os.environ.get("PCR_SEEQ", "/home/user/nnue-data/bins/blackthink-seeq")).expanduser().resolve()
LOGS = REPO / "docs/test-logs/v0.5/pcr"
SMOKE = bool(os.environ.get("PCR_SMOKE"))  # tiny parameters to test the plumbing; never used for results
BUDGET_NODES = 2.0e7 if SMOKE else 1.40e9
PILOT_GAMES = 12 if SMOKE else 200
ARMS = {  # nodes on sampled plies, node cap of the other plies, generation seed (docs/V0.5/PCR-PLAN.md)
    "B0": dict(nodes=2000, fast=None, seed=7000001),
    "P1": dict(nodes=2000, fast=200, seed=7100001),
    "P2": dict(nodes=2000, fast=500, seed=7200001),
    "P3": dict(nodes=4000, fast=400, seed=7300001),
}
VREF_SEED, VREF_GAMES, VREF_NODES = 5150001, (12 if SMOKE else 1000), (500 if SMOKE else 8000)
TRAIN = ["--hidden", "128", "--batch", "1024", "--lr", "0.001", "--wdl-lambda", "0", "--seed", "1"]
OPEN = [REPO / "tools/openings/balanced_8ply.txt", REPO / "tools/openings/balanced_8ply_confirm.txt"]


def log(msg):
    print(time.strftime("%H:%M:%S ") + msg, flush=True)


def run(cmd, out=None, **kw):
    cmd = [str(c) for c in cmd]
    log("$ " + " ".join(cmd))
    f = open(out, "a") if out else None
    rc = subprocess.call(cmd, stdout=f or None, stderr=subprocess.STDOUT if f else None, cwd=REPO, **kw)
    if f:
        f.close()
    if rc:
        raise SystemExit(f"command failed ({rc}): {' '.join(cmd)}")


def source_commit():
    """Full sha of the commit the generation binary was built from (not HEAD: HEAD moves while the pipeline runs and would change the
    configuration hash of a resumed run)."""
    return subprocess.check_output(["git", "rev-parse", "c0bc11a^{commit}"], cwd=REPO, text=True).strip()


def stage(name, fn):
    marker = ROOT / "state" / f"{name.replace(':', '_')}.done"
    if marker.exists():
        log(f"{name}: done, skipped")
        return
    t0 = time.time()
    log(f"{name}: start")
    fn()
    dt = time.time() - t0
    marker.write_text(json.dumps({"seconds": dt, "finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
    with open(ROOT / "log" / "stages.jsonl", "a") as f:
        f.write(json.dumps({"stage": name, "seconds": round(dt, 1), "finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
    log(f"{name}: finished in {dt:.0f} s")


def datagen(arm_dir, spec, games, seed):
    cmd = [PY, "tools/nnue_datagen.py", "--engine", BIN, "--source-commit", source_commit(), "--out", arm_dir, "--games", games,
           "--workers", 4, "--seed", seed, "--nodes", spec["nodes"]]
    if spec["fast"]:
        cmd += ["--fast-nodes", spec["fast"]]
    run(cmd)


def gen(arm):
    spec, d = ARMS[arm], ROOT / "data" / arm
    games_file = ROOT / "state" / f"{arm}.games"
    if not games_file.exists():
        datagen(d, spec, PILOT_GAMES, spec["seed"])
        b = json.loads(subprocess.check_output([PY, "tools/pcr_budget.py", d, "--budget-nodes", str(BUDGET_NODES)], cwd=REPO, text=True))
        games_file.write_text(str(b["games_for_budget"]))
        log(f"{arm}: pilot nominal nodes/game {b['nodes_per_game']:.0f} -> {b['games_for_budget']} games for the budget")
    datagen(d, spec, int(games_file.read_text()), spec["seed"])
    b = json.loads(subprocess.check_output([PY, "tools/pcr_budget.py", d], cwd=REPO, text=True))
    (LOGS / f"gen_{arm}.json").write_text(json.dumps(b, indent=1, sort_keys=True))


def build(arm):
    d, p = ROOT / "data", ROOT / "runs"
    ex = ROOT / "openings_exclude.txt"
    if not ex.exists():
        ex.write_text("".join(open(o).read().rstrip("\n") + "\n" for o in OPEN))
    run([PY, "tools/nnue_data.py", "export", "--source", d / arm, "--out", d / f"{arm}-set", "--shards", 8, "--validation-percent", 10,
         "--exclude-openings", ex])
    run([PY, "tools/nnue_pack.py", "pack", "--dataset", d / f"{arm}-set", "--out", d / f"{arm}-pack"])
    run([PY, "tools/nnue_dataqc.py", "--pack", d / f"{arm}-pack", "--out", LOGS / f"dataqc_{arm}", "--repo", "."])
    pack = d / f"{arm}-pack"
    (ROOT / "nets").mkdir(exist_ok=True)
    # plain-float reference (Q3-DMG) and the QAT net of the frozen recipe
    run([PY, "tools/nnue_train.py", "--pack", pack, "--out", p / f"{arm}-float"] + TRAIN + ["--epochs", 25, "--save-best"], out=LOGS / f"train_{arm}-float.log")
    run([PY, "tools/nnue_export.py", "--run", p / f"{arm}-float", "--checkpoint", "best.pt", "--pack", pack, "--out", ROOT / "nets" / f"{arm}-float.bnn",
         "--report", LOGS / f"export_{arm}-float.json", "--engine", BIN])
    ref = json.loads((LOGS / f"export_{arm}-float.json").read_text())["plain_float_val_score_mse"]
    run([PY, "tools/nnue_train.py", "--pack", pack, "--out", p / f"{arm}-qat"] + TRAIN + ["--epochs", 60, "--weight-decay", 0.1, "--qat", "--save-best"],
        out=LOGS / f"train_{arm}-qat.log")
    run([PY, "tools/nnue_export.py", "--run", p / f"{arm}-qat", "--checkpoint", "best.pt", "--pack", pack, "--out", ROOT / "nets" / f"{arm}.bnn",
         "--report", LOGS / f"export_{arm}.json", "--engine", BIN, "--float-reference-mse", f"{ref:.6f}"])


def ci_upper(logfile):
    """Upper 95 % bound of the final 'Elo x [lo, hi]' line of an sprt.py log (None if there is none)."""
    import re
    for line in reversed(open(logfile).read().splitlines()):
        m = re.search(r"Elo\s+(-?[\d.]+)\s+\[(-?[\d.]+),\s*(-?[\d.]+)\]", line)
        if line.startswith("final:") and m:
            return float(m.group(3))
    return None


def hbuild(arm):
    """Experiment H1 (docs/V0.5/STRENGTH-PLAN.md section 4): residual net on the data of `arm`; same recipe, one flag more."""
    pack, p = ROOT / "data" / f"{arm}-pack", ROOT / "runs"
    run([PY, "tools/nnue_train.py", "--pack", pack, "--out", p / f"{arm}-hfloat"] + TRAIN + ["--epochs", 25, "--save-best", "--residual", "--threads", 1],
        out=LOGS / f"train_{arm}-hfloat.log")
    run([PY, "tools/nnue_export.py", "--run", p / f"{arm}-hfloat", "--checkpoint", "best.pt", "--pack", pack, "--out", ROOT / "nets" / f"{arm}-hfloat.bnn",
         "--report", LOGS / f"export_{arm}-hfloat.json", "--engine", BIN])
    ref = json.loads((LOGS / f"export_{arm}-hfloat.json").read_text())["plain_float_val_score_mse"]
    run([PY, "tools/nnue_train.py", "--pack", pack, "--out", p / f"{arm}-hqat"] + TRAIN + ["--epochs", 60, "--weight-decay", 0.1, "--qat", "--save-best",
         "--residual", "--threads", 1], out=LOGS / f"train_{arm}-hqat.log")
    run([PY, "tools/nnue_export.py", "--run", p / f"{arm}-hqat", "--checkpoint", "best.pt", "--pack", pack, "--out", ROOT / "nets" / f"{arm}-H1.bnn",
         "--report", LOGS / f"export_{arm}-H1.json", "--engine", BIN, "--float-reference-mse", f"{ref:.6f}"])


def heval(arm):
    net = ROOT / "nets" / f"{arm}-H1.bnn"
    run([PY, "tools/pcr_vref.py", "eval", "--vref", ROOT / "vref.jsonl", "--engine", BIN, "--net", f"{net}@hybrid", "--out", LOGS / f"vref_{arm}-H1.json"])
    sprt(f"{arm}-H1_vs_seeq_3p0.03", [f"EvalFile={net}", "EvalMode=hybrid"], SEEQ, [], "3+0.03")
    sprt(f"{arm}-H1_vs_{arm}_3p0.03", [f"EvalFile={net}", "EvalMode=hybrid"], BIN, [f"EvalFile={ROOT / 'nets' / (arm + '.bnn')}"], "3+0.03")
    # the slow time control only for a net that is not clearly worse at 3+0.03 (upper 95 % bound above -15 Elo vs seeq); rule fixed beforehand
    upper = ci_upper(LOGS / f"{arm}-H1_vs_seeq_3p0.03.txt")
    if upper is not None and upper > -15:
        sprt(f"{arm}-H1_vs_seeq_10p0.1", [f"EvalFile={net}", "EvalMode=hybrid"], SEEQ, [], "10+0.1")
    else:
        log(f"{arm}-H1: 10+0.1 skipped (3+0.03 upper bound {upper})")


def train_arm(name, pack, residual=False):
    """Frozen recipe (STRENGTH-PLAN.md): plain-float reference run, then the QAT run; Q3 v2 export of both. residual = experiment H variant."""
    p, extra = ROOT / "runs", (["--residual"] if residual else [])
    tag = "-H1" if residual else ""
    run([PY, "tools/nnue_train.py", "--pack", pack, "--out", p / f"{name}{tag}-float"] + TRAIN + ["--epochs", 25, "--save-best", "--threads", 4] + extra,
        out=LOGS / f"train_{name}{tag}-float.log")
    run([PY, "tools/nnue_export.py", "--run", p / f"{name}{tag}-float", "--checkpoint", "best.pt", "--pack", pack, "--out", ROOT / "nets" / f"{name}{tag}-float.bnn",
         "--report", LOGS / f"export_{name}{tag}-float.json", "--engine", BIN])
    ref = json.loads((LOGS / f"export_{name}{tag}-float.json").read_text())["plain_float_val_score_mse"]
    run([PY, "tools/nnue_train.py", "--pack", pack, "--out", p / f"{name}{tag}-qat"] + TRAIN + ["--epochs", 60, "--weight-decay", 0.1, "--qat", "--save-best",
         "--threads", 4] + extra, out=LOGS / f"train_{name}{tag}-qat.log")
    run([PY, "tools/nnue_export.py", "--run", p / f"{name}{tag}-qat", "--checkpoint", "best.pt", "--pack", pack, "--out", ROOT / "nets" / f"{name}{tag}.bnn",
         "--report", LOGS / f"export_{name}{tag}.json", "--engine", BIN, "--float-reference-mse", f"{ref:.6f}"])


def dbuild(label):
    """Experiment D: the same"H112 k rows (first 4,900 B0 games) with own 2,000-node labels or teacher labels of `label` nodes."""
    d = ROOT / "D"
    pack = ROOT / "data" / f"D{label}-pack"
    if label == "2000":
        run([PY, "tools/nnue_pack.py", "pack", "--dataset", d / "set", "--out", pack])
    else:
        run([PY, "tools/nnue_rescore_par.py", "--source", d / "set", "--out", d / f"rescored-{label}", "--teacher", BIN, "--teacher-source",
             "blackthink-datagen-c0bc11a (source c0bc11a)", "--teacher-license", "own engine (Blackthink), same project", "--nodes", label, "--workers", 4],
            out=LOGS / f"rescore_D{label}.log")
        run([PY, "tools/nnue_pack.py", "pack", "--dataset", d / "set", "--teacher", d / f"rescored-{label}", "--out", pack])
    run([PY, "tools/nnue_dataqc.py", "--pack", pack, "--out", LOGS / f"dataqc_D{label}", "--repo", "."])
    train_arm(f"D{label}", pack)


def deval(label):
    name = f"D{label}"
    net = ROOT / "nets" / f"{name}.bnn"
    run([PY, "tools/pcr_vref.py", "eval", "--vref", ROOT / "vref.jsonl", "--engine", BIN, "--net", net, "--out", LOGS / f"vref_{name}.json"])
    sprt(f"{name}_vs_seeq_3p0.03", [f"EvalFile={net}"], SEEQ, [], "3+0.03")
    if label != "2000":
        sprt(f"{name}_vs_D2000_3p0.03", [f"EvalFile={net}"], BIN, [f"EvalFile={ROOT / 'nets' / 'D2000.bnn'}"], "3+0.03")


def vref():
    d = ROOT / "data" / "VREF"
    datagen(d, ARMS["B0"], VREF_GAMES, VREF_SEED)
    run([PY, "tools/pcr_vref.py", "label", "--games", d, "--engine", BIN, "--out", ROOT / "vref.jsonl", "--nodes", VREF_NODES, "--workers", 4],
        out=LOGS / "vref_label.txt")


TC10_CAP = 120  # Amendment 6 (STRENGTH-PLAN): 10+0.1 tests of PCR/H1/D arms are capped at 120 pairs (wall-clock budget); N2 tests are not capped


def sprt(name, cand_opts, base, base_opts, tc, max_pairs=400):
    if tc == "10+0.1" and not name.startswith("N2"):
        max_pairs = min(max_pairs, TC10_CAP)
    if SMOKE:
        tc, max_pairs = "1+0.01", 2
    out = ROOT / "sprt"
    out.mkdir(exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    logf = LOGS / f"{name}.txt"
    if logf.exists() and any(l.startswith("verdict:") for l in open(logf)):
        return
    cmd = [PY, "tools/sprt.py", "--candidate", BIN, "--baseline", base, "--state", LOGS / f"{name}.state.jsonl", "--pgn", LOGS / f"{name}.pgn",
           "--tc", tc, "--concurrency", 3, "--min-pairs", 30, "--openings", "tools/openings/balanced_8ply.txt", "--max-pairs", max_pairs,
           "--elo0", 0, "--elo1", 10]
    for o in cand_opts:
        cmd += ["--cand-opt", o]
    for o in base_opts:
        cmd += ["--base-opt", o]
    with open(logf, "a") as f:
        f.write(f"--- (re)start {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")
    run(cmd, out=logf)


def evaluate(arm):
    net = ROOT / "nets" / f"{arm}.bnn"
    LOGS.mkdir(parents=True, exist_ok=True)
    run([PY, "tools/pcr_vref.py", "eval", "--vref", ROOT / "vref.jsonl", "--engine", BIN, "--net", net, "--out", LOGS / f"vref_{arm}.json"])
    for tc in ("3+0.03", "10+0.1"):
        sprt(f"{arm}_vs_seeq_{tc.replace('+', 'p')}", [f"EvalFile={net}"], SEEQ, [], tc)
    if arm != "B0":
        sprt(f"{arm}_vs_B0_3p0.03", [f"EvalFile={net}"], BIN, [f"EvalFile={ROOT / 'nets' / 'B0.bnn'}"], "3+0.03")


N2_SRC = Path(os.environ.get("N2_NET", "/home/user/n2-artifacts/x/outputs/n2-2026-12-08/n2-v0.5-h128-qat.bnn")).expanduser().resolve()
N2_SHA = "9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22"


def n2rep():
    """Independent playing-strength replication of the external N2 net vs SEEQ on openings disjoint from the
    ones used by the net's author (balanced_8ply.txt vs the confirm set). Same protocol as the PCR arms."""
    import hashlib, shutil
    dst = ROOT / "nets" / "N2.bnn"
    if not dst.exists():
        if hashlib.sha256(N2_SRC.read_bytes()).hexdigest() != N2_SHA:
            raise SystemExit("N2 net hash mismatch")
        shutil.copy(N2_SRC, dst)
    if hashlib.sha256(dst.read_bytes()).hexdigest() != N2_SHA:
        raise SystemExit("N2 net in nets/ has wrong hash")
    for tc in ("3+0.03", "10+0.1", "1+0.01"):
        sprt(f"N2_vs_seeq_{tc.replace('+', 'p')}", [f"EvalFile={dst}"], SEEQ, [], tc)


def validate_stages(stages):
    """Validate requested stages without touching the result or repository directories."""
    global PY
    valid = []
    errors = []
    for stage_name in stages:
        kind, sep, arm = stage_name.partition(":")
        if kind in ("vref", "n2rep") and not sep:
            valid.append((stage_name, kind, ""))
        elif kind in ("dbuild", "deval") and sep and arm in ("2000", "8000", "32000"):
            valid.append((stage_name, kind, arm))
        elif kind in ("gen", "build", "eval", "hbuild", "heval") and sep and arm in ARMS:
            valid.append((stage_name, kind, arm))
        else:
            errors.append(f"unknown stage {stage_name!r}")
    if errors:
        raise ValueError("; ".join(errors))

    py = shutil.which(PY)
    if not py:
        errors.append(f"Python executable not found: {PY}")
    else:
        PY = py
    needs_engine = any(k in ("gen", "build", "eval", "hbuild", "heval", "dbuild", "deval", "vref", "n2rep") for _, k, _ in valid)
    needs_seeq = any(k in ("eval", "heval", "deval", "n2rep") for _, k, _ in valid)
    if needs_engine and not BIN.is_file():
        errors.append(f"engine binary not found: {BIN}")
    if needs_seeq and not SEEQ.is_file():
        errors.append(f"baseline binary not found: {SEEQ}")
    if any(k == "n2rep" for _, k, _ in valid) and not N2_SRC.is_file():
        errors.append(f"N2 network not found: {N2_SRC}")

    tool_sets = {
        "gen": ("nnue_datagen.py", "pcr_budget.py"),
        "build": ("nnue_data.py", "nnue_pack.py", "nnue_dataqc.py", "nnue_train.py", "nnue_export.py"),
        "eval": ("pcr_vref.py", "sprt.py"),
        "hbuild": ("nnue_train.py", "nnue_export.py"),
        "heval": ("pcr_vref.py", "sprt.py"),
        "dbuild": ("nnue_pack.py", "nnue_rescore_par.py", "nnue_dataqc.py", "nnue_train.py", "nnue_export.py"),
        "deval": ("pcr_vref.py", "sprt.py"),
        "vref": ("nnue_datagen.py", "pcr_vref.py"),
        "n2rep": ("sprt.py",),
    }
    required_tools = {name for _, kind, _ in valid for name in tool_sets[kind]}
    for name in sorted(required_tools):
        if not (REPO / "tools" / name).is_file():
            errors.append(f"required tool missing: {REPO / 'tools' / name}")
    needs_openings = any(k in ("build", "eval", "heval", "deval", "n2rep", "vref") for _, k, _ in valid)
    if needs_openings and not (REPO / "tools/openings/balanced_8ply.txt").is_file():
        errors.append(f"opening file missing: {REPO / 'tools/openings/balanced_8ply.txt'}")
    if any(k == "build" for _, k, _ in valid):
        if not (REPO / "tools/openings/balanced_8ply_confirm.txt").is_file():
            errors.append(f"opening file missing: {REPO / 'tools/openings/balanced_8ply_confirm.txt'}")
    if ROOT.exists() and not ROOT.is_dir():
        errors.append(f"PCR_ROOT exists and is not a directory: {ROOT}")
    if LOGS.exists() and not LOGS.is_dir():
        errors.append(f"PCR log path exists and is not a directory: {LOGS}")
    if errors:
        raise ValueError("preflight failed:\n- " + "\n- ".join(errors))
    return valid


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stages", nargs="+")
    ap.add_argument("--check-only", action="store_true", help="validate stages and required inputs without creating files")
    ap.add_argument("--dry-run", action="store_true", help="show the validated stage plan without running it or creating files")
    a = ap.parse_args()
    try:
        plan = validate_stages(a.stages)
    except ValueError as exc:
        raise SystemExit(str(exc))
    if a.check_only or a.dry_run:
        for stage_name, kind, arm in plan:
            marker = ROOT / "state" / f"{stage_name.replace(':', '_')}.done"
            state = "already complete" if marker.is_file() else "pending"
            log(f"plan: {stage_name} ({state})")
        log(f"preflight passed for {len(plan)} stage(s); no files created")
        return
    for sub in ("state", "log", "data", "runs", "nets"):
        (ROOT / sub).mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    for s in a.stages:
        kind, _, arm = s.partition(":")
        if kind == "vref":
            stage("vref", vref)
        elif kind == "n2rep":
            stage("n2rep", n2rep)
        elif kind in ("dbuild", "deval") and arm in ("2000", "8000", "32000"):
            stage(s, lambda k=kind, ar=arm: {"dbuild": dbuild, "deval": deval}[k](ar))
        elif kind in ("gen", "build", "eval", "hbuild", "heval") and arm in ARMS:
            stage(s, lambda k=kind, ar=arm: {"gen": gen, "build": build, "eval": evaluate, "hbuild": hbuild, "heval": heval}[k](ar))
        else:
            raise SystemExit(f"unknown stage {s}")
    log("pipeline finished")


if __name__ == "__main__":
    main()

