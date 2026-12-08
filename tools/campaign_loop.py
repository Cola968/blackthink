#!/usr/bin/env python3
"""Restart-safe, append-only controller for Blackthink NNUE campaigns.

This controller deliberately does not know how to generate, train, or test data.
It runs only explicit argv lists from a hash-bound campaign manifest, while the
underlying commands remain responsible for their documented resume semantics.
There is no clean/reset operation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def append_event(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    fd = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)


def repair_torn_tail(path: Path) -> None:
    """Drop only a non-newline-terminated final record, while holding the campaign lock."""
    if not path.exists():
        return
    data = path.read_bytes()
    if data and not data.endswith(b"\n"):
        last_newline = data.rfind(b"\n")
        with path.open("r+b") as f:
            f.truncate(last_newline + 1)
            f.flush()
            os.fsync(f.fileno())


def read_events(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    events: list[dict[str, Any]] = []
    raw_lines = path.read_bytes().splitlines(keepends=True)
    for line_no, raw in enumerate(raw_lines, 1):
        if not raw.endswith(b"\n"):
            # Only a final torn write is recoverable; it is ignored and retained.
            if line_no == len(raw_lines):
                break
            raise ValueError(f"truncated event log before final line {line_no}")
        line = raw.decode("utf-8")
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f"invalid event JSON at line {line_no}: {e}") from e
        if not isinstance(event, dict) or "event" not in event:
            raise ValueError(f"invalid event record at line {line_no}")
        events.append(event)
    return events


def artifact_records(base: Path, spec: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for entry in spec.get("artifacts", []):
        p = (base / entry["path"]).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"required artifact missing: {p}")
        out.append({"path": str(p), "bytes": p.stat().st_size, "sha256": sha256(p)})
    if not out:
        raise ValueError(f"stage {spec['id']} declares no verification artifacts")
    return out


def verify_completed(base: Path, events: list[dict[str, Any]], config_hash: str) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for e in events:
        if e.get("config_sha256") != config_hash:
            raise ValueError("campaign configuration hash differs from recorded state")
        if e["event"] in ("stage_started", "stage_failed", "stage_completed"):
            latest[e["stage"]] = e
    for stage, event in latest.items():
        if event["event"] != "stage_completed":
            continue
        for art in event["artifacts"]:
            p = Path(art["path"])
            if not p.is_file() or p.stat().st_size != art["bytes"] or sha256(p) != art["sha256"]:
                raise ValueError(f"completed-stage artifact changed: {p}")
    return latest


class ExclusiveLock:
    def __init__(self, path: Path, contents: str):
        self.path = path
        self.contents = contents
        self.fd: int | None = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.write(self.fd, self.contents.encode("utf-8"))
        os.fsync(self.fd)
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


def acquire_exclusive(path: Path, contents: str) -> ExclusiveLock:
    lock = ExclusiveLock(path, contents)
    lock.__enter__()
    return lock


def gpu_preflight() -> None:
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
            check=True, capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as e:
        raise RuntimeError(f"cannot verify that the GPU is idle: {e}") from e
    active = [line.strip() for line in r.stdout.splitlines() if line.strip() and line.strip().lower() not in {"n/a", "no running processes found"}]
    if active:
        raise RuntimeError(f"GPU already has compute process(es): {', '.join(active)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path, help="immutable campaign manifest JSON")
    ap.add_argument("action", choices=("status", "verify-only", "resume"))
    args = ap.parse_args()
    manifest_path = args.manifest.resolve()
    base = manifest_path.parent
    raw = manifest_path.read_bytes()
    config_hash = hashlib.sha256(raw).hexdigest()
    config = json.loads(raw)
    if not config.get("campaign_id") or not isinstance(config.get("stages"), list) or not config["stages"]:
        raise ValueError("manifest requires campaign_id and non-empty stages")
    ids = [s.get("id") for s in config["stages"]]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("stage ids must be unique non-empty strings")
    for s in config["stages"]:
        if not s.get("command") or not all(isinstance(x, str) for x in s["command"]):
            raise ValueError(f"stage {s.get('id')} requires an argv command list (no shell strings)")
        if s.get("restart_mode") not in {"resume", "idempotent"}:
            raise ValueError(f"stage {s['id']} must declare restart_mode=resume or idempotent")
        if s.get("resource", "cpu") not in {"cpu", "gpu"}:
            raise ValueError(f"stage {s['id']} resource must be cpu or gpu")

    event_path = base / "events.jsonl"
    events = read_events(event_path)
    latest = verify_completed(base, events, config_hash)
    if args.action == "status":
        print(json.dumps({"campaign_id": config["campaign_id"], "stages": latest}, indent=2))
        return 0
    if args.action == "verify-only":
        print(f"verified {sum(e.get('event') == 'stage_completed' for e in latest.values())} completed stage(s)")
        return 0

    lock = ExclusiveLock(base / "campaign.lock", f"pid={os.getpid()} started={time.time()}\n")
    with lock:
        # Re-read after acquiring the lock to close the status/run race.
        repair_torn_tail(event_path)
        events = read_events(event_path)
        latest = verify_completed(base, events, config_hash)
        logs = base / "logs"
        logs.mkdir(exist_ok=True)
        for index, stage in enumerate(config["stages"]):
            prior = latest.get(stage["id"])
            if prior and prior["event"] == "stage_completed":
                continue
            attempt = sum(1 for e in events if e.get("stage") == stage["id"] and e["event"] == "stage_started") + 1
            started = {
                "event": "stage_started", "campaign_id": config["campaign_id"],
                "config_sha256": config_hash, "stage": stage["id"], "index": index,
                "attempt": attempt, "command": stage["command"],
                "cwd": str((base / stage.get("cwd", ".")).resolve()),
                "resource": stage.get("resource", "cpu"), "time": time.time(),
            }
            append_event(event_path, started)
            events.append(started)
            log_path = logs / f"{index:02d}-{stage['id']}-attempt{attempt}.log"
            cwd = Path(started["cwd"])
            cwd.mkdir(parents=True, exist_ok=True)
            gpu_lock = None
            try:
                if stage.get("resource", "cpu") == "gpu":
                    gpu_preflight()
                    lock_path = Path(config.get("gpu_lock_path", str(base.parent / "blackthink-gpu.lock")))
                    gpu_lock = acquire_exclusive(lock_path.resolve(), f"campaign={config['campaign_id']} pid={os.getpid()}\n")
                    # Check again after taking the shared lock.
                    gpu_preflight()
                with log_path.open("ab") as log:
                    log.write((json.dumps(started, sort_keys=True) + "\n").encode())
                    log.flush()
                    proc = subprocess.run(stage["command"], cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=False)
                if proc.returncode != 0:
                    raise subprocess.CalledProcessError(proc.returncode, stage["command"])
                artifacts = artifact_records(base, stage)
                done = {"event": "stage_completed", "campaign_id": config["campaign_id"],
                        "config_sha256": config_hash, "stage": stage["id"], "attempt": attempt,
                        "returncode": 0, "time": time.time(), "log": str(log_path.resolve()),
                        "artifacts": artifacts}
                append_event(event_path, done)
                events.append(done)
                latest[stage["id"]] = done
                print(f"completed {stage['id']} ({len(artifacts)} artifact(s))", flush=True)
            except Exception as e:
                failed = {"event": "stage_failed", "campaign_id": config["campaign_id"],
                          "config_sha256": config_hash, "stage": stage["id"], "attempt": attempt,
                          "error": f"{type(e).__name__}: {e}", "time": time.time(),
                          "log": str(log_path.resolve())}
                append_event(event_path, failed)
                raise
            finally:
                if gpu_lock is not None:
                    gpu_lock.__exit__(None, None, None)
    print("campaign complete")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"campaign-loop error: {exc}", file=sys.stderr)
        raise SystemExit(2)
