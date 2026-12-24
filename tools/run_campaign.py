#!/usr/bin/env python3
"""Cross-platform, restart-safe campaign driver (Windows / Linux / macOS).

Reads a JSON manifest (list of runs), skips runs whose log already contains a 'verdict:' line and
(re)starts the others with tools/sprt.py --state, so an interrupted campaign continues exactly where
it stopped (finished pairs are kept, pairs in flight are replayed; nothing is counted twice).

  python tools/run_campaign.py docs/handover/campaign_manifest.json --bins C:\\bt-bins --out results\\v0.3
  python tools/run_campaign.py MANIFEST --bins BINDIR --out OUTDIR [--only B_s5_vs_s4] [--dry-run]

Binary names: BINDIR/blackthink-<id>[.exe]. Manifest entry:
  {"name": "B_s5_vs_s4", "candidate": "s5", "baseline": "s4", "args": ["--max-pairs", "400", "--elo0", "0", "--elo1", "20"]}
Common arguments (tc, openings, concurrency) come from "common" in the manifest.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--bins", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", action="append")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    man = json.load(open(a.manifest, encoding="utf-8"))
    os.makedirs(a.out, exist_ok=True)
    exe = ".exe" if os.name == "nt" else ""
    for run in man["runs"]:
        name = run["name"]
        if a.only and name not in a.only:
            continue
        log = os.path.join(a.out, name + ".txt")
        if os.path.exists(log) and any(l.startswith("verdict:") for l in open(log, encoding="utf-8")):
            print(f"{name}: finished, skipped")
            continue
        cmd = [sys.executable, os.path.join(repo, "tools", "sprt.py"),
               "--candidate", os.path.join(a.bins, f"blackthink-{run['candidate']}{exe}"),
               "--baseline", os.path.join(a.bins, f"blackthink-{run['baseline']}{exe}"),
               "--state", os.path.join(a.out, name + ".state.jsonl"),
               "--pgn", os.path.join(a.out, name + ".pgn")] + man.get("common", []) + run["args"]
        print(f"{name}: " + " ".join(cmd), flush=True)
        if a.dry_run:
            continue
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
