#!/usr/bin/env python3
"""Restart-safe N4 milestone daemon for the owner's local campaign.

It observes only completed game-stat sidecars, snapshots a contiguous immutable
prefix with hardlinks, and materializes cumulative 5M-position packs in isolated
directories. D1-D6 and N3 sanity must pass before any GPU work. GPU recipes run
serially and use the repository's Q3/engine cross-check. Pairwise SPRTs are
restartable; no candidate becomes a teacher unless both the node and time tests
accept H1. The frozen production campaign and its source records are never edited.
"""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from n4_campaign import atomic_text, campaign_lock

TOOL_DIR = Path(__file__).resolve().parent
GIB = 1024 ** 3
GAME_RE = re.compile(r"^(\d+)\.json$")
ARMS = ("A2-H128-teacher-widen", "A2-H128-teacher-widen-lr3e-4", "A1-H128-scratch",
        "A2-H128-king-scratch", "A2-H128-material-scratch", "A2-H256-scratch", "A2-H512-scratch")
FILE_LIST_DIRECTORY = 0x0001
FILE_SHARE_READ = 0x0001
FILE_SHARE_WRITE = 0x0002
FILE_SHARE_DELETE = 0x0004
OPEN_EXISTING = 3
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
FILE_NOTIFY_CHANGE_FILE_NAME = 0x00000001
FILE_ACTION_ADDED = 1
FILE_ACTION_MODIFIED = 3
FILE_ACTION_RENAMED_NEW_NAME = 5
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def atomic_json(path, obj):
    atomic_text(path, json.dumps(obj, sort_keys=True, indent=2) + "\n")


def parse_notifications(data):
    """Return numeric stat indices from a ReadDirectoryChangesW result buffer."""
    found = []
    off = 0
    while off + 12 <= len(data):
        next_off, action, name_len = int.from_bytes(data[off:off+4], "little"), int.from_bytes(data[off+4:off+8], "little"), int.from_bytes(data[off+8:off+12], "little")
        end = off + 12 + name_len
        if end > len(data):
            raise ValueError("truncated FILE_NOTIFY_INFORMATION filename")
        name = data[off+12:end].decode("utf-16le")
        if action in (FILE_ACTION_ADDED, FILE_ACTION_MODIFIED, FILE_ACTION_RENAMED_NEW_NAME):
            match = GAME_RE.fullmatch(name)
            if match:
                found.append(int(match.group(1)))
        if next_off == 0:
            break
        if next_off < 12 or off + next_off > len(data):
            raise ValueError("invalid FILE_NOTIFY_INFORMATION offset")
        off += next_off
    return found


def scan_prefix(stats_dir):
    """One restart reconciliation: find the contiguous prefix of completed sidecars."""
    present = set()
    for entry in os.scandir(stats_dir):
        if not entry.is_file():
            continue
        match = GAME_RE.fullmatch(entry.name)
        if match:
            present.add(int(match.group(1)))
    prefix = 0
    while prefix in present:
        prefix += 1
    return prefix


def estimated_games(target_positions, rows_per_game=22.72, margin=1.15):
    if target_positions <= 0 or rows_per_game <= 0 or margin < 1:
        raise ValueError("invalid milestone estimate inputs")
    return math.ceil(target_positions / rows_per_game * margin)


class PrefixState:
    def __init__(self, initial):
        self.lock = threading.Lock()
        self.prefix = initial
        self.pending = set()
        self.changed = threading.Event()

    def add(self, indices):
        with self.lock:
            for idx in indices:
                if idx >= self.prefix:
                    self.pending.add(idx)
            while self.prefix in self.pending:
                self.pending.remove(self.prefix)
                self.prefix += 1
            if indices:
                self.changed.set()

    def get(self):
        with self.lock:
            return self.prefix

    def reconcile(self, stats_dir):
        prefix = scan_prefix(stats_dir)
        with self.lock:
            self.prefix = max(self.prefix, prefix)
            self.pending = {x for x in self.pending if x >= self.prefix}
            while self.prefix in self.pending:
                self.pending.remove(self.prefix)
                self.prefix += 1
            self.changed.set()


class WindowsStatsWatcher:
    """Blocking native filename watcher. It does not rescan on normal events."""
    def __init__(self, path):
        if os.name != "nt":
            raise RuntimeError("the campaign watcher is Windows-only")
        self.path = Path(path)
        k = ctypes.windll.kernel32
        k.CreateFileW.restype = wintypes.HANDLE
        k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                  wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        self.handle = k.CreateFileW(str(self.path), FILE_LIST_DIRECTORY,
                                    FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                                    None, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, None)
        if self.handle == INVALID_HANDLE_VALUE:
            raise ctypes.WinError()
        self.kernel = k

    def read(self):
        buf = ctypes.create_string_buffer(1 << 20)
        n = wintypes.DWORD()
        ok = self.kernel.ReadDirectoryChangesW(self.handle, buf, len(buf), False,
                                               FILE_NOTIFY_CHANGE_FILE_NAME, ctypes.byref(n), None, None)
        if not ok:
            raise ctypes.WinError()
        if not n.value:  # buffer overflow; caller performs one reconciliation scan
            return None
        return parse_notifications(buf.raw[:n.value])

    def cancel(self):
        if self.handle and self.handle != INVALID_HANDLE_VALUE:
            self.kernel.CancelIoEx(self.handle, None)

    def close(self):
        if self.handle and self.handle != INVALID_HANDLE_VALUE:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


def config_load(path):
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    required = ("repo", "campaign_root", "python", "engine", "native", "teacher", "n3_checkpoint",
                "exclude_openings", "source_commit", "runtime_dir", "openings")
    missing = [k for k in required if k not in cfg]
    if missing:
        raise ValueError(f"missing automation config keys: {missing}")
    for key in ("repo", "campaign_root", "python", "engine", "native", "teacher", "n3_checkpoint",
                "exclude_openings", "runtime_dir", "openings"):
        cfg[key] = str(Path(cfg[key]).resolve())
    if not re.fullmatch(r"[0-9a-f]{40}", cfg["source_commit"]):
        raise ValueError("source_commit must be a full lowercase Git SHA")
    cfg.setdefault("target_positions", 25_000_000)
    cfg.setdefault("milestone_positions", 5_000_000)
    cfg.setdefault("rows_per_game", 22.72)
    cfg.setdefault("game_margin", 1.15)
    cfg.setdefault("export_workers", 2)
    cfg.setdefault("training_epochs", 40)
    cfg.setdefault("training_batch", 16384)
    cfg.setdefault("training_shard_limit", 0)
    cfg.setdefault("max_pairs", 400)
    cfg.setdefault("sprt_elo0", 0.0)
    cfg.setdefault("sprt_elo1", 20.0)
    cfg.setdefault("sprt_alpha", 0.05)
    cfg.setdefault("sprt_beta", 0.05)
    cfg.setdefault("sprt_concurrency", 1)
    cfg.setdefault("check_interval_seconds", 300)
    return cfg


def freeze_config(cfg, config_path):
    for key in ("engine", "native", "teacher", "n3_checkpoint", "exclude_openings", "openings"):
        if not Path(cfg[key]).is_file():
            raise FileNotFoundError(cfg[key])
    for key in ("repo", "campaign_root", "runtime_dir"):
        if not Path(cfg[key]).exists():
            raise FileNotFoundError(cfg[key])
    expected_engine = cfg.get("engine_sha256")
    if expected_engine and sha256(cfg["engine"]) != expected_engine:
        raise ValueError("engine hash differs from frozen automation config")
    frozen = dict(cfg)
    frozen["automation_config_sha256"] = sha256(config_path)
    frozen["input_hashes"] = {key: sha256(cfg[key]) for key in
                               ("engine", "native", "teacher", "n3_checkpoint", "exclude_openings", "openings")}
    return frozen


def campaign_command(cfg):
    root = Path(cfg["campaign_root"])
    return [cfg["python"], str(Path(cfg["repo"]) / "tools" / "n4_campaign.py"),
            "--root", str(root), "--teacher", cfg["teacher"], "--engine", cfg["engine"],
            "--native", cfg["native"], "--source-commit", cfg["source_commit"],
            "--exclude-openings", cfg["exclude_openings"], "--games", "1150000",
            "--target-positions", str(cfg["target_positions"]), "--workers", "8",
            "--nodes", "4000", "--fast-nodes", "400", "--seed", "4242004",
            "--hash-mb", "16", "--random-plies", "8", "--sample-every", "3"]


def campaign_lock_available(path):
    """Probe the existing OS lock without unlinking or changing campaign data."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                return False
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            return True
        import fcntl
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        return True


def hardlink_prefix(data_root, snapshot, count):
    """Create an immutable indexed snapshot. Source files are only opened as hardlink targets."""
    data_root, snapshot = Path(data_root), Path(snapshot)
    snapshot.mkdir(parents=True, exist_ok=False)
    (snapshot / "games").mkdir()
    for name in ("config.json", "native.json"):
        src = data_root / name
        if not src.is_file():
            raise FileNotFoundError(src)
        os.link(src, snapshot / name)
    for idx in range(count):
        src = data_root / "games" / f"{idx:09d}.json"
        if not src.is_file():
            raise FileNotFoundError(f"incomplete contiguous game prefix at {idx}")
        os.link(src, snapshot / "games" / src.name)


def valid_snapshot(snapshot, count):
    snapshot = Path(snapshot)
    return ((snapshot / "config.json").is_file() and (snapshot / "native.json").is_file() and
            all((snapshot / "games" / f"{i:09d}.json").is_file() for i in range(count)))


def remove_tree(path):
    import shutil
    shutil.rmtree(path, ignore_errors=True)


def verified_or_rebuild(command, output, verifier, repo, log_path):
    """Keep a derived artifact only if its own verifier accepts it; raw campaign data is never touched."""
    output = Path(output)
    if output.exists():
        try:
            run_logged(verifier, repo, log_path)
            return False
        except Exception:
            remove_tree(output)
    run_logged(command, repo, log_path)
    run_logged(verifier, repo, log_path)
    return True


def run_logged(cmd, cwd, log_path, env=None):
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8", buffering=1) as log:
        log.write("$ " + subprocess.list2cmdline([str(x) for x in cmd]) + "\n")
        log.flush()
        p = subprocess.Popen([str(x) for x in cmd], cwd=cwd, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
        for line in p.stdout:
            log.write(line)
        rc = p.wait()
        log.flush()
        os.fsync(log.fileno())
    if rc:
        raise RuntimeError(f"stage failed ({rc}): {cmd[1] if len(cmd)>1 else cmd[0]}; see {log_path}")


def verify_dataset_count(pack_dir):
    m = json.loads((Path(pack_dir) / "manifest.json").read_text(encoding="utf-8"))
    rows = int(m["rows"]["train"]) + int(m["rows"]["validation"])
    return rows, sha256(Path(pack_dir) / "manifest.json")


def materialize_milestone(cfg, frozen, games, threshold, attempt):
    repo, root = Path(cfg["repo"]), Path(cfg["campaign_root"])
    milestone = root / "milestones" / f"{threshold // 1_000_000:02d}m" / f"attempt-{attempt:02d}"
    milestone.mkdir(parents=True, exist_ok=True)
    source, output = milestone / "source", milestone / "set"
    pack, qc_prefix = milestone / "pack", milestone / "dataqc"
    log = milestone / "pipeline.log"
    if not source.exists() or not valid_snapshot(source, games):
        if source.exists():
            remove_tree(source)
        hardlink_prefix(root / "data", source, games)
        atomic_json(milestone / "snapshot.json", {
            "game_prefix": games,
            "source_config_sha256": sha256(root / "data" / "config.json"),
            "native_provenance_sha256": sha256(root / "data" / "native.json"),
            "campaign_automation_config_sha256": frozen["automation_config_sha256"],
        })
    export_rebuilt = verified_or_rebuild(
        [cfg["python"], str(repo / "tools" / "nnue_data.py"), "export", "--source", str(source), "--out", str(output),
         "--seed", "0", "--validation-percent", "10", "--shards", "32", "--workers", str(cfg["export_workers"]),
         "--exclude-openings", cfg["exclude_openings"]],
        output, [cfg["python"], str(repo / "tools" / "nnue_data.py"), "verify", "--dataset", str(output)], repo, log)
    if export_rebuilt and pack.exists():
        remove_tree(pack)
    verified_or_rebuild(
        [cfg["python"], str(repo / "tools" / "nnue_pack.py"), "pack", "--dataset", str(output), "--out", str(pack)],
        pack, [cfg["python"], str(repo / "tools" / "nnue_pack.py"), "verify", "--pack", str(pack)], repo, log)
    rows, pack_sha = verify_dataset_count(pack)
    run_logged([cfg["python"], str(repo / "tools" / "nnue_dataqc.py"), "--pack", str(pack), "--out", str(qc_prefix), "--repo", str(repo)], repo, log)
    qc_json = qc_prefix.with_suffix(".json")
    qc = json.loads(qc_json.read_text(encoding="utf-8"))
    if not qc.get("all_gates_pass"):
        raise RuntimeError(f"D1-D6 failed at {threshold}: {qc.get('gates')}")
    run_logged([cfg["python"], str(repo / "tools" / "n3_sanity.py"), "--pack", str(pack), "--out", str(milestone / "sanity.json")], repo, log)
    report = {"threshold_positions": threshold, "actual_packed_positions": rows, "snapshot_games": games,
              "pack_manifest_sha256": pack_sha, "dataqc_sha256": sha256(qc_json),
              "sanity_sha256": sha256(milestone / "sanity.json"), "d1_d6": qc["gates"],
              "qc_passed": True, "completed_utc": time.strftime("%FT%TZ", time.gmtime()),
              "campaign_config_sha256": frozen["automation_config_sha256"]}
    atomic_json(milestone / "quality-gate.json", report)
    return milestone, report


def run_training_arm(cfg, milestone, arm, n3_init, pack):
    repo = Path(cfg["repo"])
    run_dir = milestone / "training" / arm
    run_dir.mkdir(parents=True, exist_ok=True)
    out = milestone / "training" / arm
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    env["PATH"] = cfg["runtime_dir"] + os.pathsep + env.get("PATH", "")
    cmd = [cfg["python"], str(repo / "tools" / "n4_architecture_pilot.py"),
           "--pack", str(pack), "--engine", cfg["engine"],
           "--init-checkpoint", n3_init, "--runtime-dir", cfg["runtime_dir"], "--out", str(out),
           "--epochs", str(cfg["training_epochs"]), "--train-shard-limit", str(cfg["training_shard_limit"]),
           "--batch", str(cfg["training_batch"]), "--arms", arm, "--owner-approved-gpu"]
    while True:
        try:
            run_logged(cmd, repo, out / "daemon.log", env)
            break
        except RuntimeError as exc:
            log_text = (out / "daemon.log").read_text(encoding="utf-8", errors="replace") if (out / "daemon.log").exists() else ""
            if "GPU compute job is present or utilization is above 5%" not in log_text[-8000:]:
                raise
            with (Path(cfg["campaign_root"]) / "automation" / "daemon.log").open("a", encoding="utf-8") as f:
                f.write(f"GPU busy; will retry arm {arm} after 5 minutes ({exc})\n")
            time.sleep(300)
    result = json.loads((out / arm / "pilot-result.json").read_text(encoding="utf-8"))
    return out / arm / f"{arm}.bnn", out / arm / "best.pt", result


def run_sprt(cfg, milestone, candidate, candidate_net, baseline_net, mode, value):
    repo = Path(cfg["repo"])
    teacher_tag = sha256(baseline_net)[:12]
    stem = f"{candidate}-vs-teacher-{teacher_tag}-{mode}-{value}-adj-v1"
    state = milestone / "strength" / f"{stem}.state.jsonl"
    pgn = milestone / "strength" / f"{stem}.pgn"
    log = milestone / "strength" / f"{stem}.log"
    state.parent.mkdir(parents=True, exist_ok=True)
    cmd = [cfg["python"], str(repo / "tools" / "sprt.py"),
           "--candidate", cfg["engine"], "--baseline", cfg["engine"],
           "--cand-opt", f"EvalFile={candidate_net}", "--base-opt", f"EvalFile={baseline_net}",
           "--cand-opt", "Threads=1", "--base-opt", "Threads=1",
           "--cand-opt", "Hash=128", "--base-opt", "Hash=128",
           "--openings", cfg["openings"], "--concurrency", str(cfg["sprt_concurrency"]),
           "--max-pairs", str(cfg["max_pairs"]), "--elo0", str(cfg["sprt_elo0"]), "--elo1", str(cfg["sprt_elo1"]),
           "--alpha", str(cfg["sprt_alpha"]), "--beta", str(cfg["sprt_beta"]), "--min-pairs", "30",
           "--state", str(state), "--pgn", str(pgn)]
    if mode == "nodes":
        cmd.extend(["--nodes", str(value)])
    elif mode == "tc":
        cmd.extend(["--tc", str(value)])
    else:
        raise ValueError("mode must be nodes or tc")
    run_logged(cmd, repo, log)
    sys.path.insert(0, str(repo / "tools"))
    from sprt import load_state, ordered_decision
    records, dropped = load_state(str(state))
    verdict, used, llr, contiguous = ordered_decision({i: r["penta"] for i, r in records.items()},
                                                       cfg["sprt_elo0"], cfg["sprt_elo1"],
                                                       cfg["sprt_alpha"], cfg["sprt_beta"], 30)
    return {"verdict": verdict, "pairs_in_state": len(records), "pairs_used": used,
            "contiguous_pairs": contiguous, "llr_at_decision": llr, "dropped_state_lines": dropped,
            "state_sha256": sha256(state), "pgn_sha256": sha256(pgn)}


def train_and_compare(cfg, milestone, frozen, teacher_net, teacher_checkpoint, pack):
    arms = list(ARMS)
    summary = {"candidates": [], "teacher_network": str(teacher_net),
               "teacher_network_sha256": sha256(teacher_net),
               "teacher_checkpoint": str(teacher_checkpoint),
               "teacher_checkpoint_sha256": sha256(teacher_checkpoint),
               "opening_set_sha256": sha256(cfg["openings"]),
               "rule": "The prior teacher remains unless both fixed-node and time SPRTs accept H1"}
    for arm in arms:
        net, checkpoint, result = run_training_arm(cfg, milestone, arm, teacher_checkpoint, pack)
        tests = {
            "nodes_2000": run_sprt(cfg, milestone, arm, net, teacher_net, "nodes", 2000),
            "tc_3+0.03": run_sprt(cfg, milestone, arm, net, teacher_net, "tc", "3+0.03"),
        }
        eligible = all(t["verdict"] == "H1 accepted (PASS)" for t in tests.values())
        compatible = arm in {"A1-H128-scratch", "A2-H128-teacher-widen",
                             "A2-H128-teacher-widen-lr3e-4", "A2-H128-king-scratch"}
        summary["candidates"].append({"arm": arm, "network_sha256": sha256(net),
                                       "checkpoint_sha256": sha256(checkpoint),
                                       "validation_loss": result["validation_loss"],
                                       "sprt": tests, "stronger_than_teacher": eligible,
                                       "future_warmstart_compatible": compatible,
                                       "promotable_teacher": eligible and compatible})
    eligible = [r for r in summary["candidates"] if r["promotable_teacher"]]
    if eligible:
        chosen = min(eligible, key=lambda r: (r["validation_loss"], r["arm"]))
        summary["promoted_teacher"] = {"arm": chosen["arm"],
                                         "network": str(milestone / "training" / chosen["arm"] / chosen["arm"] / f"{chosen['arm']}.bnn"),
                                         "checkpoint": str(milestone / "training" / chosen["arm"] / chosen["arm"] / "best.pt"),
                                         "network_sha256": chosen["network_sha256"],
                                         "checkpoint_sha256": chosen["checkpoint_sha256"],
                                         "selection": "lowest held-out validation loss among candidates passing both SPRTs"}
    atomic_json(milestone / "candidate-strength.json", summary)
    return summary


def initial_state(cfg, frozen, path):
    if path.exists():
        state = json.loads(path.read_text(encoding="utf-8"))
        if state.get("automation_config_sha256") != frozen["automation_config_sha256"]:
            raise ValueError("automation config hash changed; refusing to reuse milestone state")
        return state
    state = {"automation_config_sha256": frozen["automation_config_sha256"],
             "next_threshold": cfg["milestone_positions"], "snapshot_games": None,
             "attempt": 1, "completed": []}
    atomic_json(path, state)
    return state


def maybe_supervise_campaign(cfg, log_path):
    root = Path(cfg["campaign_root"])
    if (root / "campaign-complete.json").exists():
        return "complete"
    lock = root / ".n4-campaign.lock"
    if not campaign_lock_available(lock):
        return "owned"
    repo = Path(cfg["repo"])
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8", buffering=1) as log:
        log.write(f"resume campaign check {time.strftime('%FT%TZ', time.gmtime())}\n")
        p = subprocess.Popen(campaign_command(cfg), cwd=repo, stdout=log, stderr=subprocess.STDOUT,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return f"started:{p.pid}"


def supervisor_thread(cfg, stop):
    log = Path(cfg["campaign_root"]) / "automation" / "supervisor.log"
    while not stop.wait(cfg["check_interval_seconds"]):
        if (Path(cfg["campaign_root"]) / "campaign-complete.json").exists():
            return
        try:
            status = maybe_supervise_campaign(cfg, log)
            if status.startswith("started:"):
                with log.open("a", encoding="utf-8") as f:
                    f.write(status + "\n")
        except Exception as exc:
            with log.open("a", encoding="utf-8") as f:
                f.write(f"supervisor error {type(exc).__name__}: {exc}\n")


def milestone_worker(cfg, frozen, prefix_state, stop):
    root = Path(cfg["campaign_root"])
    milestones = root / "milestones"
    milestones.mkdir(exist_ok=True)
    state_path = milestones / "pipeline-state.json"
    state = initial_state(cfg, frozen, state_path)
    step = cfg["milestone_positions"]
    while state["next_threshold"] <= cfg["target_positions"] and not stop.is_set():
        threshold = int(state["next_threshold"])
        if threshold == cfg["target_positions"]:
            # Reuse the frozen full production pack; never export the same final campaign twice.
            marker = root / "campaign-complete.json"
            if not marker.exists():
                prefix_state.changed.wait(300)
                prefix_state.changed.clear()
                continue
            pack = root / "pack"
            if not pack.is_dir() or not (root / "dataqc.md").is_file() or "all gates pass: **True**" not in (root / "dataqc.md").read_text(encoding="utf-8"):
                raise RuntimeError("final campaign pack has no passing D1-D6 report")
            rows, pack_sha = verify_dataset_count(pack)
            if rows < threshold:
                raise RuntimeError(f"final pack has only {rows} positions; target {threshold}")
            milestone = milestones / f"{threshold // 1_000_000:02d}m-final"
            milestone.mkdir(exist_ok=True)
            report = {"threshold_positions": threshold, "actual_packed_positions": rows,
                      "pack_manifest_sha256": pack_sha, "d1_d6": "reused from passing production report",
                      "qc_passed": True, "campaign_complete_sha256": sha256(marker),
                      "completed_utc": time.strftime("%FT%TZ", time.gmtime())}
            atomic_json(milestone / "quality-gate.json", report)
        else:
            target_games = state.get("snapshot_games") or estimated_games(threshold, cfg["rows_per_game"], cfg["game_margin"])
            if prefix_state.get() < target_games:
                prefix_state.changed.wait(300)
                prefix_state.changed.clear()
                continue
            state["snapshot_games"] = target_games
            atomic_json(state_path, state)
            attempt = int(state.get("attempt", 1))
            milestone, report = materialize_milestone(cfg, frozen, target_games, threshold, attempt)
            if report["actual_packed_positions"] < threshold:
                state["attempt"] = attempt + 1
                state["snapshot_games"] = target_games + 25_000
                atomic_json(state_path, state)
                continue
        if threshold != cfg["target_positions"]:
            milestone = Path(cfg["campaign_root"]) / "milestones" / f"{threshold // 1_000_000:02d}m" / f"attempt-{state['attempt']:02d}"
            pack = milestone / "pack"
        teacher = state.get("teacher") or {"network": cfg["teacher"], "checkpoint": cfg["n3_checkpoint"]}
        for key in ("network", "checkpoint"):
            if not Path(teacher[key]).is_file():
                raise FileNotFoundError(f"promoted teacher {key} missing: {teacher[key]}")
        if teacher.get("network_sha256") and sha256(teacher["network"]) != teacher["network_sha256"]:
            raise RuntimeError("promoted teacher network hash mismatch")
        if teacher.get("checkpoint_sha256") and sha256(teacher["checkpoint"]) != teacher["checkpoint_sha256"]:
            raise RuntimeError("promoted teacher checkpoint hash mismatch")
        # The final milestone reuses root/pack. Never read or duplicate a nonexistent
        # milestones/25m-final/pack. Bind the actual training path to the passed gate.
        _, actual_pack_sha = verify_dataset_count(pack)
        if actual_pack_sha != report["pack_manifest_sha256"]:
            raise RuntimeError("training pack manifest changed after quality gate")
        strength = train_and_compare(cfg, milestone, frozen, Path(teacher["network"]), Path(teacher["checkpoint"]), pack)
        state["completed"].append({"threshold_positions": threshold,
                                   "quality_report": sha256(milestone / "quality-gate.json"),
                                   "strength_report": sha256(milestone / "candidate-strength.json")})
        if strength.get("promoted_teacher"):
            state["teacher"] = {"network": strength["promoted_teacher"]["network"],
                                "checkpoint": strength["promoted_teacher"]["checkpoint"],
                                "network_sha256": strength["promoted_teacher"]["network_sha256"],
                                "checkpoint_sha256": strength["promoted_teacher"]["checkpoint_sha256"],
                                "promoted_at_threshold": threshold}
        state["next_threshold"] = threshold + step
        state["attempt"] = 1
        state["snapshot_games"] = None
        atomic_json(state_path, state)
    state["complete"] = state["next_threshold"] > cfg["target_positions"]
    atomic_json(state_path, state)


def watch_loop(cfg, frozen):
    root = Path(cfg["campaign_root"])
    stats_dir = root / "data" / "stats"
    if not stats_dir.is_dir():
        raise FileNotFoundError(stats_dir)
    watcher = WindowsStatsWatcher(stats_dir)
    prefix = PrefixState(scan_prefix(stats_dir))
    stop = threading.Event()
    supervise = threading.Thread(target=supervisor_thread, args=(cfg, stop), daemon=True, name="n4-generator-supervisor")
    def run_milestones():
        try:
            milestone_worker(cfg, frozen, prefix, stop)
        except Exception as exc:
            import traceback
            failure = {"type": type(exc).__name__, "error": str(exc),
                       "traceback": traceback.format_exc(),
                       "utc": time.strftime("%FT%TZ", time.gmtime())}
            automation = root / "automation"
            automation.mkdir(exist_ok=True)
            atomic_json(automation / "fatal-error.json", failure)
        finally:
            try:
                watcher.cancel()  # wake the main thread; it owns closing the handle
            except Exception:
                pass

    worker = threading.Thread(target=run_milestones, daemon=True, name="n4-milestone-worker")
    supervise.start()
    worker.start()
    try:
        while worker.is_alive():
            try:
                indices = watcher.read()
                if indices is None:
                    prefix.reconcile(stats_dir)
                else:
                    prefix.add(indices)
            except Exception as exc:
                with (root / "automation" / "daemon.log").open("a", encoding="utf-8") as f:
                    f.write(f"watcher error {type(exc).__name__}: {exc}; reconciling once\n")
                prefix.reconcile(stats_dir)
                time.sleep(5)
        worker.join()
    finally:
        stop.set()
        watcher.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", required=True, type=Path)
    p.add_argument("--watch", action="store_true", help="stay resident and react to stats-file events")
    p.add_argument("--status", action="store_true", help="reconcile completed game prefix once")
    a = p.parse_args()
    cfg = config_load(a.config)
    os.chdir(cfg["repo"])
    frozen = freeze_config(cfg, a.config)
    root = Path(cfg["campaign_root"])
    if a.status:
        prefix = scan_prefix(root / "data" / "stats")
        state_path = root / "milestones" / "pipeline-state.json"
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else None
        threshold = (state or {}).get("next_threshold", cfg["milestone_positions"])
        print(json.dumps({"completed_game_prefix": prefix, "estimated_rows": round(prefix * cfg["rows_per_game"]),
                          "next_threshold": threshold, "estimated_game_trigger": estimated_games(threshold, cfg["rows_per_game"], cfg["game_margin"]),
                          "campaign_complete": (root / "campaign-complete.json").exists()}, indent=2))
        return
    if not a.watch:
        p.error("choose --watch or --status")
    state_dir = root / "milestones" / "daemon-state"
    state_dir.mkdir(parents=True, exist_ok=True)
    with campaign_lock(state_dir):
        watch_loop(cfg, frozen)


if __name__ == "__main__":
    main()

