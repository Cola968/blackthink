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
import json
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
PY = sys.executable


def log(root, msg):
    line = time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime()) + msg
    print(line, flush=True)
    with open(root / "campaign.log", "a") as f:
        f.write(line + "\n")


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
        print(json.dumps({"done": done, "games": len(list((root / "data" / "games").glob("*.json"))) if (root / "data" / "games").exists() else 0}))
        return
    for need in ("teacher", "engine", "native", "exclude_openings"):
        if getattr(a, need) is None:
            ap.error(f"--{need.replace('_', '-')} is required")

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

    for name, fn in (("gen", gen), ("export", export), ("pack", pack), ("qc", qc), ("mix", mix), ("kit", kit)):
        stage(name, fn)
    log(root, "campaign complete")


if __name__ == "__main__":
    main()
