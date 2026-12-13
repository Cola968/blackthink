#!/usr/bin/env python3
"""Read-only, external-memory exact duplicate audit for BTDATA1.
Creates per-shard one-byte keep masks; never changes input shards.
Identity: bytes 0..23 + stm byte 27 (NOT the engine TT key).
Validation first, then original manifest order, first occurrence wins.
Requires NumPy. Keep all existing D1-D6/Q3 gates: this is not full QC.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
import tempfile
import time
from pathlib import Path
import numpy as np

ROW = np.dtype([("a", "<u8"), ("b", "<u8"), ("c", "<u8"),
                ("score", "<i2"), ("wdl", "u1"), ("stm", "u1"), ("game", "<u4")])
KEY = np.dtype([("a", "<u8"), ("b", "<u8"), ("c", "<u8"),
                ("stm", "u1"), ("ordinal", "<u8")])
FIELDS = ("a", "b", "c", "stm")
assert ROW.itemsize == 32 and KEY.itemsize == 33


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def mix(x):
    # Unsigned overflow is intentional. Hash only chooses partition;
    # all equality comparisons use the full 25-byte network identity.
    x = x ^ (x >> np.uint64(30))
    x = x * np.uint64(0xbf58476d1ce4e5b9)
    x = x ^ (x >> np.uint64(27))
    x = x * np.uint64(0x94d049bb133111eb)
    return x ^ (x >> np.uint64(31))


def bucket_id(a, buckets):
    return ((mix(a["a"]) ^ mix(a["b"] + np.uint64(17)) ^
             mix(a["c"] + np.uint64(53)) ^ mix(a["stm"].astype("u8") + np.uint64(89)))
            & np.uint64(buckets - 1)).astype(np.int32)


def audit(pack: Path, out: Path, buckets=512, chunk_rows=524288, max_bucket_mib=256,
          scratch: Path | None = None):
    start = time.perf_counter()
    pack, out = pack.resolve(), out.resolve()
    if pack == out or pack in out.parents or out in pack.parents:
        raise ValueError("input and output must be separate, non-nested directories")
    if out.exists():
        raise FileExistsError(out)
    if buckets < 1 or buckets > 65536 or buckets & (buckets - 1):
        raise ValueError("buckets must be a power of two in 1..65536")
    if chunk_rows < 1 or max_bucket_mib < 1:
        raise ValueError("positive chunk and bucket limit required")
    # Limit main arrays as well as bucket sort workspace.
    if chunk_rows * 128 > max_bucket_mib * 1024**2:
        raise ValueError("reduce chunk-rows or increase max-bucket-mib")
    mf = pack / "manifest.json"
    manifest_sha = sha(mf)
    m = json.loads(mf.read_text(encoding="utf-8"))
    if (m.get("schema"), m.get("format"), m.get("record_bytes")) != (1, "BTDATA1", 32):
        raise ValueError("not a supported BTDATA1 manifest")
    files = m["files"]
    names = [e["file"] for e in files]
    if len(set(names)) != len(names) or set(names) != {p.name for p in pack.glob("*.btd")}:
        raise ValueError("duplicate, missing or extra shards")
    ordered = sorted(files, key=lambda e: 0 if e["split"] == "validation" else 1)
    totals = {"train": 0, "validation": 0}
    offsets = []
    total = 0
    for e in ordered:
        name, split, n = e["file"], e["split"], e["rows"]
        if (Path(name).name != name or split not in totals or not name.startswith(split+"-")
                or type(n) is not int or n < 0):
            raise ValueError(f"invalid manifest entry: {name}")
        p = pack / name
        if p.stat().st_size != n * 32 or sha(p) != e["sha256"]:
            raise ValueError(f"input checksum/length mismatch: {name}")
        offsets.append(total)
        total += n
        totals[split] += n
    if totals != m["rows"]:
        raise ValueError("manifest row totals mismatch")
    out.parent.mkdir(parents=True, exist_ok=True)
    scratch = (scratch or out.parent).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    required = total * 34 + 32 * 1024**2
    if shutil.disk_usage(scratch).free < required:
        raise OSError(f"external partitions need approx {required:,} free bytes")
    if shutil.disk_usage(out.parent).free < total + 32 * 1024**2:
        raise OSError("not enough output space for masks")
    partial = out.with_name(out.name + ".partial")
    partial.mkdir()  # refuse stale partial output
    try:
        with tempfile.TemporaryDirectory(prefix="n6-dedup-", dir=scratch) as temp:
            temp = Path(temp)
            # Phase 1: bounded batches, append exact keys into hash partitions.
            for e, base in zip(ordered, offsets):
                n = e["rows"]
                if not n:
                    continue
                rows = np.memmap(pack / e["file"], dtype=ROW, mode="r")
                digest = hashlib.sha256()
                try:
                    for low in range(0, n, chunk_rows):
                        a = rows[low:low+chunk_rows]
                        digest.update(a.view("u1"))
                        if np.any(a["stm"] > 1) or np.any(~np.isin(a["wdl"], [0,1,2,255])):
                            raise ValueError(f"invalid stm/wdl in {e['file']}")
                        keys = np.empty(len(a), dtype=KEY)
                        for field in FIELDS:
                            keys[field] = a[field]
                        keys["ordinal"] = np.arange(base+low, base+low+len(a), dtype="<u8")
                        ids = bucket_id(keys, buckets)
                        order = np.argsort(ids, kind="stable")
                        ids = ids[order]
                        keys = keys[order]
                        cuts = np.flatnonzero(ids[1:] != ids[:-1]) + 1
                        starts = np.r_[0, cuts]
                        ends = np.r_[cuts, len(ids)]
                        for lo, hi in zip(starts, ends):
                            with (temp / f"{ids[lo]:05d}.bin").open("ab") as f:
                                keys[lo:hi].tofile(f)
                        del a
                    if digest.hexdigest() != e["sha256"]:
                        raise ValueError(f"source shard changed during scan: {e['file']}")
                finally:
                    del rows
            # Phase 2: sort one partition at a time by FULL key then ordinal.
            # Fail safely rather than exceed the declared partition memory limit.
            limit = max_bucket_mib * 1024**2
            parts = list(temp.glob("*.bin"))
            biggest = max((p.stat().st_size for p in parts), default=0)
            if biggest * 3 > limit:
                raise MemoryError("partition exceeds conservative sort budget; "
                                  "increase --buckets or --max-bucket-mib")
            mask_path = temp / "keep.u8"
            with mask_path.open("wb") as f:
                f.truncate(total)
            keep = np.memmap(mask_path, mode="r+", dtype="u1", shape=(total,)) if total else np.empty(0,dtype="u1")
            keep[:] = 1
            duplicates = 0
            for part in parts:
                arr = np.fromfile(part, dtype=KEY)
                arr.sort(order=[*FIELDS, "ordinal"], kind="quicksort")
                same = np.ones(max(0,len(arr)-1), dtype=bool)
                for field in FIELDS:
                    same &= arr[field][1:] == arr[field][:-1]
                losers = arr["ordinal"][1:][same]
                keep[losers] = 0
                duplicates += len(losers)
                del arr, same, losers
                part.unlink()
            if total:
                keep.flush()
            # Phase 3: masks in original per-shard row order; no source writes.
            report_files = []
            kept_totals = {"train":0,"validation":0}
            for e, base in zip(ordered, offsets):
                n = e["rows"]
                dst = partial / (e["file"] + ".keep.u8")
                kept = 0
                with dst.open("wb") as f:
                    for low in range(0,n,chunk_rows):
                        a = keep[base+low:base+min(n,low+chunk_rows)]
                        kept += int(a.sum(dtype="u8"))
                        a.tofile(f)
                    f.flush()
                if n:
                    del a
                report_files.append({"file": e["file"], "split":e["split"], "rows":n,
                                     "kept":kept, "dropped":n-kept, "source_sha256":e["sha256"],
                                     "mask":dst.name, "mask_sha256":sha(dst)})
                kept_totals[e["split"]] += kept
            del keep
        if sha(mf) != manifest_sha:
            raise ValueError("source manifest changed during audit")
        if sum(kept_totals.values()) + duplicates != total:
            raise AssertionError("dedup accounting inconsistent")
        report = {"schema":1,"status":"MASKS_ONLY_NOT_FULL_QC","source_manifest_sha256":manifest_sha,
                  "identity":"BTDATA1 bytes 0:24 + byte 27", "priority":"validation first; original manifest then row order",
                  "rows":totals, "kept":kept_totals,"duplicates":duplicates,"buckets":buckets,
                  "largest_bucket_bytes":biggest,"seconds":time.perf_counter()-start,"files":report_files}
        (partial/"dedup-report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        partial.rename(out)
        return report
    except BaseException:
        shutil.rmtree(partial)
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--scratch",type=Path)
    p.add_argument("--buckets",type=int,default=512)
    p.add_argument("--chunk-rows",type=int,default=524288)
    p.add_argument("--max-bucket-mib",type=int,default=256)
    args=p.parse_args()
    r=audit(**vars(args))
    print(json.dumps({k:v for k,v in r.items() if k!="files"},indent=2))

if __name__=="__main__":
    main()
