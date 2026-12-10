#!/usr/bin/env python3
"""Parallel driver for tools/nnue_rescore.py (Codex): the same configuration, the same per-shard `generate_shard`, the same final manifest
and `verify`, but the shards are labelled by a process pool instead of one after the other. Output directories are interchangeable with
`nnue_rescore.py rescore` (either tool resumes the other's run). No second rescorer: this file only calls nnue_rescore functions.

  nnue_rescore_par.py --source DATASET --out OUT --teacher BIN --teacher-source TEXT --teacher-license TEXT --nodes N [--workers 4]
"""
import argparse
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nnue_rescore as rs  # noqa: E402
from nnue_data import atomic_text, canonical, file_digest, read_json  # noqa: E402


def _shard(job):
    source, out, entry, args = job
    return entry["file"], rs.generate_shard(Path(source), Path(out), entry, args)


def rescore_parallel(args):
    source, out = rs.check_paths(args.source, args.out)
    manifest = rs.dataset_manifest(source)
    if not sum(e["rows"] for e in manifest["files"]):
        raise ValueError("empty dataset")
    config = rs.config_for(args, source)
    out.mkdir(parents=True, exist_ok=True)
    with rs.lock(out):
        cp = out / "config.json"
        if cp.exists():
            if read_json(cp) != config:
                raise ValueError("resume rejected: source, teacher or settings changed")
        else:
            if any(p.name != ".writer" for p in out.iterdir()):
                raise ValueError("new output directory must be empty")
            atomic_text(cp, canonical(config))
        if (out / "manifest.json").exists():
            return rs.verify(source, out)
        todo = [e for e in manifest["files"] if not (out / (e["file"] + ".receipt.json")).exists()]
        # biggest shards first; every shard is independent (a shard without receipt is regenerated from scratch)
        todo.sort(key=lambda e: -e["rows"])
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for fut in as_completed([pool.submit(_shard, (str(source), str(out), e, args)) for e in todo]):
                name, receipt = fut.result()
                print(f"{name}: verified teacher labels", flush=True)
        receipts = [rs.verify_shard(source, out, e) for e in manifest["files"]]
        final = {"schema": rs.SCHEMA, "config_sha256": file_digest(cp), "teacher_sha256": file_digest(out / "teacher.json"),
                 "files": receipts, "rows": sum(e["rows"] for e in receipts)}
        atomic_text(out / "manifest.json", canonical(final))
        return rs.verify(source, out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--teacher", required=True, type=Path)
    rs.add_teacher_net_args(p)
    p.add_argument("--teacher-source", required=True)
    p.add_argument("--teacher-license", required=True)
    p.add_argument("--nodes", type=int, default=10000)
    p.add_argument("--hash-mb", type=int, default=16)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    result = rescore_parallel(args)
    print(canonical({"rows": result["rows"], "shards": len(result["files"])}), end="")


if __name__ == "__main__":
    main()
