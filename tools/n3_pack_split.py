#!/usr/bin/env python3
"""Portable transfer of a BTDATA pack through git: tar+gzip the pack directory, cut it into parts below the 100 MB GitHub file limit, write a
manifest with the SHA-256 of every part and of the reassembled archive; `join` verifies everything, extracts and runs `nnue_pack.py verify`.

  n3_pack_split.py split --pack PACK_DIR --out PARTS_DIR [--part-mb 45]
  n3_pack_split.py join  --parts PARTS_DIR --out PACK_DIR
"""
import argparse
import hashlib
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def split(a):
    pack, out = a.pack, a.out
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        sys.exit("output directory must be empty")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=9) as tar:
        for f in sorted(pack.iterdir()):
            ti = tar.gettarinfo(str(f), arcname=f.name)
            ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = 0, 0, 0, "", ""
            with open(f, "rb") as fh:
                tar.addfile(ti, fh)
    data = buf.getvalue()
    size = a.part_mb * 1024 * 1024
    parts = []
    for i in range(0, len(data), size):
        name = f"part-{i // size:03d}.bin"
        (out / name).write_bytes(data[i:i + size])
        parts.append({"file": name, "bytes": len(data[i:i + size]), "sha256": sha256_bytes(data[i:i + size])})
    manifest = {"archive_sha256": sha256_bytes(data), "archive_bytes": len(data), "parts": parts,
                "pack_manifest_sha256": sha256_bytes((pack / "manifest.json").read_bytes())}
    (out / "parts.json").write_text(json.dumps(manifest, indent=1))
    print(f"{len(parts)} parts, {len(data)} bytes, archive sha256 {manifest['archive_sha256']}")


def join(a):
    manifest = json.loads((a.parts / "parts.json").read_text())
    data = b"".join((a.parts / p["file"]).read_bytes() for p in manifest["parts"])
    for p in manifest["parts"]:
        if sha256_bytes((a.parts / p["file"]).read_bytes()) != p["sha256"]:
            sys.exit(f"part hash mismatch: {p['file']}")
    if sha256_bytes(data) != manifest["archive_sha256"]:
        sys.exit("archive hash mismatch")
    a.out.mkdir(parents=True, exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for m in tar.getmembers():
            if "/" in m.name or "\\" in m.name or m.name.startswith(".") or not m.isreg():
                sys.exit(f"unsafe archive member {m.name}")
        tar.extractall(a.out)
    if sha256_bytes((a.out / "manifest.json").read_bytes()) != manifest["pack_manifest_sha256"]:
        sys.exit("pack manifest hash mismatch")
    sys.exit(subprocess.call([sys.executable, str(TOOLS / "nnue_pack.py"), "verify", "--pack", str(a.out)]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("split")
    s.add_argument("--pack", required=True, type=Path)
    s.add_argument("--out", required=True, type=Path)
    s.add_argument("--part-mb", type=int, default=45)
    j = sub.add_parser("join")
    j.add_argument("--parts", required=True, type=Path)
    j.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    {"split": split, "join": join}[a.cmd](a)


if __name__ == "__main__":
    main()
