"""Resume the frozen N4 campaign with UTF-8 defaults, then start N4 once all gates pass.

This uses the installed Python runtime directly; it does not change or bypass
the Windows PowerShell execution policy. The campaign's own OS lock prevents
overlap with the existing generator.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path


# Path resolution. The script may live either inside the campaign directory
# (<workspace>/<campaign>/automation/) or inside a repository checkout
# (<workspace>/<repo>/automation/); in both layouts parents[2] is the shared
# workspace. Supported overrides:
#   BLACKTHINK_WORKSPACE          shared workspace holding engine/runtime/venv
#   BLACKTHINK_N4_CAMPAIGN_ROOT   campaign directory (pack, gates, locks, logs)
#   BLACKTHINK_REPO_ROOT          checkout whose tools/ the frozen night plan binds
#   BLACKTHINK_PINNED_TOOLS       pinned exporter/sanity tools for D2-clean recovery
SCRIPT = Path(__file__).resolve()
DEFAULT_CAMPAIGN = "blackthink-n4-fast-v5-2026-12-09"


def _env_path(name: str, default: Path | str) -> Path:
    value = os.environ.get(name, "").strip()
    return (Path(value).expanduser() if value else Path(default)).resolve()


def _default_campaign_root(workspace: Path) -> Path:
    here = SCRIPT.parents[1]
    if (here / "campaign-config.json").is_file() and (here / "v5-launch.json").is_file():
        return here
    return workspace / DEFAULT_CAMPAIGN


WORKSPACE = _env_path("BLACKTHINK_WORKSPACE", SCRIPT.parents[2])
ROOT = _env_path("BLACKTHINK_N4_CAMPAIGN_ROOT", _default_campaign_root(WORKSPACE))
REPO = _env_path("BLACKTHINK_REPO_ROOT", WORKSPACE / "n4-25m-boost-sync")
TOOLS = REPO / "tools"
# The pinned tools directory must take precedence over any same-named module
# elsewhere on sys.path; establish this before any project import happens.
while str(TOOLS) in sys.path:
    sys.path.remove(str(TOOLS))
sys.path.insert(0, str(TOOLS))
AUTO = ROOT / "automation"

PINNED_TOOLS = _env_path("BLACKTHINK_PINNED_TOOLS", r"C:\Users\astad\.codex\worktrees\blackthink-fast-export\blackthink\tools")
FINAL_ROOT = ROOT / "d2clean-v1"
FINAL_PACK = FINAL_ROOT / "pack"
PYTHON = WORKSPACE / "pytorch-v05-cu132" / "Scripts" / "python.exe"
ENGINE = WORKSPACE / "n4-fastgen-ryzen-2026-12-09" / "branch-builds" / "candidate-v5" / "blackthink.exe"
N3_NET = WORKSPACE / "blackthink-n4-production-2026-12-09" / "inputs" / "N3-best-verified.bnn"
RUNTIME = WORKSPACE / "llvm-mingw-20261202-ucrt-x86_64" / "bin"
LAUNCH_INFO = ROOT / "v5-launch.json"
MARKER = FINAL_ROOT / "campaign-complete.json"
LOCK = ROOT / ".n4-campaign.lock"
SUPERVISOR_LOCK = AUTO / "n4-python-supervisor.lock"
LOG = AUTO / "n4-python-supervisor.log"
BOT_STATE = WORKSPACE / "blackthink-publish" / "lichess" / "campaign-state.json"
BOT_STOP = WORKSPACE / "blackthink-publish" / "lichess" / "logs" / "supervisor.stop"
RUNNER = TOOLS / "n4_night_train.py"
# Keep the earlier failed preflight plan immutable; this output identity
# binds the corrected, hash-verified gate/runner code.
NIGHT_OUTPUT = ROOT / "milestones" / "25m-final" / "n4-night-run-2026-12-10-runtime-fix"
NIGHT_NET_NAME = "A2-mat-h256-scratch"
RUNTIME_DLLS = ("libc++.dll", "libunwind.dll")
STRENGTH_MODES = (
    ("fixed-100k-nodes", ["--nodes", "100000"]),
    ("3plus003", ["--tc", "3+0.03"]),
)
EXPECTED_GATES = frozenset({
    "D1_pack_verified_no_split_overlap",
    "D2_no_opening_position_in_train",
    "D3_labels_sane",
    "D4_weak_buckets_reported_not_failed",
    "D5_no_duplicates",
    "D6_side_to_move_balance",
})


def import_tool(name: str):
    """Import a project module and fail closed unless it came from the pinned TOOLS dir."""
    module = importlib.import_module(name)
    origin = Path(getattr(module, "__file__", "") or "").resolve()
    if origin.parent != TOOLS:
        raise ImportError(f"{name} resolved outside the pinned tools directory: {origin} (expected {TOOLS})")
    return module


def log(message: str) -> None:
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {message}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())


def sha(path: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def deploy_engine_runtime() -> None:
    """Place the exact LLVM-MinGW runtime beside all engines in this build dir.

    Windows resolves DLLs beside the executable before PATH, so UCI callers,
    trainers, supervisors, and SPRT subprocesses can launch the pinned engine
    even when they did not inherit this supervisor's PATH.
    """
    engine_dir = ENGINE.parent
    deployed = []
    for name in RUNTIME_DLLS:
        source = RUNTIME / name
        target = engine_dir / name
        if not source.is_file():
            raise RuntimeError(f"Pinned compiler runtime is missing: {source}")
        source_hash = sha(source)
        if target.exists():
            if sha(target) != source_hash:
                raise RuntimeError(f"Refusing to overwrite a different runtime DLL: {target}")
        else:
            shutil.copy2(source, target)
        deployed.append({"name": name, "sha256": source_hash, "path": str(target)})
    manifest = {
        "compiler": "LLVM-MinGW clang 23.1.7 x86_64-w64-windows-gnu",
        "toolchain": str(RUNTIME),
        "engine": str(ENGINE),
        "engine_sha256": sha(ENGINE),
        "runtime_dlls": deployed,
    }
    path = AUTO / "n4-engine-runtime.json"
    text = json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") != text:
        raise RuntimeError(f"Runtime manifest differs; refusing overwrite: {path}")
    if not path.exists():
        path.write_text(text, encoding="utf-8")
    log("ENGINE_RUNTIME_DEPLOYED " + ",".join(f"{item['name']}={item['sha256']}" for item in deployed))


def acquire_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    f = path.open("a+b")
    if os.name == "nt":
        import msvcrt

        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            f.close()
            return None
        return f
    import fcntl

    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def release_lock(f) -> None:
    if os.name == "nt":
        import msvcrt

        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    f.close()


def campaign_is_locked() -> bool:
    f = acquire_lock(LOCK)
    if f is None:
        return True
    release_lock(f)
    return False


def run_campaign_if_needed(env: dict[str, str]) -> None:
    if not MARKER.is_file():
        raise RuntimeError("Final D2-clean campaign marker is absent; no training will start")
    log("D2_CLEAN_CAMPAIGN_MARKER_PRESENT")


def build_verified_d2clean(env: dict[str, str]) -> None:
    """Derive a separate pack excluding all strength-opening prefixes; keep source pack intact."""
    if MARKER.is_file():
        return
    source_pack = ROOT / "pack"
    source_manifest_path = source_pack / "manifest.json"
    source_qc_path = ROOT / "dataqc.json"
    if not source_manifest_path.is_file() or not source_qc_path.is_file():
        raise RuntimeError("Source pack/QC is missing; final D2-clean pack cannot be derived")
    source_qc = json.loads(source_qc_path.read_text(encoding="utf-8"))
    if source_qc.get("all_gates_pass") is True:
        raise RuntimeError("Unexpected source gate state; stop and audit rather than silently derive")
    if source_qc.get("gates", {}).get("D2_no_opening_position_in_train") is not False:
        raise RuntimeError("Source QC failed for a reason other than the known D2 leakage")

    FINAL_ROOT.mkdir(parents=True, exist_ok=True)
    recovery_log = AUTO / "n4-dataqc-recovery.log"
    filter_script = AUTO / "n4_d2clean_pack.py"
    qc_script = AUTO / "n4_dataqc_chunked.py"
    verify_script = PINNED_TOOLS / "nnue_pack.py"
    sanity_script = PINNED_TOOLS / "n3_sanity.py"
    if not all(p.is_file() for p in (filter_script, qc_script, verify_script, sanity_script)):
        raise RuntimeError("D2-clean recovery tooling is incomplete")

    with recovery_log.open("a", encoding="utf-8") as f:
        log("DERIVING_SEPARATE_D2_CLEAN_PACK_FROM_IMMUTABLE_SOURCE")
        derived = subprocess.run(
            [str(PYTHON), str(filter_script), str(source_pack), str(FINAL_PACK)],
            cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, check=False,
        )
        if derived.returncode:
            raise RuntimeError(f"D2-clean pack derivation failed with exit {derived.returncode}; see {recovery_log}")
        verified = subprocess.run(
            [str(PYTHON), str(verify_script), "verify", "--pack", str(FINAL_PACK)],
            cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, check=False,
        )
        if verified.returncode:
            raise RuntimeError(f"D2-clean pack verification failed with exit {verified.returncode}; see {recovery_log}")
        dqc = subprocess.run(
            [str(PYTHON), str(qc_script), "--pack", str(FINAL_PACK), "--out", str(FINAL_ROOT / "dataqc"),
             "--repo", str(PINNED_TOOLS.parent)],
            cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, check=False,
        )
        if dqc.returncode:
            raise RuntimeError(f"D1-D6 did not pass on D2-clean pack (exit {dqc.returncode}); see {recovery_log}")
        sanity = subprocess.run(
            [str(PYTHON), str(sanity_script), "--pack", str(FINAL_PACK), "--out", str(FINAL_ROOT / "sanity.json")],
            cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, check=False,
        )
        if sanity.returncode:
            raise RuntimeError(f"N3 sanity failed with exit {sanity.returncode}; see {recovery_log}")

    qc = json.loads((FINAL_ROOT / "dataqc.json").read_text(encoding="utf-8"))
    sanity = json.loads((FINAL_ROOT / "sanity.json").read_text(encoding="utf-8"))
    manifest_path = FINAL_PACK / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = int(manifest["rows"]["train"]) + int(manifest["rows"]["validation"])
    if qc.get("all_gates_pass") is not True or len(qc.get("gates", {})) != 6 or not all(qc["gates"].values()):
        raise RuntimeError("D1-D6 failed; final N4 gate stays closed")
    if sanity.get("ok") is not True or sanity.get("problems"):
        raise RuntimeError("N3 sanity failed; final N4 gate stays closed")
    if manifest.get("label_source") != "own" or rows < 25_000_000:
        raise RuntimeError("D2-clean pack provenance or 25M threshold failed")

    source_config = json.loads((ROOT / "campaign-config.json").read_text(encoding="utf-8"))
    state_path = ROOT / "state" / "current-games.json"
    games = int(json.loads(state_path.read_text(encoding="utf-8"))["games"])
    config = {
        "campaign": "blackthink-n4-production-d2clean-derivative",
        "source_campaign_config_sha256": sha(ROOT / "campaign-config.json"),
        "source_pack_manifest_sha256": sha(source_manifest_path),
        "derived_pack_manifest_sha256": sha(manifest_path),
        "source_commit": source_config["source_commit"],
        "engine_sha256": source_config["engine_sha256"],
        "teacher_sha256": source_config["teacher_sha256"],
        "games": games,
        "target_positions": 25_000_000,
        "label_source": "own",
        "d2_clean_filter": manifest["derived_filter"],
    }
    config_path = FINAL_ROOT / "campaign-config.json"
    serialized = json.dumps(config, sort_keys=True, indent=2) + "\n"
    if config_path.exists() and config_path.read_text(encoding="utf-8") != serialized:
        raise RuntimeError("D2-clean campaign config changed; refusing overwrite")
    if not config_path.exists():
        config_path.write_text(serialized, encoding="utf-8")
    marker = {
        "campaign_config_sha256": sha(config_path),
        "packed_positions": rows,
        "games": games,
        "completed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "derived_from_source_pack_manifest_sha256": sha(source_manifest_path),
        "derived_pack_manifest_sha256": sha(manifest_path),
    }
    marker_text = json.dumps(marker, sort_keys=True, indent=2) + "\n"
    if MARKER.exists() and MARKER.read_text(encoding="utf-8") != marker_text:
        raise RuntimeError("Existing D2-clean campaign marker differs; refusing overwrite")
    if not MARKER.exists():
        MARKER.write_text(marker_text, encoding="utf-8")
    log(f"D2_CLEAN_GATES_PASS rows={rows}; source pack preserved; final marker verified")


def verify_quality_gate() -> dict:
    """Run every D1-D6 / N3-sanity / provenance check and return the gate record. Read-only."""
    qc_json = FINAL_ROOT / "dataqc.json"
    qc_md = FINAL_ROOT / "dataqc.md"
    manifest_path = FINAL_PACK / "manifest.json"
    sanity_path = FINAL_ROOT / "sanity.json"
    for path in (qc_json, qc_md, manifest_path, sanity_path, MARKER):
        if not path.is_file():
            raise RuntimeError(f"Missing final gate artifact: {path}")
    qc = json.loads(qc_json.read_text(encoding="utf-8"))
    gates = qc.get("gates", {})
    if qc.get("all_gates_pass") is not True or set(gates) != EXPECTED_GATES or not all(gates.values()):
        raise RuntimeError("Full production D1-D6 gates did not pass")
    if qc.get("label_source") != "own" or not re.search(
        r"all gates pass:\s*\**True\**", qc_md.read_text(encoding="utf-8"), re.IGNORECASE
    ):
        raise RuntimeError("QC label provenance or Markdown result did not pass")
    sanity = json.loads(sanity_path.read_text(encoding="utf-8"))
    if sanity.get("ok") is not True or sanity.get("problems"):
        raise RuntimeError("Full production N3-sanity failed")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("label_source") != "own" or manifest.get("teacher_manifest_sha256"):
        raise RuntimeError("Final pack is not bound to own labels")
    rows = int(manifest["rows"]["train"]) + int(manifest["rows"]["validation"])
    marker = json.loads(MARKER.read_text(encoding="utf-8"))
    if rows < 25_000_000 or int(marker.get("packed_positions", 0)) != rows:
        raise RuntimeError(f"Final pack count mismatch or shortfall: {rows}")
    return {
        "threshold_positions": 25_000_000,
        "actual_packed_positions": rows,
        "pack_manifest_sha256": sha(manifest_path),
        "d1_d6": "passed on immutable-source D2-clean derivative pack",
        "dataqc_sha256": sha(qc_json),
        "n3_sanity_sha256": sha(sanity_path),
        "qc_passed": True,
        "campaign_complete_sha256": sha(MARKER),
        "completed_utc": marker["completed_utc"],
    }


def write_quality_gate() -> Path:
    gate = verify_quality_gate()
    rows = gate["actual_packed_positions"]
    gate_path = FINAL_ROOT / "quality-gate.json"
    gate_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(gate, indent=2) + "\n"
    if gate_path.exists():
        if gate_path.read_text(encoding="utf-8") != serialized:
            raise RuntimeError("Existing final quality gate differs; refusing to overwrite it")
    else:
        tmp = gate_path.with_suffix(".json.tmp")
        tmp.write_text(serialized, encoding="utf-8")
        os.replace(tmp, gate_path)
    log(f"GATES_PASS rows={rows} manifest_sha256={gate['pack_manifest_sha256']}")
    return gate_path


def wait_gpu_idle() -> None:
    deadline = time.monotonic() + 12 * 3600
    idle_samples = 0
    while idle_samples < 3:
        if time.monotonic() >= deadline:
            raise TimeoutError("GPU did not become idle within 12 hours")
        status = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader"],
            capture_output=True, text=True, check=False,
        )
        apps = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"],
            capture_output=True, text=True, check=False,
        )
        try:
            samples = [
                [int(part.strip().split()[0]) for part in line.split(",")]
                for line in status.stdout.splitlines() if line.strip()
            ]
            # Windows WDDM reports the desktop, browser, and shell as GPU
            # processes even when CUDA is idle. Use sustained utilization and
            # device memory instead; the finished pilot used about 2.2 GiB,
            # while the idle desktop baseline measured about 1.0 GiB.
            # WDDM reports ordinary desktop C+G clients and brief display
            # bursts. Do not confuse those with a competing CUDA workload.
            workload_names = ("python", "torch", "train", "nnue", "cuda", "blackthink")
            active_workloads = [line for line in apps.stdout.splitlines()
                                if any(name in line.lower() for name in workload_names)]
            idle = (bool(samples) and all(len(row) == 2 and row[0] <= 10 and row[1] <= 1800 for row in samples)
                    and not active_workloads)
        except ValueError:
            samples, idle, active_workloads = [], False, ["GPU telemetry parse failure"]
        if status.returncode == 0 and apps.returncode == 0 and idle:
            idle_samples += 1
            log(f"GPU_IDLE sample={idle_samples} utilization_memory_mib={samples} workloads={active_workloads}")
        else:
            idle_samples = 0
            log(f"GPU_BUSY utilization_memory_mib={samples} workloads={active_workloads}")
        if idle_samples < 3:
            time.sleep(10)


def retry_pilot_export(env: dict[str, str]) -> None:
    pilot = ROOT / "milestones" / "05m" / "attempt-02-d2clean"
    run_dir = pilot / "training" / "A2-H128-teacher-widen"
    pack = pilot / "pack"
    checkpoint = run_dir / "best.pt"
    exporter = REPO / "tools" / "nnue_export.py"
    if not all(p.is_file() for p in (checkpoint, pack / "manifest.json", exporter, ENGINE)):
        log("PILOT_EXPORT_RECHECK_SKIPPED missing_input=true")
        return
    for attempt in (1, 2):
        net = run_dir / f"A2-H128-teacher-widen-recheck-{attempt}.bnn"
        report = run_dir / f"A2-H128-teacher-widen-recheck-{attempt}.json"
        if net.is_file() and report.is_file():
            prior = json.loads(report.read_text(encoding="utf-8"))
            if prior.get("file_sha256") == sha(net) and prior.get("engine_cross_check", {}).get("mismatches") == 0:
                log(f"PILOT_EXPORT_RECHECK_ALREADY_VERIFIED attempt={attempt} sha256={sha(net)}")
                return
            raise RuntimeError(f"Existing pilot export recheck is inconsistent; refusing to overwrite: {net}")
    log("PILOT_EXPORT_RECHECK_START after production generation and QC")
    for attempt in (1, 2):
        net = run_dir / f"A2-H128-teacher-widen-recheck-{attempt}.bnn"
        report = run_dir / f"A2-H128-teacher-widen-recheck-{attempt}.json"
        cmd = [str(PYTHON), str(exporter), "--run", str(run_dir), "--pack", str(pack),
               "--out", str(net), "--report", str(report), "--engine", str(ENGINE), "--checkpoint", "best.pt"]
        with (run_dir / "export-recheck.log").open("a", encoding="utf-8") as f:
            result = subprocess.run(cmd, cwd=REPO, env=env, stdout=f, stderr=subprocess.STDOUT, check=False)
        if result.returncode == 0 and report.is_file() and net.is_file():
            log(f"PILOT_EXPORT_RECHECK_PASSED attempt={attempt} sha256={sha(net)}")
            return
        log(f"PILOT_EXPORT_RECHECK_FAILED attempt={attempt} exit={result.returncode}; original checkpoint and export preserved")
        if attempt == 1:
            time.sleep(60)
    # This pilot is not the final training input; record its failure and continue
    # only if the independent final-pack gates and final N4 runner succeed.


def wait_for_bot_games_to_finish() -> None:
    """Honor the existing deferred graceful pause before CPU-heavy match tests."""
    if not BOT_STATE.is_file():
        log("BOT_STATE_NOT_FOUND; no local active-game monitor to wait on")
        return
    deadline = time.monotonic() + 24 * 3600
    while True:
        try:
            state = json.loads(BOT_STATE.read_text(encoding="utf-8"))
            active = len(state.get("in_flight", {}))
            pending = len(state.get("pending_challenges", {}))
        except (OSError, ValueError, TypeError) as exc:
            log(f"BOT_STATE_UNREADABLE; waiting without touching bot: {type(exc).__name__}")
            active, pending = -1, -1
        if active == 0 and pending == 0 and BOT_STOP.is_file():
            log("BOT_QUIET_AND_GRACEFULLY_PAUSED; CPU match tests may start")
            return
        if time.monotonic() >= deadline:
            raise TimeoutError("Lichess bot did not reach its existing graceful pause within 24 hours")
        log(f"WAITING_FOR_BOT_QUIET active_games={active} pending={pending} stop_requested={BOT_STOP.is_file()}")
        time.sleep(60)


def run_training(env: dict[str, str], gate_path: Path) -> None:
    runner = RUNNER
    if not runner.is_file() or not PYTHON.is_file() or not ENGINE.is_file() or not N3_NET.is_file():
        raise RuntimeError("N4 runner or pinned training input is missing")
    output = NIGHT_OUTPUT
    output.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(PYTHON), str(runner),
        "--pack", str(FINAL_PACK),
        "--quality-report", str(gate_path),
        "--engine", str(ENGINE),
        "--n3-net", str(N3_NET),
        "--out", str(output),
        "--execute", "--exclusive-resources",
    ]
    for attempt in range(1, 3):
        log(f"STARTING_N4_H256_KING_MATERIAL_QAT_40E attempt={attempt}")
        with (output / "supervisor-training.log").open("a", encoding="utf-8") as f:
            result = subprocess.run(cmd, cwd=REPO, env=env, stdout=f, stderr=subprocess.STDOUT, check=False)
        if result.returncode == 0:
            break
        log(f"N4_RUNNER_ERROR attempt={attempt} exit={result.returncode}; checkpoint-safe retry follows")
        if attempt == 2:
            raise RuntimeError(f"N4 training runner exited {result.returncode}; see {output / 'supervisor-training.log'}")
        time.sleep(120)
    run_report = output / "training" / "n3-run-report.json"
    net = output / "training" / f"{NIGHT_NET_NAME}.bnn"
    if not run_report.is_file() or not net.is_file():
        raise RuntimeError("N4 runner returned success without its exported network and run report")
    report = json.loads(run_report.read_text(encoding="utf-8"))
    if report.get("net_sha256") != sha(net):
        raise RuntimeError("N4 exported network checksum does not match the run report")
    log("N4_RUNNER_COMPLETED")
    wait_for_bot_games_to_finish()
    retry_pilot_export(env)
    run_strength_tests(env, net, output)


def run_strength_tests(env: dict[str, str], candidate_net: Path, output: Path) -> None:
    """Run resumable paired SPRTs sequentially after training/export, never alongside training."""
    sprt = REPO / "tools" / "sprt.py"
    openings = REPO / "tools" / "openings" / "balanced_8ply_confirm.txt"
    strength_dir = output / "strength-vs-n3"
    strength_dir.mkdir(parents=True, exist_ok=True)
    engine_preflight = import_tool("n4_boost_plan").engine_preflight

    threaded = engine_preflight(ENGINE, N3_NET)
    base_opts = ["--base-opt", "EvalFile=" + str(N3_NET), "--base-opt", "Hash=128"]
    candidate_opts = ["--cand-opt", "EvalFile=" + str(candidate_net), "--cand-opt", "Hash=128"]
    if threaded:
        base_opts += ["--base-opt", "Threads=1"]
        candidate_opts += ["--cand-opt", "Threads=1"]
    common = ["--candidate", str(ENGINE), "--baseline", str(ENGINE), *candidate_opts, *base_opts,
              "--openings", str(openings), "--concurrency", "1", "--max-pairs", "200",
              "--elo0", "0", "--elo1", "10", "--alpha", ".05", "--beta", ".05", "--min-pairs", "40"]
    for name, budget in STRENGTH_MODES:
        prefix = strength_dir / name
        command = [str(PYTHON), str(sprt), *common, *budget,
                   "--state", str(prefix.with_suffix(".jsonl")), "--pgn", str(prefix.with_suffix(".pgn"))]
        log(f"STARTING_N3_COMPARISON mode={name} max_pairs=200 resumable=true")
        for attempt in range(1, 3):
            with prefix.with_suffix(".log").open("a", encoding="utf-8") as f:
                result = subprocess.run(command, cwd=REPO, env=env, stdout=f, stderr=subprocess.STDOUT, check=False)
            if result.returncode == 0:
                log(f"N3_COMPARISON_FINISHED mode={name}")
                break
            log(f"N3_COMPARISON_ERROR mode={name} attempt={attempt} exit={result.returncode}")
            if attempt == 2:
                raise RuntimeError(f"N3 comparison failed for {name}; resumable state and PGN retained")
            time.sleep(60)


# --- Read-only safety modes -------------------------------------------------
# Neither mode may acquire a lock, write to the campaign/log, or start a
# subprocess. They only read files and import side-effect-free project modules.

def _runtime_status() -> list[str]:
    """Problems with the engine-side runtime DLLs, read-only."""
    problems = []
    for name in RUNTIME_DLLS:
        source, target = RUNTIME / name, ENGINE.parent / name
        if not source.is_file():
            problems.append(f"pinned compiler runtime missing: {source}")
        elif target.exists() and sha(target) != sha(source):
            problems.append(f"runtime DLL beside engine differs from pinned toolchain: {target}")
    return problems


def _training_complete() -> bool:
    """True when the night run's exported net matches its run report. Read-only."""
    report = NIGHT_OUTPUT / "training" / "n3-run-report.json"
    net = NIGHT_OUTPUT / "training" / f"{NIGHT_NET_NAME}.bnn"
    if not report.is_file() or not net.is_file():
        return False
    return json.loads(report.read_text(encoding="utf-8")).get("net_sha256") == sha(net)


def _frozen_plan_problems() -> list[str]:
    """Verify the night plan's frozen input hashes, as the runner will. Read-only."""
    plan_path = NIGHT_OUTPUT / "night-plan.json"
    if not plan_path.is_file():
        return []
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    problems = []
    for key, value in plan.get("files", {}).items():
        path = Path(value)
        if not path.is_file():
            problems.append(f"frozen night-plan input missing: {key} -> {path}")
        elif sha(path) != plan.get("sha256", {}).get(key):
            problems.append(f"frozen night-plan input changed: {key} -> {path}")
    runner = plan.get("files", {}).get("n4_night_train.py")
    if runner and Path(runner).resolve() != RUNNER.resolve():
        problems.append(f"night plan binds runner {runner}, but this supervisor would use {RUNNER}")
    return problems


def check_only() -> tuple[list[str], list[str]]:
    """Validate paths, imports and every gate without locks, writes or subprocesses.

    Returns (problems, notes). Any problem means normal mode must not start.
    """
    problems: list[str] = []
    notes = [f"campaign={ROOT}", f"repo={REPO}", f"tools={TOOLS}", f"workspace={WORKSPACE}"]
    for label, path in (("campaign root", ROOT), ("repo tools", TOOLS), ("N4 runner", RUNNER),
                        ("training Python", PYTHON), ("engine", ENGINE), ("N3 net", N3_NET),
                        ("compiler runtime", RUNTIME)):
        if not path.exists():
            problems.append(f"missing {label}: {path}")
    for module in ("n4_boost_plan", "n4_boost_execute", "audit_wdl_pack", "n4_make_recipes", "sprt"):
        try:
            import_tool(module)
        except Exception as exc:
            problems.append(f"import {module}: {type(exc).__name__}: {exc}")
    problems += _runtime_status()
    if MARKER.is_file():
        try:
            gate = verify_quality_gate()
        except Exception as exc:
            problems.append(f"D1-D6/N3-sanity gate: {type(exc).__name__}: {exc}")
        else:
            notes.append(f"gates D1-D6 + N3-sanity pass rows={gate['actual_packed_positions']}")
            gate_path = FINAL_ROOT / "quality-gate.json"
            if gate_path.exists() and gate_path.read_text(encoding="utf-8") != json.dumps(gate, indent=2) + "\n":
                problems.append(f"existing quality gate differs from verified evidence: {gate_path}")
    else:
        notes.append("D2-clean marker absent; normal mode would derive and gate a new pack first")
    try:
        problems += _frozen_plan_problems()
        notes.append("N4 training: " + ("verified complete; runner will skip retraining" if _training_complete()
                                         else "not complete; normal mode would train"))
    except Exception as exc:
        problems.append(f"night-run state unreadable: {type(exc).__name__}: {exc}")
    return problems, notes


def dry_run_plan() -> list[str]:
    """Describe what normal mode would do, step by step. Never executes anything."""
    steps = [f"acquire supervisor lock {SUPERVISOR_LOCK}"]
    steps.append(f"deploy runtime DLLs {', '.join(RUNTIME_DLLS)} beside {ENGINE.parent}"
                 + (" (refuses: mismatch)" if _runtime_status() else " (idempotent)"))
    if MARKER.is_file():
        steps.append("D2-clean marker present: skip pack derivation")
    else:
        steps.append(f"derive D2-clean pack {FINAL_PACK}; run pack verify, D1-D6 QC and N3-sanity")
    steps.append(f"verify D1-D6 + N3-sanity gate evidence; write/compare {FINAL_ROOT / 'quality-gate.json'}")
    steps.append("wait for 3 consecutive idle GPU samples (no competing trainer)")
    if _training_complete():
        steps.append(f"run {RUNNER.name} --execute: verified completed run detected, no retraining")
    else:
        steps.append(f"run {RUNNER.name} --execute into {NIGHT_OUTPUT} (N4 H256 QAT, up to 2 attempts)")
    steps.append("verify exported net checksum against run report")
    steps.append(f"wait for Lichess bot to be quiet and gracefully paused ({BOT_STOP.name})")
    steps.append("recheck pilot export (skips if already verified)")
    for name, _ in STRENGTH_MODES:
        state = NIGHT_OUTPUT / "strength-vs-n3" / f"{name}.jsonl"
        steps.append(f"SPRT vs N3 mode={name} (resumable" + (", state present)" if state.is_file() else ")"))
    return steps


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-only", action="store_true",
                      help="validate paths, imports and all gates; no locks, writes or subprocesses")
    mode.add_argument("--dry-run", action="store_true",
                      help="print the steps normal mode would take; no locks, writes or subprocesses")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.check_only or args.dry_run:
        # Read-only modes: handled before any lock, log write or subprocess.
        sys.dont_write_bytecode = True
        if args.dry_run:
            try:
                for number, step in enumerate(dry_run_plan(), 1):
                    print(f"DRY_RUN {number:02d} {step}", flush=True)
            except Exception as exc:
                print(f"DRY_RUN_ERROR {type(exc).__name__}: {exc}", flush=True)
                return 1
            print("DRY_RUN_COMPLETE; nothing was executed", flush=True)
            return 0
        problems, notes = check_only()
        for note in notes:
            print(f"CHECK_ONLY_NOTE {note}", flush=True)
        for problem in problems:
            print(f"CHECK_ONLY_PROBLEM {problem}", flush=True)
        print("CHECK_ONLY_PASSED" if not problems else f"CHECK_ONLY_FAILED problems={len(problems)}", flush=True)
        return 0 if not problems else 1

    lock = acquire_lock(SUPERVISOR_LOCK)
    if lock is None:
        print("SUPERVISOR_ALREADY_RUNNING; lock held, exiting", flush=True)
        return 0
    try:
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PATH"] = str(RUNTIME) + os.pathsep + env.get("PATH", "")
        log("SUPERVISOR_STARTED; no PowerShell policy changes")
        deploy_engine_runtime()
        build_verified_d2clean(env)
        run_campaign_if_needed(env)
        gate = write_quality_gate()
        wait_gpu_idle()
        run_training(env, gate)
        return 0
    except Exception as exc:
        log(f"SUPERVISOR_ERROR {type(exc).__name__}: {exc}")
        return 1
    finally:
        release_lock(lock)


if __name__ == "__main__":
    raise SystemExit(main())
