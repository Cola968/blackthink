#!/usr/bin/env python3
"""Wait for the coordinator's explicit Gen6-QC CPU handoff, then run one A5/C4 SPRT.

This monitor never creates or edits the scheduler's PAUSE/CODEX_WINDOW controls
until the test has exited and cpu_window.json still identifies this exact Codex
window. It does not kill or inspect unrelated processes. The coordinator remains
the CPU scheduler. Logs, a manifest, and SPRT's fsynced pair-state support resume.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import msvcrt
except ImportError:  # pragma: no cover - this is a Windows-only campaign helper
    msvcrt = None


ENGINE_REL = Path("n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe")
A5_REL = Path("gen2-run/champions/h512-a5.bnn")
C4_REL = Path("gen2-run/h512-c4.bnn")
OPENINGS_REL = Path("blackthink-n4-rapid-iteration/tools/openings/balanced_8ply_confirm.txt")
PYTHON_REL = Path("pytorch-v05-cu132/Scripts/python.exe")
RUNNER_REL = Path("blackthink-n4-rapid-iteration/tools/sprt.py")
EXPECTED = {
    "engine": "d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58",
    "a5": "9d1bf0e58a224f9d66883c68adb0df523a7f3b4c6f2f39495f49e2d3488d5b67",
    "c4": "94824f5d7e8322acb3deed78493249f14282961e67a72bb67243c117df7796a7",
    "openings": "fce7cfa7d44c71b28a00b2458cb55ae27310b324aff7daeb96614541c27d62cf",
}
TASK_NEEDLE = "a5 confirmation"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temp, path)


def log(path: Path, message: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}\n")
        f.flush()
        os.fsync(f.fileno())


def acquire_lock(path: Path):
    if msvcrt is None:
        raise RuntimeError("The campaign monitor is Windows-only")
    path.parent.mkdir(parents=True, exist_ok=True)
    f = path.open("a+b")
    f.seek(0, os.SEEK_END)
    if f.tell() == 0:
        f.write(b"\0")
        f.flush()
    f.seek(0)
    try:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        return None
    return f


def readiness(work: Path) -> tuple[bool, str, dict[str, Any] | None]:
    auto = work / "gen2-run/auto"
    window = load_json(auto / "cpu_window.json")
    state = load_json(auto / "state.json")
    has_pause = (auto / "PAUSE").is_file()
    has_window_marker = (auto / "CODEX_WINDOW").is_file()
    if not window or window.get("owner") != "codex":
        return False, "WAIT: cpu_window.json owner is not codex", None
    task = str(window.get("task", "")).casefold()
    if TASK_NEEDLE not in task:
        return False, f"WAIT: scheduler task is not the reserved A5 confirmation ({task!r})", None
    if not (has_pause and has_window_marker):
        return False, "WAIT: scheduler has not published both PAUSE and CODEX_WINDOW", None
    if not state or state.get("paused") is not True or state.get("child"):
        return False, "WAIT: orchestrator is not parked with no active child", None
    updated = window.get("updated")
    try:
        age = (datetime.now() - datetime.strptime(updated, "%Y-%m-%d %H:%M:%S")).total_seconds()
    except (TypeError, ValueError):
        return False, "WAIT: CPU ownership timestamp is absent or malformed", None
    # The scheduler writes this ownership record once when granting the bounded
    # window; it is not a heartbeat. Its own max_seconds field bounds its age.
    ttl = max(4500, int(window.get("max_seconds") or 0)) + 60
    if age < -30 or age > ttl:
        return False, f"WAIT: CPU ownership record is stale ({age:.0f}s > {ttl}s)", None
    return True, "READY: coordinator explicitly assigned Codex the paused CPU slot", window


def verify_artifacts(work: Path) -> dict[str, str]:
    paths = {
        "engine": work / ENGINE_REL,
        "a5": work / A5_REL,
        "c4": work / C4_REL,
        "openings": work / OPENINGS_REL,
    }
    actual: dict[str, str] = {}
    for name, path in paths.items():
        if not path.is_file():
            raise RuntimeError(f"required pinned artifact is missing: {path}")
        actual[name] = sha256(path)
        if actual[name] != EXPECTED[name]:
            raise RuntimeError(f"{name} SHA-256 mismatch: expected {EXPECTED[name]}, got {actual[name]}")
    return actual


def uci_preflight(engine: Path, a5: Path, c4: Path) -> None:
    for label, net in (("A5", a5), ("C4", c4)):
        commands = (
            "uci\n"
            "setoption name Threads value 1\n"
            "setoption name Hash value 64\n"
            "setoption name Move Overhead value 0\n"
            "setoption name OwnBook value false\n"
            f"setoption name EvalFile value {net}\n"
            "isready\nquit\n"
        )
        p = subprocess.run([str(engine)], input=commands, text=True, capture_output=True, timeout=45)
        output = p.stdout + p.stderr
        if p.returncode != 0 or "uciok" not in output or "readyok" not in output:
            raise RuntimeError(f"{label} UCI preflight failed (exit {p.returncode}): {output[-1000:]}")
        if "EvalFile loaded: hidden 512" not in output or "EvalFile rejected" in output:
            raise RuntimeError(f"{label} network load was not confirmed: {output[-1000:]}")
        for required in ("option name Threads ", "option name Hash ", "option name Move Overhead ", "option name EvalFile "):
            if required not in output:
                raise RuntimeError(f"{label} UCI option missing: {required}")


def state_has_any_records(path: Path) -> bool:
    try:
        return any(line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    except FileNotFoundError:
        return False


def run_test(work: Path, run_dir: Path, manifest_path: Path, report: dict[str, Any], max_runtime: int) -> int:
    engine = work / ENGINE_REL
    a5 = work / A5_REL
    c4 = work / C4_REL
    python = work / PYTHON_REL
    runner = work / RUNNER_REL
    openings = work / OPENINGS_REL
    if not python.is_file() or not runner.is_file():
        raise RuntimeError("the pinned Python interpreter or SPRT runner is missing")

    state_path = run_dir / "codex-a5-vs-c4-confirm.jsonl"
    pgn_path = run_dir / "codex-a5-vs-c4-confirm.pgn"
    log_path = run_dir / "codex-a5-vs-c4-confirm.log"
    existing = load_json(manifest_path)
    if existing:
        if existing.get("inputs") != report["inputs"]:
            raise RuntimeError("resume manifest hashes differ; refusing to reuse this SPRT state")
        if existing.get("status") == "COMPLETED":
            log(run_dir / "codex-a5-handoff-watch.log", "A5 confirmation already COMPLETED; no duplicate start")
            return 0
        if existing.get("status") == "STARTING" and not existing.get("runner_pid"):
            raise RuntimeError("a prior launch is ambiguous (STARTING without PID); refusing a possible duplicate")
        if existing.get("status") in ("STARTING", "RUNNING") and existing.get("runner_pid"):
            try:
                os.kill(int(existing["runner_pid"]), 0)
                raise RuntimeError(f"recorded runner PID {existing['runner_pid']} still exists; refusing duplicate start")
            except OSError:
                existing["status"] = "RESUMABLE"
    elif state_has_any_records(state_path) or pgn_path.exists():
        raise RuntimeError("unmanifested prior A5 result files exist; refusing to overwrite or double-count")

    uci_preflight(engine, a5, c4)
    log(run_dir / "codex-a5-handoff-watch.log", "UCI preflight passed for H512-A5 and H512-C4")
    manifest = existing or {"schema": 1, "inputs": report["inputs"], "attempts": 0}
    manifest["status"] = "STARTING"
    manifest["updated"] = datetime.now().astimezone().isoformat(timespec="seconds")
    manifest["attempts"] = int(manifest.get("attempts", 0)) + 1
    write_json(manifest_path, manifest)

    cmd = [
        str(python), str(runner), "--candidate", str(engine), "--baseline", str(engine),
        "--cand-opt", f"EvalFile={a5}", "--base-opt", f"EvalFile={c4}",
        "--cand-opt", "Threads=1", "--base-opt", "Threads=1",
        "--cand-opt", "Hash=64", "--base-opt", "Hash=64",
        "--cand-opt", "Move Overhead=0", "--base-opt", "Move Overhead=0",
        "--cand-opt", "OwnBook=false", "--base-opt", "OwnBook=false",
        "--tc", "3+0.03", "--openings", str(openings), "--concurrency", "8",
        "--max-pairs", "300", "--min-pairs", "60", "--elo0", "0", "--elo1", "15",
        "--alpha", "0.05", "--beta", "0.05", "--claim-draw",
        "--state", str(state_path), "--pgn", str(pgn_path),
    ]
    run_dir.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as out:
        out.write("\n$ " + subprocess.list2cmdline(cmd) + "\n")
        out.flush()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        proc = subprocess.Popen(cmd, cwd=work / "blackthink-n4-rapid-iteration", stdout=out,
                                stderr=subprocess.STDOUT, creationflags=flags)
        manifest["status"] = "RUNNING"
        manifest["runner_pid"] = proc.pid
        manifest["runner_started"] = datetime.now().astimezone().isoformat(timespec="seconds")
        write_json(manifest_path, manifest)
        log(run_dir / "codex-a5-handoff-watch.log", f"started sole A5-vs-C4 runner pid={proc.pid}")
        try:
            rc = proc.wait(timeout=max_runtime)
        except subprocess.TimeoutExpired:
            manifest["status"] = "WINDOW_LIMIT_REACHED_RUNNER_STILL_ACTIVE"
            manifest["note"] = "Do not start another CPU job or release controls while this runner is active. Manual scheduler coordination required."
            write_json(manifest_path, manifest)
            log(run_dir / "codex-a5-handoff-watch.log", f"runner still active after {max_runtime}s; controls retained; no kill issued")
            return 2

    text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    if rc == 0:
        if "ordered-replay: H1 accepted" in text:
            verdict = "H1"
        elif "ordered-replay: H0 accepted" in text:
            verdict = "H0"
        elif "INCONCLUSIVE" in text or "final:" in text:
            verdict = "INCONCLUSIVE"
        else:
            verdict = "EXIT_0_NO_VERDICT"
        manifest.update(status="COMPLETED", runner_exit=rc, verdict=verdict,
                        completed=datetime.now().astimezone().isoformat(timespec="seconds"))
    else:
        manifest.update(status="FAILED_RESUMABLE", runner_exit=rc,
                        completed=datetime.now().astimezone().isoformat(timespec="seconds"))
    write_json(manifest_path, manifest)
    return rc


def release_own_window(work: Path, log_path: Path) -> bool:
    auto = work / "gen2-run/auto"
    w = load_json(auto / "cpu_window.json")
    state = load_json(auto / "state.json")
    if not w or w.get("owner") != "codex" or TASK_NEEDLE not in str(w.get("task", "")).casefold():
        log(log_path, "release skipped: cpu_window.json no longer names this Codex A5 task")
        return False
    if not state or state.get("child") or state.get("paused") is not True:
        log(log_path, "release skipped: orchestrator is not parked with no active child")
        return False
    # This is Codex's own bounded-window release, explicitly specified by codex_window.py.
    for name in ("PAUSE", "CODEX_WINDOW"):
        path = auto / name
        if path.is_file():
            path.unlink()
    log(log_path, "removed only this completed Codex window's PAUSE and CODEX_WINDOW controls")
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        current = load_json(auto / "cpu_window.json")
        if current and current.get("owner") == "free":
            log(log_path, "scheduler confirmed cpu_window owner=free")
            return True
        time.sleep(2)
    log(log_path, "scheduler has not confirmed owner=free within 120s; no further control files touched")
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--work-root", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--max-wait-hours", type=float, default=8.0)
    ap.add_argument("--poll-seconds", type=int, default=15)
    ap.add_argument("--runner-max-seconds", type=int, default=3900)
    ap.add_argument("--check-once", action="store_true", help="report current readiness and exit without starting anything")
    args = ap.parse_args()
    work = args.work_root.resolve()
    auto = work / "gen2-run/auto"
    run_dir = work / "gen2-run/sprt"
    local_dir = Path(__file__).resolve().parent
    local_log = local_dir / "monitor_a5_handoff.log"
    lock = acquire_lock(local_dir / "monitor_a5_handoff.lock")
    if lock is None:
        print("another Codex A5 handoff monitor already owns the singleton lock")
        return 0
    try:
        ready, message, window = readiness(work)
        print(message)
        if args.check_once:
            return 0 if ready else 3
        log(local_log, f"monitor active; initial readiness: {message}")
        deadline = time.monotonic() + max(0.0, args.max_wait_hours) * 3600
        while not ready and time.monotonic() < deadline:
            time.sleep(max(5, args.poll_seconds))
            ready, message, window = readiness(work)
            log(local_log, message)
        if not ready:
            log(local_log, "bounded wait expired; no engine started")
            return 4
        inputs = verify_artifacts(work)
        manifest_path = run_dir / "codex-a5-vs-c4-confirm.watch.json"
        report = {"handoff": window, "inputs": inputs,
                  "claim_draw": True, "tc": "3+0.03", "threads": 1, "hash_mb": 64,
                  "openings_sha256": EXPECTED["openings"], "max_pairs": 300}
        write_json(local_dir / "monitor_a5_handoff.ready.json", report)
        log(local_log, "handoff confirmed; pinned artifact hashes verified; UCI/test preflight begins")
        rc = 1
        for attempt in range(3):
            rc = run_test(work, run_dir, manifest_path, report, args.runner_max_seconds)
            manifest = load_json(manifest_path) or {}
            if rc == 2 or manifest.get("status") == "WINDOW_LIMIT_REACHED_RUNNER_STILL_ACTIVE":
                # Never kill the runner or return the CPU while it is still active.
                return 2
            if manifest.get("status") == "COMPLETED":
                # run_test returned only after the child exited; release this own bounded window.
                release_own_window(work, local_log)
                return rc
            if manifest.get("status") != "FAILED_RESUMABLE":
                return rc
            ready, message, _ = readiness(work)
            if attempt < 2 and ready:
                log(local_log, f"runner exited {rc}; retry {attempt + 2}/3 will resume from fsynced SPRT state")
                time.sleep(10)
                continue
            manifest["status"] = "FAILED_AFTER_RETRIES"
            manifest["retry_limit"] = 3
            write_json(manifest_path, manifest)
            log(local_log, f"runner failed after bounded retries; handoff readiness={message}")
            release_own_window(work, local_log)
            return rc
        return rc
    except Exception as exc:
        log(local_log, f"BLOCKED: {type(exc).__name__}: {exc}")
        print(f"BLOCKED: {type(exc).__name__}: {exc}")
        return 5
    finally:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        lock.close()


if __name__ == "__main__":
    raise SystemExit(main())

