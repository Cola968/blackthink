#!/usr/bin/env python3
"""Archive finished N5 SPRT results into the repo: logs, JSON states, done markers, chain logs (plain), PGNs (zipped), plus candidates.json with the exact option set,
binary sha256, baseline, bounds and verdict of every test. Tests without a done marker are listed as DEFERRED / INCOMPLETE (never as finished).
usage: n5_results_archive.py WORK OUT_DIR"""
import hashlib, json, re, shutil, sys, zipfile
from pathlib import Path
work, out = Path(sys.argv[1]), Path(sys.argv[2]); nb = work / "n4b-night-2026-12-11"
def sha(p):
    p = Path(p); return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
BIN = {"bt-v5s": work / "bt-v5-s/out/bt-v5s-static.exe", "bt-qsee": work / "bt-v5-qsee/out/bt-qsee-static.exe", "bt-smpq": work / "bt-v5-smp/out/bt-smpq-static.exe",
       "bt-q43": work / "bt-v5-q43/out/bt-q43-static.exe", "bt-q43b": work / "bt-v5-q43/out/bt-q43b-static.exe", "bt-v5a (ec6316c baseline)": work / "bt-v5-audit/out/bt-v5a-static.exe",
       "bt-v5a3": work / "bt-v5-a3/out/bt-v5a3-static.exe"}
cand = {"binaries_sha256": {k: sha(v) for k, v in BIN.items()}, "net_B1_sha256": sha(nb / "N4b-B1.bnn"), "tests": []}
ENG = {"SMP2": "bt-smpq", "SMP4": "bt-smpq", "QSeeChecks": "bt-qsee"}
OPTS = {"Futility": "Futility=1", "BadCapt1": "BadCaptOrder=1", "BadCapt2": "BadCaptOrder=2", "HistCont": "HistGravity=1 ContHist=1", "CaptHist": "CaptHist=1", "LmrAdapt": "LmrAdapt=1",
        "LmrHist": "HistGravity=1 LmrHist=1", "LmrCut": "LmrCut=1", "QSeeChecks": "QSeeChecks=1", "SMP2": "Threads=2 (baseline Threads=1)", "SMP4": "Threads=4 (baseline Threads=2)",
        "HistGravity": "HistGravity=1", "IIR": "IIR=1", "SEEPrune": "SEEPrune=1", "Razor": "Razor=1", "ProbCut": "ProbCut=1", "QDelta": "QDelta=1", "NodeTM": "NodeTM=1", "LMP": "LMP=1",
        "CorrHist": "CorrHist=1", "Singular": "Singular=1"}
DEFER = ["ProbCut", "QDelta", "NodeTM", "LMP", "CorrHist", "Singular"]
for gate in ("gate6", "gate7", "gate8"):
    d = nb / gate; dst = out / gate; dst.mkdir(parents=True, exist_ok=True)
    for f in sorted(d.iterdir()):
        if f.suffix in (".log", ".jsonl", ".json"): shutil.copy2(f, dst / f.name)
    with zipfile.ZipFile(dst / "pgn.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(d.glob("*.pgn")): z.write(f, f.name)
    for dj in sorted(d.glob("*.done.json")):
        j = json.loads(dj.read_text()); key = dj.name.replace(".done.json", "")
        name = re.sub(r"^opt-|-stc$", "", key) if gate == "gate6" else key
        t = {"gate": gate, "test": name, "options": OPTS.get(name), "engine": ENG.get(name, "bt-v5s") if gate == "gate6" else None, "verdict": j.get("verdict"), "last_progress_line": j.get("last"),
             "preliminary": j.get("preliminary"), "status": "FINISHED" if j.get("verdict") else "INCOMPLETE"}
        if gate == "gate6": t.update(tc="3+0.03", elo0=0, elo1=15 if name in ("Futility", "SMP2", "SMP4") else 6, baseline="same binary, options off (B1 net, Hash 128)")
        cand["tests"].append(t)
for name in DEFER:
    cand["tests"].append({"gate": "gate6", "test": name, "options": OPTS[name], "status": "DEFERRED", "reason": "owner decision 2026-12-12: no further isolated search SPRTs for N5, moved to N6" +
                          ("; started and aborted by the controlled stop after 20 pairs (LLR -0.11), partial state kept" if name == "ProbCut" else "; never started")})
(out / "candidates.json").write_text(json.dumps(cand, indent=1, ensure_ascii=False))
cal = work / "calibration-v12-strong/run1"; (out / "calibration").mkdir(exist_ok=True)
for n in ("strong-report.json", "plan.json", "campaign.log"): shutil.copy2(cal / n, out / "calibration" / n)
print(len(cand["tests"]), "tests archived;", sum(1 for t in cand["tests"] if t["status"] == "FINISHED"), "finished")
