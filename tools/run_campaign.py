#!/usr/bin/env python3
"""Cross-platform, restart-safe campaign driver (Windows / Linux / macOS).

Reads a JSON manifest (list of runs), skips runs whose log already contains a 'verdict:' line and
(re)starts the others with tools/sprt.py --state, so an interrupted campaign continues exactly where
it stopped (finished pairs are kept, pairs in flight are replayed; nothing is counted twice).

  python tools/run_campaign.py docs/handover/campaign_manifest.json --bins C:\\bt-bins --out results\\v0.3
  python tools/run_campaign.py MANIFEST --bins BINDIR --out OUTDIR [--only B_s5_vs_s4] [--dry-run | --check-only]

Binary names: BINDIR/blackthink-<id>[.exe]. Manifest entry:
  {"name": "B_s5_vs_s4", "candidate": "s5", "baseline": "s4", "args": ["--max-pairs", "400", "--elo0", "0", "--elo1", "20"]}
Common arguments (tc, openings, concurrency) come from "common" in the manifest.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def load_manifest(path):
    with open(path, encoding="utf-8") as f:
        man = json.load(f)
    if not isinstance(man, dict) or not isinstance(man.get("runs"), list) or not man["runs"]:
        raise ValueError("manifest must contain a non-empty 'runs' list")
    common = man.get("common", [])
    if not isinstance(common, list) or not all(isinstance(x, str) for x in common):
        raise ValueError("manifest 'common' must be a list of strings")
    names = set()
    for i, run in enumerate(man["runs"]):
        if not isinstance(run, dict):
            raise ValueError(f"runs[{i}] must be an object")
        name, candidate, baseline, args = (run.get(k) for k in ("name", "candidate", "baseline", "args"))
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in (".", ".."):
            raise ValueError(f"runs[{i}].name must be a safe filename component")
        if name in names:
            raise ValueError(f"duplicate run name: {name}")
        names.add(name)
        for label, binary_id in (("candidate", candidate), ("baseline", baseline)):
            if not isinstance(binary_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", binary_id) or binary_id in (".", ".."):
                raise ValueError(f"run {name}: {label} must be a safe binary filename component")
        if not isinstance(args, list) or not all(isinstance(x, str) for x in args):
            raise ValueError(f"run {name}: args must be a list of strings")
    return man


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--bins", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", action="append")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check-only", action="store_true", help="validate inputs and paths without creating files or starting runs")
    a = ap.parse_args()
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        man = load_manifest(a.manifest)
        known = {run["name"] for run in man["runs"]}
        unknown = set(a.only or []) - known
        if unknown:
            raise ValueError("unknown --only run(s): " + ", ".join(sorted(unknown)))
        selected = [run for run in man["runs"] if not a.only or run["name"] in a.only]
        if not selected:
            raise ValueError("no runs selected")
        outdir = Path(a.out).expanduser().resolve()
        if outdir.exists() and not outdir.is_dir():
            raise ValueError(f"output path exists and is not a directory: {outdir}")
        sprt_script = Path(repo) / "tools" / "sprt.py"
        if not sprt_script.is_file():
            raise ValueError(f"SPRT runner is missing: {sprt_script}")
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"preflight failed: {e}", file=sys.stderr)
        return 2
    exe = ".exe" if os.name == "nt" else ""
    for run in selected:
        name = run["name"]
        log = outdir / (name + ".txt")
        candidate = Path(a.bins).expanduser() / f"blackthink-{run['candidate']}{exe}"
        baseline = Path(a.bins).expanduser() / f"blackthink-{run['baseline']}{exe}"
        if not a.dry_run and not a.check_only and log.is_file() and any(l.startswith("verdict:") for l in log.read_text(encoding="utf-8").splitlines()):
            print(f"{name}: finished, skipped")
            continue
        cmd = [sys.executable, str(sprt_script),
               "--candidate", str(candidate), "--baseline", str(baseline),
               "--state", str(outdir / (name + ".state.jsonl")),
               "--pgn", str(outdir / (name + ".pgn"))] + man.get("common", []) + run["args"]
        if not candidate.is_file() or not baseline.is_file():
            missing = [str(p) for p in (candidate, baseline) if not p.is_file()]
            print(f"{name}: missing binary: " + ", ".join(missing), file=sys.stderr)
            return 2
        print(f"{name}: " + " ".join(cmd), flush=True)
    if a.check_only:
        print(f"preflight passed: {len(selected)} campaign(s); no files created")
        return 0
    if a.dry_run:
        print(f"dry run complete: {len(selected)} campaign(s); no files created")
        return 0
    os.makedirs(outdir, exist_ok=True)
    for run in selected:
        name = run["name"]
        log = outdir / (name + ".txt")
        if log.is_file() and any(l.startswith("verdict:") for l in log.read_text(encoding="utf-8").splitlines()):
            print(f"{name}: finished, skipped")
            continue
        candidate = Path(a.bins).expanduser() / f"blackthink-{run['candidate']}{exe}"
        baseline = Path(a.bins).expanduser() / f"blackthink-{run['baseline']}{exe}"
        cmd = [sys.executable, str(sprt_script), "--candidate", str(candidate), "--baseline", str(baseline),
               "--state", str(outdir / (name + ".state.jsonl")), "--pgn", str(outdir / (name + ".pgn"))] + man.get("common", []) + run["args"]
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"--- (re)start {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n")
            f.flush()
            rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=repo)
        if rc != 0:
            print(f"{name}: sprt.py exited with {rc}", file=sys.stderr)
            return rc
    print("campaign done")
    return 0


if __name__ == "__main__":
    sys.exit(main())

