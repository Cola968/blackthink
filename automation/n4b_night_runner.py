#!/usr/bin/env python3
"""Restartable overnight runner: N4b teacher-rescoring pilot -> two-arm training -> paired SPRTs -> report.

Fixed task list, resource limits, per-stage done markers, hard deadline. Re-running resumes.
Arm A = original labels, arm B = N4@40k-node teacher labels, on the SAME positions
(S, 75 % of train rows) plus an identical original-label replay set R (25 %).
Only own nets/labels are used. Never touches the immutable 25M pack, main, or the bot.

  python n4b_night_runner.py [--check]   (--check validates paths/gates, writes nothing)
"""
import argparse, ctypes, datetime as dt, hashlib, json, os, shutil, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[1]
WORK = HERE.parents[2]
TOOLS = REPO / "tools"
sys.path.insert(0, str(TOOLS))
CAMP = WORK / "blackthink-n4-fast-v5-2026-12-09"
EXPORT = CAMP / "set"
PACK_SRC = CAMP / "d2clean-v1" / "pack"
N4_RUN = CAMP / "milestones/25m-final/n4-night-run-2026-12-10-runtime-fix/training"
N4_NET = N4_RUN / "A2-mat-h256-scratch.bnn"
ENGINE = WORK / "n4-fastgen-ryzen-2026-12-09/branch-builds/candidate-v5/blackthink.exe"
PY = WORK / "pytorch-v05-cu132/Scripts/python.exe"
PILOT = WORK / "n4-teacher-pilot-2026-12-10"
OUT = WORK / "n4b-night-2026-12-11"
LOG = OUT / "runner.log"
OPENINGS = TOOLS / "openings" / "balanced_8ply_confirm.txt"

S_ROWS, R_ROWS = 1_500_000, 500_000          # 75 % rescored + 25 % replay
S_SHARDS, R_SHARDS = range(4, 16), range(16, 32)   # shards 0-3 hold the pilot/holdout games
NODES, HASH_MB, WORKERS = 40000, 16, 12
CHUNK = 50_000
SEEDS = (1, 2)
EPOCHS, BATCH, LR = 6, 8192, "3e-4"
T = dt.datetime
DEADLINE = T(2026, 12, 11, 6, 40)
LABEL_CUTOFF = T(2026, 12, 11, 3, 30)
SPRT_CUTOFF = T(2026, 12, 11, 4, 15)


SMOKE = bool(os.environ.get("N4B_SMOKE"))
if SMOKE:  # tiny end-to-end rehearsal in a separate directory; no SPRT, no publish
    OUT = WORK / "n4b-night-smoke"; LOG = OUT / "runner.log"
    S_ROWS, R_ROWS, CHUNK, EPOCHS, SEEDS = 30_000, 10_000, 10_000, 1, (1,)


def now(): return T.now()
def log(msg):
    line = f"{now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f: f.write(line + "\n")
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
def wj(p, o):
    t = Path(str(p) + ".tmp"); t.write_text(json.dumps(o, indent=2, sort_keys=True) + "\n", encoding="utf-8"); os.replace(t, p)
def rj(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def done(name): return (OUT / f"stage-{name}.done.json").is_file()
def mark(name, info): wj(OUT / f"stage-{name}.done.json", info | {"finished": str(now())})


def resources():
    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                    ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ae", ctypes.c_ulonglong)]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ap / 2**30, shutil.disk_usage(WORK).free / 2**30


def guard(min_ram=3.0, min_disk=25.0):
    ram, disk = resources()
    if ram < min_ram or disk < min_disk:
        raise RuntimeError(f"resource guard: free RAM {ram:.1f} GiB, disk {disk:.1f} GiB")


def procs(name):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/NH"], capture_output=True, text=True, encoding="mbcs", errors="replace").stdout or ""
    return sum(1 for l in out.splitlines() if name.lower() in l.lower())


def gpu_idle_wait(max_wait_s=1800):
    t0, ok = time.monotonic(), 0
    while ok < 3:
        q = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
        a = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"], capture_output=True, text=True)
        try:
            u, m = [int(x) for x in q.stdout.strip().splitlines()[0].split(",")]
            busy = any(w in a.stdout.lower() for w in ("python", "torch", "train", "nnue", "cuda", "blackthink"))
        except Exception:
            u, m, busy = 100, 99999, True
        ok = ok + 1 if (u <= 10 and m <= 2500 and not busy) else 0
        if ok < 3:
            if time.monotonic() - t0 > max_wait_s: raise RuntimeError(f"GPU not idle (util {u}%, {m} MiB, apps {a.stdout.strip()!r})")
            time.sleep(10)


# ---------------------------------------------------------------- stage: select
def _select_shard(job):
    name, kind, seed, p0, pr, banned = job
    S, R = [], []
    with (EXPORT / name).open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["game_index"] in banned or r.get("mate") is not None: continue
            u = int.from_bytes(hashlib.sha256(f"{seed}:{r['position_id']}".encode()).digest()[:8], "big") / 2**64
            if kind == "S":
                w = (1.5 if r["phase"] == "endgame" else 1.0) * (1.5 if abs(r["score_cp"]) >= 150 else 1.0)
                if u < p0 * w: S.append(line)
            elif u < pr: R.append(line)
    return name, S, R


def stage_select():
    if done("select"): return
    banned = {json.loads(l)["game_index"] for l in (PILOT / "pilot.jsonl").read_text(encoding="utf-8").splitlines()}
    seed = 20261211
    (OUT / "S").mkdir(exist_ok=True); (OUT / "R").mkdir(exist_ok=True)
    rows_in_s = sum(sum(1 for _ in (EXPORT / f"train-{i:03d}.jsonl").open("rb")) for i in S_SHARDS[:1]) * len(S_SHARDS)  # estimate
    p0 = S_ROWS / (rows_in_s * 1.3); pr = R_ROWS / (rows_in_s * len(R_SHARDS) / len(S_SHARDS))
    jobs = [(f"train-{i:03d}.jsonl", "S", seed, p0, pr, banned) for i in S_SHARDS] + [(f"train-{i:03d}.jsonl", "R", seed, p0, pr, banned) for i in R_SHARDS]
    S, R = [], []
    with ProcessPoolExecutor(WORKERS) as pool:
        for name, s, r in pool.map(_select_shard, jobs): S += s; R += r
    for n, rows, d in (("S", S, OUT / "S"), ("R", R, OUT / "R")):
        for k in range(0, len(rows), CHUNK):
            (d / f"{n.lower()}-{k // CHUNK:04d}.jsonl").write_text("".join(rows[k:k + CHUNK]), encoding="utf-8", newline="\n")
    mark("select", {"S_rows": len(S), "R_rows": len(R), "p0": p0, "pr": pr, "banned_pilot_games": len(banned), "seed": seed})
    log(f"select done: S={len(S)} R={len(R)}")


# ---------------------------------------------------------------- stage: label
def stage_label():
    if done("label"): return
    from n4_teacher_pilot import _label_chunk
    (OUT / "L").mkdir(exist_ok=True)
    chunks = sorted((OUT / "S").glob("s-*.jsonl"))
    t0, n_new = time.monotonic(), 0
    with ProcessPoolExecutor(WORKERS) as pool:
        for c in chunks:
            tgt = OUT / "L" / c.name
            if tgt.is_file(): continue
            if now() > LABEL_CUTOFF: log("label cutoff reached; continuing with finished chunks"); break
            guard()
            rows = [json.loads(x) for x in c.read_text(encoding="utf-8").splitlines()]
            step = max(1, len(rows) // (WORKERS * 4))
            jobs = [(str(ENGINE), str(N4_NET), NODES, HASH_MB, rows[i:i + step]) for i in range(0, len(rows), step)]
            for attempt in (1, 2, 3):
                try:
                    labs = [x for part in pool.map(_label_chunk, jobs) for x in part]
                    break
                except Exception as e:
                    log(f"label chunk {c.name} attempt {attempt} failed: {type(e).__name__}: {e}")
                    if attempt == 3: raise
                    time.sleep(30)
            t = Path(str(tgt) + ".tmp")
            t.write_text("".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in labs), encoding="utf-8", newline="\n")
            os.replace(t, tgt); n_new += len(labs)
            rate = n_new / (time.monotonic() - t0); ram, disk = resources()
            log(f"labelled {c.name} ({len(labs)}); {rate:.0f} pos/s; free RAM {ram:.1f} GiB disk {disk:.0f} GiB")
    got = sorted((OUT / "L").glob("s-*.jsonl"))
    total = sum(sum(1 for _ in p.open("rb")) for p in got)
    if total < min(100_000, S_ROWS // 3): raise RuntimeError(f"too few labelled rows: {total}")
    mark("label", {"chunks": len(got), "of": len(chunks), "labelled": total, "new_pos_per_s_this_session": round(n_new / max(1e-9, time.monotonic() - t0), 1),
                   "nodes": NODES, "hash_mb": HASH_MB, "workers": WORKERS, "engine_sha256": sha(ENGINE), "net_sha256": sha(N4_NET)})
    log(f"label done: {total} rows in {len(got)}/{len(chunks)} chunks")


# ---------------------------------------------------------------- stage: pack
def stage_pack():
    if done("pack"): return
    import numpy as np
    import nnue_pack as npk
    sys.path.insert(0, str(CAMP / "automation"))
    import n4_dataqc_chunked as qc
    opening, _ = qc.opening_keys(qc.PINNED_TOOLS.parent)
    vkeys = set()
    vfiles = [f for f in rj(PACK_SRC / "manifest.json")["files"] if f["split"] == "validation"]
    for f in vfiles:
        a = np.fromfile(PACK_SRC / f["file"], dtype=np.uint8).reshape(-1, 32)
        vkeys.update(bytes(r[:24]) + bytes([r[27]]) for r in a)
    seen, ids = set(), set()
    rowsA, rowsB, stats = [], [], {"mate_dropped": 0, "teacher_over_1000cp_dropped": 0, "dup": 0, "opening": 0, "validation_overlap": 0, "s": 0, "r": 0}
    teacher = {}
    for p in sorted((OUT / "L").glob("s-*.jsonl")):
        for l in p.open(encoding="utf-8"):
            t = json.loads(l); teacher[t["position_id"]] = t
    def add(r, t, kind):
        wdl = npk.wdl_of(r["result_stm"])
        if t is not None and t["mate"] is not None: stats["mate_dropped"] += 1; return
        # Same label domain as the exporter (max_cp 1000): applied to both arms so positions stay identical.
        if t is not None and abs(t["score_cp"]) > 1000: stats["teacher_over_1000cp_dropped"] += 1; return
        a = npk.pack_fen(r["fen"], r["score_cp"], wdl, r["game_index"])
        key = bytes(a[:24]) + bytes([a[27]])
        if key in opening: stats["opening"] += 1; return
        if key in vkeys: stats["validation_overlap"] += 1; return
        if key in seen: stats["dup"] += 1; return
        seen.add(key)
        b = a if t is None else npk.pack_fen(r["fen"], t["score_cp"], wdl, r["game_index"])
        rowsA.append((r["position_id"], a)); rowsB.append((r["position_id"], b)); stats[kind] += 1
    for p in sorted((OUT / "S").glob("s-*.jsonl")):
        if not (OUT / "L" / p.name).is_file(): continue
        for l in p.open(encoding="utf-8"):
            r = json.loads(l); add(r, teacher[r["position_id"]], "s")
    for p in sorted((OUT / "R").glob("r-*.jsonl")):
        for l in p.open(encoding="utf-8"):
            add(json.loads(l), None, "r")
    # Replay is 25 % of the labelled+replay mix: trim R so R/(S+R) <= 0.25 when S came up short.
    srows = stats["s"]; keep_r = min(stats["r"], srows // 3)
    order = lambda rows: sorted(rows, key=lambda x: x[0])
    for arm, rows in (("A", rowsA), ("B", rowsB)):
        # S rows were appended before R rows; drop R surplus deterministically (last ones)
        rows = rows[:srows + keep_r]
        rows = order(rows)
        d = OUT / f"pack{arm}"; d.mkdir(exist_ok=True)
        nshard = 4; files = []
        for k in range(nshard):
            part = rows[k::nshard]; fp = d / f"train-{k:03d}.btd"
            with fp.open("wb") as f:
                for _, rec in part: f.write(rec)
            files.append({"file": fp.name, "rows": len(part), "sha256": sha(fp), "source_rows": len(part), "split": "train"})
        nval = 0
        for f in vfiles:
            shutil.copyfile(PACK_SRC / f["file"], d / f["file"]); files.append(dict(f)); nval += f["rows"]
        blk = sum(rec[27] for _, rec in rows) / len(rows)
        man = {"format": "BTDATA1", "record_bytes": 32, "schema": 1, "label_source": "own", "dedup": "network",
               "files": files, "rows": {"train": len(rows), "validation": nval}, "stm_black_fraction": round(blk, 4),
               "arm": arm, "derived": {"S_rows": srows, "R_rows": keep_r, "replay_fraction": round(keep_r / len(rows), 4), "stats": stats,
                                       "teacher": ({"nodes": NODES, "net_sha256": sha(N4_NET), "engine_sha256": sha(ENGINE)} if arm == "B" else None),
                                       "validation_source": str(PACK_SRC / "manifest.json")},
               "teacher_manifest_sha256": None}
        wj(d / "manifest.json", man)
    mark("pack", {"stats": stats, "train_rows": len(rowsA[:srows + keep_r]), "S": srows, "R": keep_r})
    log(f"pack done: {stats} S={srows} R={keep_r}")


# ---------------------------------------------------------------- stage: QC (memory-frugal, chunked)
def stage_qc():
    if done("qc"): return
    res = {}
    for arm in "AB":
        pack = OUT / f"pack{arm}"; qd = OUT / f"qc{arm}"
        r = subprocess.run([str(PY), str(CAMP / "automation/n4_dataqc_chunked.py"), "--pack", str(pack), "--out", str(qd),
                            "--repo", str(Path(r"C:\Users\astad\.codex\worktrees\blackthink-fast-export\blackthink"))],
                           capture_output=True, text=True)
        (OUT / f"qc{arm}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        q = rj(OUT / f"qc{arm}" / "dataqc.json") if (OUT / f"qc{arm}" / "dataqc.json").is_file() else rj(OUT / f"qc{arm}.json") if (OUT / f"qc{arm}.json").is_file() else {}
        res[arm] = {"rc": r.returncode, "all_gates_pass": q.get("all_gates_pass"), "gates": q.get("gates")}
        log(f"QC arm {arm}: rc={r.returncode} pass={q.get('all_gates_pass')}")
    s = subprocess.run([str(PY), str(TOOLS / "n3_sanity.py"), "--pack", str(OUT / "packB"), "--out", str(OUT / "sanityB.json")], capture_output=True, text=True)
    res["sanityB_rc"] = s.returncode
    ok = all(res[a]["rc"] == 0 and res[a]["all_gates_pass"] is True for a in "AB") and s.returncode == 0
    mark("qc", res | {"ok": ok})
    if not ok: raise RuntimeError(f"D1-D6/sanity gate failed: {res}; training blocked")
    log("QC gates passed for both arms")


# ---------------------------------------------------------------- stage: train + export
def stage_train():
    for arm in "AB":
        for seed in SEEDS:
            name = f"{arm}{seed}"
            if done(f"train-{name}"): continue
            if now() > T(2026, 12, 11, 5, 0): log(f"skip training {name}: too late"); continue
            run, pack = OUT / f"run-{name}", OUT / f"pack{arm}"
            gpu_idle_wait(); guard()
            cmd = [str(PY), str(TOOLS / "nnue_train.py"), "--pack", str(pack), "--out", str(run), "--arch", "2", "--hidden", "256",
                   "--bucket-scheme", "1", "--activation", "screlu", "--epochs", str(EPOCHS), "--batch", str(BATCH), "--lr", LR,
                   "--lr-final-ratio", "0.1", "--weight-decay", "0.1", "--wdl-lambda", "0", "--qat", "--save-best", "--seed", str(seed),
                   "--init-checkpoint", str(N4_RUN / "best.pt"), "--device", "cuda", "--owner-approved-gpu", "--threads", "1"]
            for attempt in (1, 2):  # resumable run directory
                log(f"train {name} attempt {attempt}")
                with (OUT / f"train-{name}.log").open("a", encoding="utf-8") as f:
                    rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=3 * 3600).returncode
                if rc == 0: break
            if rc: log(f"train {name} failed rc={rc}"); continue
            net, rep = OUT / f"N4b-{name}.bnn", OUT / f"N4b-{name}-export.json"
            r = subprocess.run([str(PY), str(TOOLS / "nnue_export.py"), "--run", str(run), "--pack", str(pack), "--out", str(net), "--report", str(rep),
                                "--engine", str(ENGINE), "--checkpoint", "checkpoint.pt"], capture_output=True, text=True)
            (OUT / f"export-{name}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
            if r.returncode or not net.is_file(): log(f"export {name} failed rc={r.returncode}"); continue
            m = [json.loads(x) for x in (run / "metrics.jsonl").read_text(encoding="utf-8").splitlines()]
            mark(f"train-{name}", {"net_sha256": sha(net), "epochs_done": max((x.get("epoch", 0) for x in m), default=0),
                                   "val_losses": [x["val_loss"] for x in m if "val_loss" in x]})
            log(f"train+export {name} ok")


# ---------------------------------------------------------------- stage: SPRT
def sprt(name, net, mode, conc, max_pairs):
    key = f"sprt-{name}-{mode}"
    if done(key): return
    left = (SPRT_CUTOFF - now()).total_seconds()
    if left < 300: log(f"skip {key}: out of time"); return
    d = OUT / "sprt"; d.mkdir(exist_ok=True)
    budget = ["--nodes", "100000"] if mode == "fixed100k" else ["--tc", "3+0.03"]
    cmd = [str(PY), str(TOOLS / "sprt.py"), "--candidate", str(ENGINE), "--baseline", str(ENGINE),
           "--cand-opt", f"EvalFile={net}", "--cand-opt", "Hash=128", "--base-opt", f"EvalFile={N4_NET}", "--base-opt", "Hash=128",
           "--openings", str(OPENINGS), "--concurrency", str(conc), "--max-pairs", str(max_pairs), "--min-pairs", "40",
           "--elo0", "0", "--elo1", "5", "--alpha", ".05", "--beta", ".05", *budget,
           "--state", str(d / f"{name}-{mode}.jsonl"), "--pgn", str(d / f"{name}-{mode}.pgn")]
    log(f"start {key} concurrency={conc} budget_s={int(left)}")
    complete = True
    with (d / f"{name}-{mode}.log").open("a", encoding="utf-8") as f:
        proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)
        try: proc.wait(timeout=left)
        except subprocess.TimeoutExpired:
            complete = False
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)  # whole tree, ours only
            proc.wait()
    txt = (d / f"{name}-{mode}.log").read_text(encoding="utf-8", errors="replace").splitlines()
    verdict = next((l for l in reversed(txt) if l.startswith("verdict:")), None)
    last = next((l for l in reversed(txt) if l.startswith("pairs ")), None)
    mark(key, {"verdict": verdict, "last": last, "preliminary": verdict is None, "timed_out": not complete})
    log(f"{key}: {verdict or 'PRELIMINARY'} | {last}")


def stage_sprt():
    plan = [("B1", "fixed100k", 12, 1200), ("A1", "fixed100k", 12, 1200), ("B1", "stc", 6, 600), ("A1", "stc", 6, 600),
            ("B2", "fixed100k", 12, 1200), ("A2", "fixed100k", 12, 1200)]
    for name, mode, conc, pairs in plan:
        net = OUT / f"N4b-{name}.bnn"
        if not net.is_file(): continue
        guard(); sprt(name, net, mode, conc, pairs)


# ---------------------------------------------------------------- report + publish
def git(*a): return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True)


def stage_report():
    ds = REPO / "docs/V0.5"; rep = ds / "N4B-NIGHT-REPORT-2026-12-11.md"
    L = lambda n: rj(OUT / f"stage-{n}.done.json") if done(n) else None
    lab, pk, qc = L("label"), L("pack"), L("qc")
    lines = [f"# N4b night run report (generated {now():%Y-%m-%d %H:%M} local/MEZ)", "",
             "Status words: **measured** = produced tonight by this runner; **preliminary** = SPRT not finished. All Elo are internal paired-match differences vs the frozen N4 net (same engine binary), not Lichess/CCRL Elo.", ""]
    lines += ["## Rescoring", f"- {lab}" if lab else "- not completed", "", "## Packs / gates", f"- pack: {pk}", f"- QC: {qc}", "", "## Training (6 epochs, warm start from N4 best.pt, 75 % rescored / 25 % replay)"]
    for arm in "AB":
        for s in SEEDS:
            t = L(f"train-{arm}{s}")
            lines.append(f"- {arm}{s}: " + (f"epochs {t['epochs_done']}, val_loss (original-label validation, N4 final was 0.001514) {t['val_losses']}" if t else "not completed"))
    lines += ["", "## SPRT vs frozen N4 (H0 0 / H1 +5 Elo, alpha=beta=.05, claim_draw=False, no Syzygy, no pondering, paired openings balanced_8ply_confirm)"]
    for p in sorted((OUT / "sprt").glob("*.log")) if (OUT / "sprt").is_dir() else []:
        t = p.read_text(encoding="utf-8", errors="replace").splitlines()
        v = next((l for l in reversed(t) if l.startswith("verdict:")), "PRELIMINARY (no verdict)")
        last = next((l for l in reversed(t) if l.startswith("pairs ")), "")
        lines.append(f"- {p.stem}: {v}\n  - {last}")
    r, d = resources()
    lines += ["", f"## Resources at report time\n- free RAM {r:.1f} GiB, free disk {d:.0f} GiB", "", "Arm A uses original labels on identical positions (control); B uses teacher labels. NPS: nets share one architecture, so NPS is expected unchanged; not separately measured tonight."]
    rep.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    log(f"report written {rep}")


def publish(msg):
    git("add", "docs/V0.5/N4B-NIGHT-REPORT-2026-12-11.md", "automation/n4b_night_runner.py")
    c = git("commit", "-m", f"{msg}\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc")
    p = git("push", "origin", "codex/n4-supervisor-repair")
    log(f"publish: commit rc={c.returncode} push rc={p.returncode} {p.stderr.strip()[-120:]}")


def lock():
    f = (OUT / "runner.lock").open("a+b"); import msvcrt; f.seek(0)
    try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError: return None
    return f


def preflight():
    for p in (ENGINE, N4_NET, PY, N4_RUN / "best.pt", PACK_SRC / "manifest.json", PILOT / "pilot.jsonl", OPENINGS):
        if not Path(p).exists(): raise RuntimeError(f"missing {p}")
    c = subprocess.run([str(PY), str(REPO / "automation/resume-and-launch-n4.py"), "--check-only"], capture_output=True, text=True)
    if c.returncode: raise RuntimeError("supervisor --check-only failed: " + c.stdout[-400:])
    for exe in ("blackthink.exe", "fastchess.exe"):
        if procs(exe): raise RuntimeError(f"{exe} already running; refusing to start competing load")
    guard()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    if a.check:
        preflight(); print("N4B_RUNNER_CHECK_OK"); return 0
    OUT.mkdir(parents=True, exist_ok=True)
    lk = lock()
    if lk is None: print("runner already running"); return 0
    log(f"runner start pid={os.getpid()} deadline={DEADLINE}")
    try:
        preflight()
        for fn in (stage_select, stage_label, stage_pack, stage_qc, stage_train):
            try: fn()
            except Exception as e:
                log(f"STAGE_FAILED {fn.__name__}: {type(e).__name__}: {e}")
                if fn.__name__ in ("stage_select", "stage_label", "stage_pack", "stage_qc"): break  # downstream needs these
        stage_report()
        if not SMOKE: publish("N4b night run: interim report after training")
        try: stage_sprt() if not SMOKE else None
        except Exception as e: log(f"STAGE_FAILED sprt: {type(e).__name__}: {e}")
    finally:
        try:
            stage_report()
            if not SMOKE: publish("N4b night run: final report")
        except Exception as e: log(f"report/publish failed: {e}")
        log("runner end")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
