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


def partition_pending(entries, completed, num_shards, shard_index, max_positions):
    """Stable least-loaded partition of immutable whole source shards.
    No split of a source file: receipts remain compatible with serial rescore.
    Return only pending files within this invocation's strict row budget.
    """
    if num_shards<1 or not 0<=shard_index<num_shards or max_positions<0:
        raise ValueError("invalid shard selection or budget")
    groups=[[] for _ in range(num_shards)]
    loads=[0]*num_shards
    for e in sorted(entries,key=lambda x:(-x["rows"],x["file"])):
        i=min(range(num_shards),key=lambda j:(loads[j],j))
        groups[i].append(e)
        loads[i]+=e["rows"]
    todo=[];used=0
    pending=[e for e in groups[shard_index] if e["file"] not in completed]
    for e in pending:
        if max_positions and used+e["rows"]>max_positions:continue
        todo.append(e);used+=e["rows"]
    if pending and not todo:
        raise ValueError("budget smaller than every pending source shard; raise budget or re-export smaller shards")
    return todo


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
        completed=set()
        for e in manifest["files"]:
            if (out/(e["file"]+".receipt.json")).exists():
                rs.verify_shard(source,out,e)
                completed.add(e["file"])
        todo=partition_pending(manifest["files"],completed,getattr(args,"num_shards",1),
                               getattr(args,"shard_index",0),getattr(args,"max_positions",0))
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for fut in as_completed([pool.submit(_shard, (str(source), str(out), e, args)) for e in todo]):
                name, receipt = fut.result()
                print(f"{name}: verified teacher labels", flush=True)
        missing=[e for e in manifest["files"] if not (out/(e["file"]+".receipt.json")).exists()]
        if missing:
            return {"status":"partial","rows":sum(e["rows"] for e in manifest["files"])-sum(e["rows"] for e in missing),
                    "remaining_rows":sum(e["rows"] for e in missing),"shards_completed":len(manifest["files"])-len(missing)}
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
    p.add_argument("--max-positions",type=int,default=0,help="strict rows per invocation; 0 unlimited")
    p.add_argument("--num-shards",type=int,default=1,help="partition count of original source files")
    p.add_argument("--shard-index",type=int,default=0,help="zero-based partition index")
    args = p.parse_args()
    if args.workers<1 or args.num_shards<1 or not 0<=args.shard_index<args.num_shards or args.max_positions<0:
        p.error("invalid workers, shard selection or position budget")
    result = rescore_parallel(args)
    print(canonical(result if result.get("status")=="partial" else {"status":"complete","rows":result["rows"],"shards":len(result["files"])}),end="")


if __name__ == "__main__":
    main()
