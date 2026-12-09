#!/usr/bin/env python3
"""Restart-safe 25-million-position data campaign for N4 (own Blackthink labels only: the teacher is a Blackthink net, here N3; nothing third-party).

  n4_campaign.py --root DIR --teacher N3.bnn --engine blackthink --native bt_selfplay --exclude-openings FILE [--games 1150000] [--workers 8]
                 [--old-pack DIR --old-manifest FILE --old-percent 10] [--status]

Stages (each writes DIR/state/<stage>.done; rerun the same command after any interruption, finished stages are skipped, an interrupted generation resumes
without discarding games; its resume check of finished games runs in parallel):
  gen     tools/nnue_datagen_native.py   -> DIR/data   (games; ~23.8 unique filtered positions per game at 4000/400 nodes PCR settings, measured on N3: 4,006,728 from 168,000)
  export  tools/nnue_data.py export --workers   -> DIR/set    (per-game replay/filters in a process pool, ordered dedupe; output identical for any worker count)
  pack    tools/nnue_pack.py pack        -> DIR/pack   (BTDATA1, network-key dedupe)
  qc      tools/nnue_dataqc.py + tools/n3_sanity.py (D1-D6 gates + sampled legality)   -> must pass, else the campaign stops with the reason
  mix     tools/nnue_mix.py (optional: old pack share)  -> DIR/mix
  kit     tools/n3_pack_split.py split   -> DIR/kit/parts (parts < 90 MB with hash manifest, for transfer / the RTX 4070)
The default game count targets 25 M unique rows with ~10 % margin (25e6 / 23.8 = 1.05 M games). Budget: Codex measured 868 games/min with 8 workers on the owner's PC
(about 22 h for 1.15 M games); the 4-vCPU cloud VM manages ~450 games/min (about 43 h).
"""
import argparse
import contextlib
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
PY = sys.executable


def log(root, msg):
    line = time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime()) + msg
    print(line, flush=True)
    with open(root / "campaign.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


@contextlib.contextmanager
def campaign_lock(root):
    """OS-owned lock: after a crash Windows releases it, so the same campaign can resume safely."""
    path = root / ".n4-campaign.lock"
    try:
        handle = path.open("a+b")
    except PermissionError as exc:
        raise SystemExit("N4 campaign already has an owner; refusing a duplicate process") from exc
    with handle as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise SystemExit("N4 campaign already has an owner; refusing a duplicate process") from exc
        else:
            import fcntl
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise SystemExit("N4 campaign already has an owner; refusing a duplicate process") from exc
        try:
            yield
        finally:
            if os.name == "nt":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def atomic_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".n4-tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def extended_game_count(target_positions, packed_positions, games):
    """Conservative deterministic extension based on the observed packed-row yield."""
    if packed_positions >= target_positions:
        return games
    if packed_positions <= 0:
        return games + 1000
    per_game = packed_positions / max(1, games)
    extra = max(1000, math.ceil((target_positions - packed_positions) / max(per_game, 1e-9) * 1.10))
    return games + extra


def run(root, cmd, name):
    cmd = [str(c) for c in cmd]
    log(root, "$ " + " ".join(cmd))
    with open(root / f"{name}.log", "a") as f:
        rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT)
    if rc:
        raise SystemExit(f"stage {name} failed (rc {rc}); see {root / (name + '.log')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--teacher", type=Path)
    ap.add_argument("--engine", type=Path)
    ap.add_argument("--native", type=Path)
    ap.add_argument("--source-commit", default="unknown", help="git commit of the generator sources (bound into the data config)")
    ap.add_argument("--exclude-openings", type=Path)
    ap.add_argument("--games", type=int, default=1150000)
    ap.add_argument("--target-positions", type=int, default=25000000,
                    help="minimum total packed train + validation positions; add deterministic games until reached")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--nodes", type=int, default=4000)
    ap.add_argument("--fast-nodes", type=int, default=400)
    ap.add_argument("--seed", type=int, default=4242004)
    ap.add_argument("--hash-mb", type=int, default=16)
    ap.add_argument("--random-plies", type=int, default=8)
    ap.add_argument("--sample-every", type=int, default=3)
    ap.add_argument("--old-pack", type=Path)
    ap.add_argument("--old-manifest", type=Path)
    ap.add_argument("--old-percent", type=int, default=0)
    ap.add_argument("--train-rows", type=int, default=0, help="mix train rows (0 = all new rows, no mix stage unless --old-percent)")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    root = a.root
    st = root / "state"
    st.mkdir(parents=True, exist_ok=True)
    if a.status:
        done = sorted(p.stem for p in st.glob("*.done"))
        games = len(list((root / "data" / "games").glob("*.json"))) if (root / "data" / "games").exists() else 0
        rows = None
        manifest = root / "pack" / "manifest.json"
        if manifest.is_file():
            counts = json.loads(manifest.read_text(encoding="utf-8"))["rows"]
            rows = int(counts["train"]) + int(counts["validation"])
        print(json.dumps({"done": done, "games": games, "packed_positions": rows}))
        return
    for need in ("teacher", "engine", "native", "exclude_openings"):
        if getattr(a, need) is None:
            ap.error(f"--{need.replace('_', '-')} is required")

    if not (a.target_positions > 0 and a.games > 0 and a.workers > 0):
        ap.error("target positions, games, and workers must be positive")
    if len(a.source_commit) != 40 or any(c not in "0123456789abcdef" for c in a.source_commit):
        ap.error("--source-commit must be the full lowercase 40-character source SHA")
    campaign_cfg = {
        "campaign": "blackthink-n4-production",
        "source_commit": a.source_commit,
        "engine_sha256": sha256(a.engine),
        "native_sha256": sha256(a.native),
        "teacher_sha256": sha256(a.teacher),
        "excluded_openings_sha256": sha256(a.exclude_openings),
        "initial_games": a.games,
        "target_positions": a.target_positions,
        "workers": a.workers,
        "seed": a.seed,
        "nodes": a.nodes,
        "fast_nodes": a.fast_nodes,
        "hash_mb": a.hash_mb,
        "random_plies": a.random_plies,
        "sample_every": a.sample_every,
        "training_labels": "Blackthink N3 only",
    }
    campaign_path = root / "campaign-config.json"
    canonical_cfg = json.dumps(campaign_cfg, sort_keys=True, indent=2) + "\n"
    try:
        fd = os.open(campaign_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        if campaign_path.read_text(encoding="utf-8") != canonical_cfg:
            raise SystemExit("campaign configuration differs from the frozen run; use the original command and inputs")
    else:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(canonical_cfg)
            f.flush()
            os.fsync(f.fileno())
    range_path = st / "current-games.json"
    if range_path.exists():
        saved_games = int(json.loads(range_path.read_text(encoding="utf-8"))["games"])
        if saved_games < a.games:
            raise SystemExit("saved deterministic game range is smaller than the frozen initial range")
        a.games = saved_games
    else:
        atomic_text(range_path, json.dumps({"games": a.games}, sort_keys=True) + "\n")

    def stage(name, fn):
        if (st / f"{name}.done").exists():
            return
        log(root, f"BEGIN {name}")
        fn()
        (st / f"{name}.done").write_text(time.strftime("%FT%TZ"))
        log(root, f"END {name}")

    def gen():
        run(root, [PY, TOOLS / "nnue_datagen_native.py", "--engine", a.engine, "--native", a.native, "--eval-file", a.teacher, "--source-commit", a.source_commit,
                   "--out", root / "data", "--games", a.games, "--workers", a.workers, "--seed", a.seed, "--nodes", a.nodes, "--fast-nodes", a.fast_nodes,
                   "--hash-mb", a.hash_mb, "--random-plies", a.random_plies, "--max-plies", 300, "--sample-every", a.sample_every], "gen")

    def export():
        if (root / "set").exists() and not (st / "export.done").exists():
            import shutil
            shutil.rmtree(root / "set")  # derived data of an interrupted export; the source games are untouched
        run(root, [PY, TOOLS / "nnue_data.py", "export", "--source", root / "data", "--out", root / "set", "--validation-percent", 10, "--shards", 32,
                   "--exclude-openings", a.exclude_openings, "--workers", a.workers], "export")

    def pack():
        if (root / "pack").exists():
            import shutil
            shutil.rmtree(root / "pack")
        run(root, [PY, TOOLS / "nnue_pack.py", "pack", "--dataset", root / "set", "--out", root / "pack"], "pack")

    def qc():
        run(root, [PY, TOOLS / "nnue_dataqc.py", "--pack", root / "pack", "--out", root / "dataqc", "--repo", TOOLS.parent], "qc")
        if "all gates pass: **True**" not in (root / "dataqc.md").read_text():
            raise SystemExit("D1-D6 gates failed; see dataqc.md")
        run(root, [PY, TOOLS / "n3_sanity.py", "--pack", root / "pack", "--out", root / "sanity.json"], "qc")

    def mix():
        if not (a.old_pack and a.old_manifest and a.old_percent):
            return
        rows = a.train_rows or int(json.loads((root / "pack" / "manifest.json").read_text())["rows"]["train"] / (1 - a.old_percent / 100) * 0.995)
        run(root, [PY, TOOLS / "nnue_mix.py", "--old", a.old_pack, "--new", root / "pack", "--old-manifest", a.old_manifest, "--new-manifest", root / "set" / "manifest.json",
                   "--out", root / "mix", "--train-rows", rows, "--old-percent", a.old_percent, "--exclude-openings", a.exclude_openings], "mix")

    def kit():
        src = root / ("mix" if (root / "mix").exists() else "pack")
        run(root, [PY, TOOLS / "n3_pack_split.py", "split", "--pack", src, "--out", root / "kit" / "parts", "--part-mb", 90], "kit")

    with campaign_lock(root):
        # Generate, export and pack until the requested number of unique rows exists.
        # The generator resumes by deterministic game index; derived artifacts are rebuilt
        # only when new games have been added. No data are silently thrown away.
        while True:
            stage("gen", gen)
            stage("export", export)
            stage("pack", pack)
            counts = json.loads((root / "pack" / "manifest.json").read_text(encoding="utf-8"))["rows"]
            rows = int(counts["train"]) + int(counts["validation"])
            log(root, f"PACKED positions={rows} target={a.target_positions} games={a.games}")
            if rows >= a.target_positions:
                break
            old_games = a.games
            a.games = extended_game_count(a.target_positions, rows, a.games)
            atomic_text(range_path, json.dumps({"games": a.games}, sort_keys=True) + "\n")
            log(root, f"target shortfall; extending deterministic game range {old_games}..{a.games - 1}")
            for name in ("gen", "export", "pack"):
                (st / f"{name}.done").unlink(missing_ok=True)

        for name, fn in (("qc", qc), ("mix", mix), ("kit", kit)):
            stage(name, fn)
        atomic_text(root / "campaign-complete.json", json.dumps({
            "campaign_config_sha256": sha256(campaign_path),
            "packed_positions": rows,
            "games": a.games,
            "completed_utc": time.strftime("%FT%TZ", time.gmtime()),
        }, sort_keys=True, indent=2) + "\n")
        log(root, "campaign complete")


if __name__ == "__main__":
    main()
