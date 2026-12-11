#!/usr/bin/env python3
"""P1 equal-compute label-budget experiment (own data and own teachers only).

Question: at the same total teacher compute (~16 G nodes), is it better to label MORE positions shallower or FEWER positions deeper, and does the
better teacher (N4b-B1 instead of N4) matter? Nested position subsets (by position-id hash) of the N4b source set S, game-level hold-out for the
evaluation set (game_index % 20 == 0 never trains):
  A  ~104k positions, N4 teacher @160k nodes        (16.6 G)
  B  ~415k positions, N4 teacher @ 40k nodes        (16.6 G; labels already exist from the N4b relabelling)
  C  all train-pool positions, N4 teacher @ 10k     (15.8 G)
  D  same 415k positions as B, B1 teacher @ 40k     (16.6 G)   -> 'better teacher'
All arms: warm start from N4 best.pt, the N4b/B1 recipe (batch 8192, lr 3e-4, final ratio 0.1, wd 0.1, wdl-lambda 0, QAT, seed 1) with the
number of epochs scaled so every arm sees the same number of training samples. Packs go through the same D1-D6/N3 gates as pack B.
Evaluation (no Elo claims from this stage): static-eval fidelity of each exported net to the independent deep labels (20k hold-out positions,
N4@160k and B1@160k): MSE in win-probability space, mean |dcp| (clipped), sign flips. SPRTs of promising arms follow separately.
Order of work: label (12 workers) -> pack+QC -> train (GPU) -> export -> evaluate. Restartable via stage markers. Waits for the fixed-node
chain (gate7 'end chain2') so it never competes with time-based or fixed-node tests; creates PAUSE_SEARCH for the search chain and removes it at the end."""
import hashlib, importlib.util, json, math, os, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve(); WORK = HERE.parents[2]; REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
spec = importlib.util.spec_from_file_location("runner", HERE.parent / "n4b_night_runner.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
from n4_teacher_pilot import _label_chunk
ROOT = WORK / "n5-label-arms"; NB = WORK / "n4b-night-2026-12-11"; EXP = WORK / "n5-experiments"
B1_NET = NB / "N4b-B1.bnn"; N4_NET = m.N4_NET; ENGINE = WORK / "bt-v5-s/out/bt-v5s-static.exe"; EXPORT_ENGINE = m.ENGINE
WORKERS, HASH = 12, 16; CHUNK = 50_000; DV_N = 20_000
ARMS = {"A": dict(frac=104_000, nodes=160_000, net=N4_NET), "B": dict(frac=415_000, nodes=40_000, net=N4_NET),
        "C": dict(frac=None, nodes=10_000, net=N4_NET), "D": dict(frac=415_000, nodes=40_000, net=B1_NET)}


def log(msg):
    ROOT.mkdir(exist_ok=True)
    line = f"{time.strftime('%H:%M:%S')} {msg}"; print(line, flush=True)
    with (ROOT / "chain.log").open("a", encoding="utf-8") as f: f.write(line + "\n")


def marker(name): return ROOT / f"stage-{name}.done"


def hrank(pid): return int.from_bytes(hashlib.sha256(("n5-arms:" + pid).encode()).digest()[:8], "big")


def load_pool():
    rows = {}
    for p in sorted((NB / "S").glob("s-*.jsonl")):
        for line in p.open(encoding="utf-8"):
            r = json.loads(line); rows[r["position_id"]] = r
    old = {}
    for p in sorted((NB / "L").glob("s-*.jsonl")):
        for line in p.open(encoding="utf-8"):
            t = json.loads(line); old[t["position_id"]] = t
    dv = [r for r in rows.values() if r["game_index"] % 20 == 0 and r["mate"] is None]
    train = [r for r in rows.values() if r["game_index"] % 20 != 0 and r["position_id"] in old]
    dv.sort(key=lambda r: hrank(r["position_id"])); train.sort(key=lambda r: hrank(r["position_id"]))
    return train, dv[:DV_N], old


def label_rows(rows, net, nodes, pool, desc):
    step = max(1, len(rows) // (WORKERS * 4)); jobs = [(str(ENGINE), str(net), nodes, HASH, rows[i:i + step]) for i in range(0, len(rows), step)]
    t0 = time.monotonic(); out = []
    for part in pool.map(_label_chunk, jobs): out += part
    log(f"labelled {len(out)} rows {desc} in {time.monotonic() - t0:.0f}s ({len(out) / max(1, time.monotonic() - t0):.0f} pos/s)")
    return out


def stage_labels():
    if marker("labels").exists(): return
    train, dv, old = load_pool(); log(f"pool: train {len(train)} dv {len(dv)}")
    ROOT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(WORKERS) as pool:
        # deep-validation labels first (cheap, two teachers)
        for tag, net in (("N4", N4_NET), ("B1", B1_NET)):
            f = ROOT / f"dv-{tag}-160k.jsonl"
            if not f.exists():
                labs = label_rows(dv, net, 160_000, pool, f"dv {tag}@160k"); f.write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in labs), encoding="utf-8")
        (ROOT / "dv.jsonl").write_text("".join(json.dumps({"position_id": r["position_id"], "fen": r["fen"]}) + "\n" for r in dv), encoding="utf-8")
        for arm, cfg in ARMS.items():
            d = ROOT / f"arm{arm}"; (d / "S").mkdir(parents=True, exist_ok=True); (d / "L").mkdir(exist_ok=True); (d / "R").mkdir(exist_ok=True)
            sub = train if cfg["frac"] is None else train[:cfg["frac"]]
            for k in range(0, len(sub), CHUNK):
                name = f"s-{k // CHUNK:04d}.jsonl"; chunk = sub[k:k + CHUNK]
                if not (d / "S" / name).exists(): (d / "S" / name).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in chunk), encoding="utf-8")
                tgt = d / "L" / name
                if tgt.exists(): continue
                if arm == "B": labs = [old[r["position_id"]] for r in chunk]  # existing N4@40k labels of the N4b relabelling run
                else: labs = label_rows(chunk, cfg["net"], cfg["nodes"], pool, f"arm {arm} {name}")
                tmp = Path(str(tgt) + ".tmp"); tmp.write_text("".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in labs), encoding="utf-8"); os.replace(tmp, tgt)
    marker("labels").write_text("ok")


def stage_packs():
    for arm in ARMS:
        if marker(f"pack-{arm}").exists(): continue
        d = ROOT / f"arm{arm}"; m.OUT = d; m.LOG = d / "runner.log"
        m.stage_pack(); m.stage_qc()
        marker(f"pack-{arm}").write_text("ok"); log(f"pack+QC arm {arm} done")


def stage_train():
    sizes = {arm: json.loads((ROOT / f"arm{arm}/packB/manifest.json").read_text())["rows"]["train"] for arm in ARMS}
    target = 6 * sizes["C"]
    for arm in ARMS:
        if marker(f"train-{arm}").exists(): continue
        run = ROOT / f"arm{arm}/run"; ep = max(6, math.ceil(target / sizes[arm])); net = ROOT / f"arm{arm}/N5l-{arm}.bnn"
        cmd = [str(m.PY), str(REPO / "tools/nnue_train.py"), "--pack", str(ROOT / f"arm{arm}/packB"), "--out", str(run), "--arch", "2", "--hidden", "256", "--bucket-scheme", "1",
               "--activation", "screlu", "--epochs", str(ep), "--batch", "8192", "--lr", "3e-4", "--lr-final-ratio", "0.1", "--weight-decay", "0.1", "--wdl-lambda", "0", "--qat",
               "--save-best", "--seed", "1", "--init-checkpoint", str(m.N4_RUN / "best.pt"), "--device", "cuda", "--owner-approved-gpu", "--threads", "1"]
        m.gpu_idle_wait()
        with (ROOT / f"arm{arm}/train.log").open("a") as f: rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
        log(f"train arm {arm} epochs={ep} rows={sizes[arm]} rc={rc}")
        if rc: continue
        r = subprocess.run([str(m.PY), str(REPO / "tools/nnue_export.py"), "--run", str(run), "--pack", str(ROOT / f"arm{arm}/packB"), "--out", str(net), "--report", str(ROOT / f"arm{arm}/export.json"),
                            "--engine", str(EXPORT_ENGINE), "--checkpoint", "checkpoint.pt"], capture_output=True, text=True)
        (ROOT / f"arm{arm}/export.log").write_text(r.stdout + r.stderr, encoding="utf-8"); log(f"export arm {arm} rc={r.returncode}")
        if r.returncode == 0: marker(f"train-{arm}").write_text(m.sha(net))


def static_evals(net, fens):
    p = subprocess.Popen([str(ENGINE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def send(s): p.stdin.write(s + "\n"); p.stdin.flush()
    send("uci")
    for l in p.stdout:
        if l.startswith("uciok"): break
    send(f"setoption name EvalFile value {net}"); send("isready")
    for l in p.stdout:
        if l.startswith("readyok"): break
    out = []
    for fen in fens:
        send(f"position fen {fen}"); send("eval")
        for l in p.stdout:
            if l.startswith("info string eval "): out.append(int(l.split()[3])); break
    send("quit"); p.wait(timeout=30); return out


def stage_eval():
    if marker("eval").exists(): return
    dv = [json.loads(x) for x in (ROOT / "dv.jsonl").read_text().splitlines()]; fens = [r["fen"] for r in dv]
    lab = {t: {r["position_id"]: r for r in map(json.loads, (ROOT / f"dv-{t}-160k.jsonl").read_text().splitlines())} for t in ("N4", "B1")}
    pw = lambda cp: 1 / (1 + math.exp(-max(-3000, min(3000, cp)) / 400))
    nets = {"N4": N4_NET, "B1": B1_NET} | {f"arm{a}": ROOT / f"arm{a}/N5l-{a}.bnn" for a in ARMS if (ROOT / f"arm{a}/N5l-{a}.bnn").exists()}
    rep = {}
    for name, net in nets.items():
        ev = static_evals(net, fens); rep[name] = {"net_sha256": m.sha(net)}
        for t in ("N4", "B1"):
            ys = [(e, lab[t][r["position_id"]]["score_cp"]) for e, r in zip(ev, dv) if r["position_id"] in lab[t] and lab[t][r["position_id"]]["mate"] is None]
            n = len(ys)
            rep[name][f"vs_{t}@160k"] = {"n": n, "mse_p": round(sum((pw(a) - pw(b)) ** 2 for a, b in ys) / n, 5), "mean_abs_dcp_clip1000": round(sum(abs(max(-1000, min(1000, a)) - max(-1000, min(1000, b))) for a, b in ys) / n, 1),
                                         "sign_flips": round(sum((a > 50 and b < -50) or (a < -50 and b > 50) for a, b in ys) / n, 4)}
        log(f"eval {name}: {rep[name]}")
    (ROOT / "eval.json").write_text(json.dumps(rep, indent=1)); marker("eval").write_text("ok")


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    (EXP / "PAUSE_SEARCH").write_text("label-arms")  # search chain must not start before this job has used its CPU window
    g7 = NB / "gate7/chain.log"
    while not (g7.exists() and "end chain2" in g7.read_text(encoding="utf-8", errors="replace")): time.sleep(30)
    try:
        log("start label-budget experiment"); stage_labels(); stage_packs(); stage_train(); stage_eval(); log("end label-budget experiment")
    finally:
        try: (EXP / "PAUSE_SEARCH").unlink()
        except FileNotFoundError: pass
