#!/usr/bin/env python3
"""Resumable orchestration of the H512 king-mirror (BTNN v2 flag bit 1, 3072 features) training experiment. See docs/V0.5/KM-TRAIN-EXPERIMENT.md.
Stages (state file <out>/km_state.json, each stage idempotent):  build_engine -> pool -> train -> export -> parity -> (SPRT plan only, never run here).
Read-only towards the live campaign (gen2-run): auto/PAUSE, ctl9/RUNNING, auto/state.json, pack manifests. Large data is referenced (pack-auto-<k>-train)
or hard-linked, never copied.  No strength claim: this script only produces a net and technical evidence (gates, parity)."""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORK = REPO.parent
DEF_RUN = WORK / "gen2-run"
PY = WORK / "pytorch-v05-cu132" / "Scripts" / "python.exe"
CLANG = WORK / "llvm-mingw-20261202-ucrt-x86_64" / "bin" / "clang++.exe"
SPRT = WORK / "blackthink-n4-rapid-iteration" / "tools" / "sprt.py"
OPENINGS = WORK / "blackthink-n4-rapid-iteration" / "tools" / "openings" / "balanced_8ply.txt"
STAGES = ["build_engine", "pool", "train", "export", "parity"]
SAMPLE_FENS = [  # 20 FENs, own king on both halves of the board (d/e crossing) and other king squares
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
    "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 2 3",
    "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 6 5",
    "r1bq1rk1/pppp1ppp/2n2n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 b - - 0 6",
    "r3k2r/pppq1ppp/2n1bn2/3pp3/3PP3/2N1BN2/PPPQ1PPP/R3K2R w KQkq - 0 8",
    "2kr3r/pppq1ppp/2n1bn2/3pp3/3PP3/2N1BN2/PPPQ1PPP/2KR3R w - - 0 9",
    "8/8/4k3/8/3K4/8/8/8 w - - 0 1",
    "8/8/3k4/8/4K3/8/8/8 b - - 0 1",
    "8/5pk1/6p1/8/8/6P1/5PK1/8 w - - 0 1",
    "8/1pk5/p7/8/8/P7/1PK5/8 b - - 0 1",
    "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
    "3k4/3p4/8/8/8/8/3P4/3K4 b - - 0 1",
    "r2q1rk1/ppp2ppp/2np1n2/2b1p1B1/2B1P1b1/2NP1N2/PPP2PPP/R2Q1RK1 w - - 0 8",
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    "2r3k1/5ppp/8/8/8/8/5PPP/2R3K1 b - - 0 1",
    "r1bqkb1r/pp3ppp/2nppn2/8/3NP3/2N1B3/PPP2PPP/R2QKB1R w KQkq - 0 7",
    "rnb1kb1r/pp2pppp/1q3n2/2pp4/3P4/2P1PN2/PP3PPP/RNBQKB1R w KQkq - 1 6",
    "5rk1/pp3ppp/2p5/3pP3/3P4/2P2Q2/PP3PPP/4RRK1 b - - 0 1",
    "4r1k1/1b3ppp/p1p5/1p1n4/3P4/1B2P3/PP3PPP/2R3K1 w - - 0 1",
]


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------------ pure logic (unit-tested)
def pid_alive(pid):
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259
    except Exception:
        try:
            os.kill(int(pid), 0)
            return True
        except Exception:
            return False


def hold_active(auto_dir):
    try:
        return (Path(auto_dir) / "PAUSE").read_text(encoding="utf-8", errors="ignore").lstrip("﻿ \t\r\n").upper().startswith("HOLD")
    except OSError:
        return False


def ctl_pid(root, alive=pid_alive):
    try:
        pid = int((Path(root) / "ctl9" / "RUNNING").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None
    return pid if alive(pid) else None


def orch_child_pid(auto_dir, alive=pid_alive):
    """Pid of a stage the orchestrator is running right now (state.json 'child'), read-only."""
    try:
        c = json.loads((Path(auto_dir) / "state.json").read_text()).get("child")
        return int(c["pid"]) if c and alive(int(c["pid"])) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def gpu_busy(sample, n=3, limit=30, interval=5.0, sleep=time.sleep):
    """True if `sample()` (GPU utilisation in percent, None = unknown) exceeds `limit` on n consecutive samples. Unknown (no nvidia-smi) = busy-safe False + reason."""
    vals = []
    for i in range(n):
        v = sample()
        vals.append(v)
        if i < n - 1:
            sleep(interval)
    if any(v is None for v in vals):
        return False, vals
    return all(v > limit for v in vals), vals


def nvidia_sample():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20)
        return max(int(x) for x in r.stdout.split())
    except Exception:
        return None


def lease_check(tools_dir, root):
    """Optional lease check: only when tools/n6_leases.py exists. Unknown API -> refuse (conservative). Returns None if free else a reason."""
    p = Path(tools_dir) / "n6_leases.py"
    if not p.exists():
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location("n6_leases", p)
    m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
        for name in ("any_active", "active_leases", "list_active"):
            f = getattr(m, name, None)
            if f:
                r = f(root)
                return f"lease active: {r}" if r else None
    except Exception as e:
        return f"n6_leases.py unusable: {e!r}"
    return "n6_leases.py present but exposes no any_active/active_leases/list_active"


def preconditions(run_root, tools_dir, sample=nvidia_sample, alive=pid_alive, sleep=time.sleep, interval=5.0):
    """List of refusal reasons (empty = go). Purely read-only."""
    run_root = Path(run_root)
    why = []
    if hold_active(run_root / "auto"):
        why.append("auto/PAUSE starts with HOLD (owner hold)")
    p = ctl_pid(run_root, alive)
    if p:
        why.append(f"ctl9/RUNNING pid {p} alive")
    c = orch_child_pid(run_root / "auto", alive)
    if c:
        why.append(f"orchestrator child pid {c} alive (training/selfplay stage running)")
    busy, vals = gpu_busy(sample, interval=interval, sleep=sleep)
    if busy:
        why.append(f"GPU busy (utilisation samples {vals} > 30 %)")
    elif any(v is None for v in vals):
        why.append("GPU utilisation unreadable (nvidia-smi failed): refusing to guess")
    r = lease_check(tools_dir, run_root)
    if r:
        why.append(r)
    return why


def newest_train_pack(run_root):
    """Highest k with a complete pack-auto-<k>-train (manifest is written last by the orchestrator; every listed file must exist)."""
    best = None
    for d in Path(run_root).glob("pack-auto-*-train"):
        try:
            k = int(d.name.split("-")[2])
            m = json.loads((d / "manifest.json").read_text())
            if all((d / f["file"]).exists() for f in m["files"]) and (best is None or k > best[0]):
                best = (k, d)
        except (OSError, ValueError, IndexError, KeyError):
            continue
    return best


def pack_rows(pack):
    m = json.loads((Path(pack) / "manifest.json").read_text())
    tr = sum(f["rows"] for f in m["files"] if f["split"] == "train")
    va = sum(f["rows"] for f in m["files"] if f["split"] == "validation")
    return tr, va


def plan_epochs(train_rows, target_steps, batch=16384):
    spe = train_rows // batch
    if spe < 1:
        raise ValueError("training split smaller than one batch")
    ep = max(1, math.ceil(target_steps / spe))
    return ep, spe, ep * spe


def build_pool(run_root, gens, dest):
    """Optional multi-generation pool by hard links (zero extra disk), same rule as the orchestrator: train split of all packs, validation only of the first."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    files = []
    for i, k in enumerate(gens):
        pd = Path(run_root) / f"pack-auto-{k}"
        m = json.loads((pd / "manifest.json").read_text())
        for f in m["files"]:
            if f["split"] == "train" or (f["split"] == "validation" and i == 0):
                d = dest / f"p{i}-{f['file']}"
                if not d.exists():
                    os.link(pd / f["file"], d)
                files.append({"file": d.name, "rows": f["rows"], "sha256": f["sha256"], "split": f["split"]})
    (dest / "manifest.json").write_text(json.dumps({"format": "BTDATA1", "record_bytes": 32, "files": files, "release_approved": False,
                                                    "status": "quarantine-own-selfplay"}, indent=1))
    return dest


def engine_sources(src):
    return sorted(str(p) for p in Path(src).glob("*.cpp") if p.name not in ("perft_main.cpp", "selfplay_main.cpp"))


def build_cmd(clang, src, out):
    return [str(clang), "-std=c++20", "-O3", "-DNDEBUG", "-static", "-pthread", "-I" + str(src), *engine_sources(src), "-Wl,--stack,67108864", "-o", str(out)]


def train_cmd(py, tools, pack, run, hidden, epochs, batch, lr, lr_final, lam, seed, mirror, ckpt_every):
    c = [str(py), "-u", str(Path(tools) / "nnue_train.py"), "--pack", str(pack), "--out", str(run), "--hidden", str(hidden), "--arch", "2"]
    if mirror:
        c += ["--king-mirror"]
    return c + ["--bucket-scheme", "1", "--qat", "--epochs", str(epochs), "--batch", str(batch), "--lr", str(lr), "--lr-final-ratio", str(lr_final),
                "--wdl-lambda", str(lam), "--save-best", "--seed", str(seed), "--device", "cuda", "--owner-approved-gpu",
                "--checkpoint-every", str(ckpt_every), "--log-every", "200"]


def export_cmd(py, tools, run, pack, bnn, report, engine):
    return [str(py), "-u", str(Path(tools) / "nnue_export.py"), "--run", str(run), "--pack", str(pack), "--checkpoint", "best.pt", "--out", str(bnn),
            "--report", str(report), "--engine", str(engine)]


def gates_ok(report):
    """Same acceptance as the orchestrator: every mandatory field present AND passing (missing = failure)."""
    try:
        g = report["q3_gates"]
        ec = report["engine_cross_check"]
        fid = [v for k, v in g.items() if k.startswith("Q3_FID")]
        binding = [v for k, v in g.items() if isinstance(v, bool) and "binding only without QAT" not in k]
        ok = ec["mismatches"] == 0 and ec["positions"] > 0 and len(fid) >= 1 and all(binding) and report.get("qat_run") is True
        return ok, "" if ok else f"engine {ec} gates {g} qat {report.get('qat_run')}"
    except (KeyError, TypeError, AttributeError) as e:
        return False, f"report incomplete: {e!r}"


def sprt_cmds(py, sprt, engine, cand_bnn, base_bnn, openings, state_dir, tag, conc=3):
    """Exact SPRT command lines. Candidate = king-mirror net + Singular=1, baseline = champion + Singular=1, same engine binary (supports both formats)."""
    def one(mode, pairs, minp):
        sd = Path(state_dir)
        c = [str(py), "-u", str(sprt), "--candidate", str(engine), "--baseline", str(engine),
             "--cand-opt", f"EvalFile={cand_bnn}", "--cand-opt", "Hash=128", "--cand-opt", "Singular=1",
             "--base-opt", f"EvalFile={base_bnn}", "--base-opt", "Hash=128", "--base-opt", "Singular=1",
             "--openings", str(openings), "--concurrency", str(conc), "--max-pairs", str(pairs), "--min-pairs", str(minp),
             "--elo0", "0", "--elo1", "15", "--alpha", ".05", "--beta", ".05",
             "--state", str(sd / f"{tag}-{mode}.jsonl"), "--pgn", str(sd / f"{tag}-{mode}.pgn")]
        return c + (["--nodes", "25000"] if mode == "fixed25k" else ["--tc", "10+0.1"])
    return {"fixed25k": one("fixed25k", 1500, 100), "tc10+0.1 (only after fixed25k H1)": one("tc10p0.1", 600, 100)}


class State:
    def __init__(self, path):
        self.path = Path(path)
        self.d = json.loads(self.path.read_text()) if self.path.exists() else {"done": [], "log": []}

    def done(self, s):
        return s in self.d["done"]

    def mark(self, s, **kv):
        if s not in self.d["done"]:
            self.d["done"].append(s)
        self.d.update(kv)
        self.save()

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.d, indent=1))
        os.replace(tmp, self.path)

    def next_stage(self):
        return next((s for s in STAGES if s not in self.d["done"]), None)


# ------------------------------------------------------------------ process handling
def kill_tree(pid):
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


def run_child(cmd, log, limit, stall, cwd=None, poll=10):
    """Run own child with log, wall limit and stall (no log growth) detection. -999 limit, -998 stall."""
    t0 = time.time()
    with open(log, "ab") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, cwd=cwd)
        while p.poll() is None:
            time.sleep(poll)
            last = max(t0, Path(log).stat().st_mtime)
            if stall and time.time() - last > stall:
                kill_tree(p.pid)
                return -998
            if limit and time.time() - t0 > limit:
                kill_tree(p.pid)
                return -999
    return p.returncode


# ------------------------------------------------------------------ orchestration
class Exp:
    def __init__(self, a):
        self.a = a
        self.out = Path(a.out)
        self.root = Path(a.run_root)
        self.name = a.variant
        self.mirror = a.variant == "km"
        self.st = State(self.out / f"km_state_{self.name}.json")
        self.engine = self.out / "bt-km.exe"
        self.run = self.out / f"run-{self.name}"
        self.bnn = self.out / f"h512-{self.name}.bnn"
        self.q3 = self.out / f"h512-{self.name}-q3.json"

    def log(self, m):
        print(f"{now()} {m}", flush=True)
        self.out.mkdir(parents=True, exist_ok=True)
        with open(self.out / f"km_{self.name}.log", "a", encoding="utf-8") as f:
            f.write(f"{now()} {m}\n")

    def pack_dir(self):
        if self.a.pool_gens:
            return self.out / "pool"
        n = newest_train_pack(self.root)
        if n is None:
            raise SystemExit("no complete pack-auto-<k>-train found")
        return n[1]

    def champion(self):
        if self.a.champion:
            return Path(self.a.champion)
        try:
            return Path(json.loads((self.root / "auto" / "state.json").read_text())["champion"]["bnn"])
        except Exception:
            return self.root / "champions" / "h512-a10w.bnn"

    def recipe(self, pack):
        a = self.a
        tr, va = pack_rows(pack)
        ep, spe, steps = plan_epochs(tr, a.target_steps, a.batch)
        return {"train_rows": tr, "val_rows": va, "epochs": self.st.d.get("epochs", ep), "steps_per_epoch": spe,
                "total_steps": self.st.d.get("epochs", ep) * spe, "est_train_s": round(self.st.d.get("epochs", ep) * spe / a.steps_per_s)}

    def checks(self, need_pack=True):
        a = self.a
        miss = []
        for nm, p in (("python", PY), ("clang++", CLANG), ("sprt.py", SPRT), ("openings", OPENINGS), ("nnue_train.py", REPO / "tools" / "nnue_train.py"),
                      ("nnue_export.py", REPO / "tools" / "nnue_export.py"), ("champion net", self.champion())):
            if not Path(p).exists():
                miss.append(f"{nm} missing: {p}")
        if not engine_sources(REPO / "src"):
            miss.append("no engine sources")
        if need_pack:
            try:
                self.pack_dir()
            except SystemExit as e:
                miss.append(str(e))
        free = shutil.disk_usage(self.out if self.out.exists() else self.out.parent if self.out.parent.exists() else self.root).free / 2**30
        if free < 10:
            miss.append(f"only {free:.0f} GB free (need >= 10)")
        return miss, free

    def plan_text(self):
        pk = self.pack_dir() if (self.a.pool_gens or newest_train_pack(self.root)) else Path("<pack>")
        cmds = sprt_cmds(PY, SPRT, self.engine, self.bnn, self.champion(), OPENINGS, self.out / "sprt", f"{self.name}-vs-champion", self.a.concurrency)
        lines = [f"# SPRT plan (NOT run by this script; start only after parity passed and the owner allows CPU)"]
        for k, c in cmds.items():
            lines += [f"## {k}", " ".join(f'"{x}"' if " " in x else x for x in c)]
        return "\n".join(lines)

    # stages
    def s_build_engine(self):
        self.log("building bt-km.exe")
        self.out.mkdir(parents=True, exist_ok=True)
        rc = run_child(build_cmd(CLANG, REPO / "src", self.engine), self.out / "build.log", 1800, 900, cwd=str(REPO))
        if rc != 0 or not self.engine.exists():
            raise SystemExit(f"engine build failed rc {rc} (see build.log)")
        self.st.mark("build_engine")

    def s_pool(self):
        if self.a.pool_gens:
            gens = [int(x) for x in self.a.pool_gens.split(",")]
            build_pool(self.root, gens, self.out / "pool")
        pk = self.pack_dir()
        r = self.recipe(pk)
        self.log(f"pool {pk}: {r}")
        self.st.mark("pool", pack=str(pk), epochs=r["epochs"], recipe=r)

    def s_train(self):
        a = self.a
        pk = Path(self.st.d["pack"])
        cmd = train_cmd(PY, REPO / "tools", pk, self.run, 512, self.st.d["epochs"], a.batch, a.lr, a.lr_final, a.lam, a.seed, self.mirror, a.ckpt_every)
        (self.out / "snapshots").mkdir(exist_ok=True)
        for seg in range(a.max_segments):
            rc = self.leased("gpu_train", 2, f"km-train-{self.name}", lambda: run_child(cmd, self.out / f"train-{self.name}.log", a.limit, a.stall))
            self.log(f"train segment {seg} rc {rc}")
            ck = self.run / "checkpoint.pt"
            if ck.exists():
                shutil.copy2(ck, self.out / "snapshots" / f"{self.name}-seg{seg}.pt")  # small (~25 MB); keeps a copy if a later segment corrupts
            if rc == 0 and (self.run / "best.pt").exists():
                self.st.mark("train", train_segments=seg + 1)
                return
            if not ck.exists() and seg > 0:
                break
            self.log("segment ended without completion (limit/stall/crash): resuming from checkpoint.pt with the identical command")
        raise SystemExit("training did not finish; rerun this script to resume (state and checkpoint kept)")

    def leased(self, kind, units, note, fn):
        if not self.a.use_leases: return fn()
        sys.path.insert(0, r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-nr\tools")
        from n6_leases import Lease
        with Lease(self.root, kind, units=units, owner="km", note=note, max_hold=4 * 3600):  # waits (FIFO) until granted
            return fn()

    def s_export(self):
        rc = self.leased("export", 1, f"km-export-{self.name}", lambda: run_child(export_cmd(PY, REPO / "tools", self.run, self.st.d["pack"], self.bnn, self.q3, self.engine), self.out / f"export-{self.name}.log", 3600, 900))
        ok, why = (False, f"export rc {rc}")
        if rc == 0 and self.q3.exists() and self.bnn.exists():
            ok, why = gates_ok(json.loads(self.q3.read_text()))
        if not ok:
            raise SystemExit(f"export/Q3 gate failed: {why[:300]}")
        self.st.mark("export")

    def s_parity(self):
        sys.path.insert(0, str(REPO / "tools"))
        import nnue_export as ne
        q = ne.read_btnn(self.bnn)  # independent loader (rejects wrong flags/feature count)
        flags = int.from_bytes(self.bnn.read_bytes()[44:48], "little")
        if self.mirror and not (q.mirror and q.nf == 3072 and flags & 2):
            raise SystemExit(f"mirror flag/feature count not as expected (mirror {q.mirror} nf {q.nf} flags {flags})")
        if not self.mirror and (q.mirror or flags & 2):
            raise SystemExit("control net unexpectedly carries the mirror flag")
        bad = [f for f in SAMPLE_FENS if ne.ref_cp_fen(q, f) != ne.engine_eval(self.engine, self.bnn, f)]
        self.log(f"parity: {len(SAMPLE_FENS)} FENs, {len(bad)} mismatches (engine load + mirror flag ok)")
        if bad:
            raise SystemExit(f"python reference != engine on {len(bad)} FENs: {bad[:2]}")
        self.st.mark("parity", sha256=__import__("hashlib").sha256(self.bnn.read_bytes()).hexdigest())

    def main(self):
        a = self.a
        why = [] if a.use_leases else preconditions(self.root, HERE, interval=a.gpu_interval)  # with --use-leases the lease manager arbitrates (gpu_train lease around training)
        miss, free = self.checks()
        if a.dry_run:
            print(f"[dry-run] variant={self.name} mirror={self.mirror} out={self.out} free={free:.0f} GB")
            print("[dry-run] preconditions:", "OK" if not why else "REFUSE: " + "; ".join(why))
            print("[dry-run] paths:", "OK" if not miss else "MISSING: " + "; ".join(miss))
            if not miss:
                pk = self.pack_dir()
                r = self.recipe(pk)
                print(f"[dry-run] pack {pk}\n[dry-run] recipe {r}")
                print("[dry-run] train:", " ".join(train_cmd(PY, REPO / 'tools', pk, self.run, 512, r["epochs"], a.batch, a.lr, a.lr_final, a.lam, a.seed, self.mirror, a.ckpt_every)))
            print("[dry-run] build:", " ".join(build_cmd(CLANG, REPO / "src", self.engine))[:260], "...")
            print(self.plan_text())
            return 0 if (not miss) else 2
        self.out.mkdir(parents=True, exist_ok=True)
        if why:
            print("REFUSING TO START: " + "; ".join(why), file=sys.stderr)
            return 3
        if miss:
            print("missing: " + "; ".join(miss), file=sys.stderr)
            return 2
        stages = {"build_engine": self.s_build_engine, "pool": self.s_pool, "train": self.s_train, "export": self.s_export, "parity": self.s_parity}
        while (s := self.st.next_stage()):
            self.log(f"stage {s}")
            stages[s]()
        self.log("all stages done; SPRT plan written to sprt_plan.txt (not run)")
        (self.out / f"sprt_plan_{self.name}.txt").write_text(self.plan_text())
        return 0


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default=str(DEF_RUN / "km1"))
    p.add_argument("--run-root", default=str(DEF_RUN), help="gen2-run (read only)")
    p.add_argument("--variant", choices=("km", "ctl"), default="km", help="km = king mirror; ctl = same recipe/data without mirror (scratch control, the fair comparator)")
    p.add_argument("--pool-gens", default="", help="optional comma list of generations (hard-linked pool, e.g. 12,11,10,9); default: newest complete pack-auto-<k>-train by reference")
    p.add_argument("--champion", default="")
    p.add_argument("--target-steps", type=int, default=120000)
    p.add_argument("--steps-per-s", type=float, default=27.0, help="measured Gen10 w-run: 59,480 steps in 2,154 s")
    p.add_argument("--batch", type=int, default=16384)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--lr-final", type=float, default=0.01)
    p.add_argument("--lam", type=float, default=0.25)
    p.add_argument("--seed", type=int, default=6)
    p.add_argument("--ckpt-every", type=int, default=1000)
    p.add_argument("--limit", type=int, default=9000, help="wall limit per training segment (orchestrator: 7200)")
    p.add_argument("--stall", type=int, default=1500)
    p.add_argument("--max-segments", type=int, default=4)
    p.add_argument("--concurrency", type=int, default=3)
    p.add_argument("--gpu-interval", type=float, default=5.0)
    p.add_argument("--use-leases", action="store_true", help="arbitrate with tools/n6_leases.py (gpu_train 2 units, export 1 unit) instead of the read-only precondition refusal")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--print-plan", action="store_true")
    return p


def main(argv=None):
    a = parser().parse_args(argv)
    e = Exp(a)
    if a.print_plan:
        print(e.plan_text())
        return 0
    return e.main()


if __name__ == "__main__":
    sys.exit(main())
