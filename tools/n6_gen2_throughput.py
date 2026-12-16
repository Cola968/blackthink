#!/usr/bin/env python3
"""Low-node, fixed-game-count native selfplay throughput screen (not training).

Each case uses identical game IDs/opening seed and equal sampled/unsampled node
budgets. The existing supervisor and QC do the actual work. Successful trial
packs are discarded; failed case directories are retained for diagnosis.
Run ONLY in an allocated, exclusive CPU window with the frozen teacher.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import time

from n6_native_qc import run as qc_run, sha


def case_arg(value):
    try:
        nodes, workers, stride = map(int, value.split(":"))
        if not (1 <= nodes <= 10_000 and 1 <= workers <= 16 and stride in (1, 3)):
            raise ValueError
        return nodes, workers, stride
    except ValueError as exc:
        raise argparse.ArgumentTypeError("case must be NODES:WORKERS:STRIDE (stride 1 or 3)") from exc


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "eval-file", "exclude-keys", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("engine-sha256", "net-sha256"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--case", type=case_arg, action="append")
    p.add_argument("--games", type=int, default=128)
    p.add_argument("--seed", type=int, default=71602)
    p.add_argument("--param", action="append", default=[])
    p.add_argument("--exclusive-cpu-confirmed", action="store_true", required=True)
    p.add_argument("--owner-approved-datagen", action="store_true", required=True)
    a = p.parse_args(argv)
    a.case = a.case or [(2500, 8, 1), (5000, 8, 1), (8000, 8, 1), (5000, 8, 3)]
    if not (16 <= a.games <= 1024 and 0 <= a.seed < 2**32 and
            len(a.case) <= 12 and len(set(a.case)) == len(a.case) and
            all(a.games >= w for _, w, _ in a.case)):
        p.error("invalid game count, seed, or case list")
    return a


def write_report(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def run(a, campaign):
    if not a.exclusive_cpu_confirmed or not a.owner_approved_datagen:
        raise ValueError("explicit CPU window and owner approval required")
    if sha(a.engine) != a.engine_sha256.lower() or sha(a.eval_file) != a.net_sha256.lower():
        raise ValueError("teacher binary or network hash mismatch")
    # Require explicit holdout key material; contents/completeness are independently
    # audited by the caller. QC is exact-key dedup, not game-level independence proof.
    count = 0
    with a.exclude_keys.open() as f:
        for line in f:
            if line.strip():
                if len(bytes.fromhex(line.strip())) != 25:
                    raise ValueError("bad exclusion key")
                count += 1
    if not count:
        raise ValueError("empty exclusion set")
    exclude_sha = sha(a.exclude_keys)
    a.out.mkdir(parents=True, exist_ok=False)
    report = {
        "status": "running", "scope": "throughput-only; no D1-D6 or training approval",
        "engine_sha256": a.engine_sha256.lower(), "network_sha256": a.net_sha256.lower(),
        "exclude_keys_sha256": exclude_sha, "params": a.param, "seed": a.seed,
        "games_per_case": a.games, "cases": []
    }
    write_report(a.out / "report.json", report)
    try:
        for nodes, workers, stride in a.case:
            folder = a.out / f"n{nodes}-w{workers}-s{stride}"
            folder.mkdir()
            raw, packed = folder / "raw", folder / "qc"
            args = argparse.Namespace(engine=a.engine, eval_file=a.eval_file, out=raw,
                smoke_classical=False, param=a.param, workers=workers, games=a.games,
                nodes=nodes, fast_nodes=nodes, random_plies=8, max_plies=300,
                sample_every=stride, hash=16, block_games=32, seed=a.seed,
                validation_percent=10)
            start = time.perf_counter()
            gen = campaign(args)
            gen_seconds = time.perf_counter() - start
            if gen["games"] != a.games or sha(a.engine) != a.engine_sha256.lower() or sha(a.eval_file) != a.net_sha256.lower():
                raise RuntimeError("incomplete trial or teacher changed")
            reasons = Counter()
            for ledger in sorted(raw.glob("worker-*/block-*/games.tsv")):
                if ledger.parent.name.endswith(".partial"):
                    continue
                with ledger.open() as f:
                    for line in f:
                        reasons[line.rstrip("\n").split("\t")[-1]] += 1
            if sum(reasons.values()) != a.games:
                raise RuntimeError("trial ledger count mismatch")
            if sha(a.exclude_keys) != exclude_sha:
                raise RuntimeError("exclusion keys changed")
            q0 = time.perf_counter()
            manifest = qc_run(sorted(raw.glob("worker-*")), packed, a.exclude_keys, a.seed, 10)
            qc_seconds = time.perf_counter() - q0
            train = manifest["splits"]["train"]["rows"]
            val = manifest["splits"]["validation"]["rows"]
            accounted = sum(s["rows"] + s["excluded_or_duplicate"]
                            for s in manifest["splits"].values())
            if (manifest["games"] != a.games or accounted != gen["records"] or
                    manifest["excluded_keys_sha256"] != exclude_sha or sha(a.exclude_keys) != exclude_sha):
                raise RuntimeError("QC reconciliation failed")
            row = {
                "nodes": nodes, "fast_nodes": nodes, "workers": workers, "stride": stride,
                "generation_seconds": gen_seconds, "qc_seconds": qc_seconds,
                "games": a.games, "termination_counts": dict(reasons),
                "raw_records": gen["records"], "unique_train_records": train,
                "unique_validation_records": val,
                "unique_train_per_hour_generation_only": train * 3600 / gen_seconds,
                "unique_train_per_hour_with_qc": train * 3600 / (gen_seconds + qc_seconds),
                "config_sha256": gen["config_sha256"], "splits": manifest["splits"],
                "status": "quarantine-only; no quality or Elo conclusion"
            }
            report["cases"].append(row)
            write_report(a.out / "report.json", report)
            print(json.dumps(row), flush=True)
            # Never reuse pilot rows for training. Only delete this newly created case's
            # temporary raw/QC outputs after the report is durable at process level.
            shutil.rmtree(raw)
            shutil.rmtree(packed)
        report["status"] = "complete-throughput-only"
    except BaseException as exc:
        report["status"] = "failed"
        report["error"] = repr(exc)
        raise
    finally:
        write_report(a.out / "report.json", report)
    return report


def main():
    a = parse_args()
    from n6_native_supervisor import campaign
    run(a, campaign)


if __name__ == "__main__":
    main()
