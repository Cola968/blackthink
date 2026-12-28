#!/usr/bin/env python3
"""Download at most 1 MiB from the official grouped CC0 Lichess evaluation dump.
This prefix is a biased smoke sample, NOT a representative population estimate.
No private inputs, no decompression to unbounded files, no retries.
"""
import argparse, hashlib, io, json, pathlib, urllib.request
import zstandard

URL = "https://database.lichess.org/lichess_db_eval.jsonl.zst"
CAP = 1024*1024
ROWS = 1000
OUT_CAP = 10*1024*1024

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=pathlib.Path)
    a = p.parse_args()
    if a.out.exists():
        p.error("output already exists")
    req = urllib.request.Request(URL, headers={"Range": f"bytes=0-{CAP-1}", "User-Agent": "BlackthinkResearch/1.0 (bounded CC0 dataset pilot)"})
    with urllib.request.urlopen(req, timeout=12) as res:
        if res.status != 206 or not res.headers.get("Content-Range", "").startswith(f"bytes 0-{CAP-1}/"):
            raise ValueError("server did not confirm requested bounded byte range")
        compressed = res.read(CAP)
        meta = {"url":URL, "http_status":res.status, "range":res.headers.get("Content-Range"),
                "etag":res.headers.get("ETag"), "last_modified":res.headers.get("Last-Modified"),
                "compressed_bytes":len(compressed), "compressed_sha256":hashlib.sha256(compressed).hexdigest(),
                "cap":CAP}
    if len(compressed) != CAP:
        raise ValueError("incomplete range")
    rows=[]; total=0
    with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(compressed)) as d:
        b=io.BufferedReader(d)
        for _ in range(ROWS):
            line=b.readline(min(1<<20, OUT_CAP-total+1))
            if not line or not line.endswith(b"\n") or total+len(line)>OUT_CAP:
                break
            row=json.loads(line)
            if not isinstance(row.get("fen"),str) or not isinstance(row.get("evals"),list):
                raise ValueError("unexpected source row")
            rows.append(line); total+=len(line)
    if not rows:
        raise ValueError("no complete grouped rows")
    a.out.mkdir(parents=True)
    data=b"".join(rows)
    (a.out/"sample.jsonl").write_bytes(data)
    meta.update(rows=len(rows), decoded_bytes=total, decoded_sha256=hashlib.sha256(data).hexdigest())
    (a.out/"receipt.json").write_text(json.dumps(meta,sort_keys=True,indent=2)+"\n")
    print(json.dumps(meta,sort_keys=True))

if __name__=="__main__":
    main()
