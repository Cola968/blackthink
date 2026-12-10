#!/usr/bin/env python3
"""Convert a *verified* Codex NNUE dataset (tools/nnue_data.py export, optionally rescored by tools/nnue_rescore.py)
into the binary BTDATA v1 format that tools/nnue_train.py reads (docs/V0.5/CONTRACT.md section 5).

A format conversion plus one extra, reported step: rows that are identical for the network (same occupancy, pieces and side to move;
they differ only in castling rights / en passant / clocks, which BTDATA does not store) are dropped, validation rows are kept
and the later train row is dropped (`--dedup none` keeps the exporter's rows). Splits, filters and shard assignment stay exactly
those of the exporter, the train/validation separation is never changed, labels are never invented (mate scores are dropped and counted, unknown
results become wdl=255).  Record, 32 bytes little endian:
  u64 occupancy (absolute squares, a1 = 0) | 16 bytes: 32 piece nibbles (piece = colour*6 + type, ascending squares, low
  nibble first) | i16 score_cp (side to move) | u8 wdl (0 loss, 1 draw, 2 win for the side to move, 255 unknown) |
  u8 stm (0 white, 1 black) | u32 game_index
"""
import argparse
import json
import struct
import hashlib
from functools import lru_cache
import numpy as np
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nnue_data import atomic_text, canonical, file_digest, read_json, verify_dataset  # noqa: E402

SCHEMA = 1
RECORD = struct.Struct("<Q16shBBI")
assert RECORD.size == 32
WDL_UNKNOWN = 255


def pack_board(board, score_cp, wdl, game_index):
    occupied = int(board.occupied)
    if not 2 <= occupied.bit_count() <= 32:
        raise ValueError("a position needs 2..32 pieces")
    # Piece order equals sorted(piece_map): ascending occupied square.
    # Directly emit the nibbles, without allocating chess.Piece objects.
    nib = bytearray(16)
    white = board.occupied_co[chess.WHITE]
    for k, sq in enumerate(chess.scan_forward(occupied)):
        code = (0 if white & (1 << sq) else 6) + (board.piece_type_at(sq) - 1)
        nib[k // 2] |= code << (4 * (k % 2))
    if not -32768 <= score_cp <= 32767:
        raise ValueError("score outside int16")
    return RECORD.pack(int(board.occupied), bytes(nib), score_cp, wdl, 0 if board.turn == chess.WHITE else 1, game_index)


# Direct FEN conversion after the source's full chess/rules audit.
# Cache decoded rank patterns, not positions, to keep memory bounded.
_CODES = {c: i for i,c in enumerate("PNBRQKpnbrqk")}

@lru_cache(maxsize=65536)
def _rank_fields(rank):
    sq=n=packed=occ=0
    for ch in rank:
        if ch in "12345678":
            sq+=int(ch)
        elif ch in _CODES:
            if sq>=8:raise ValueError("invalid FEN rank")
            occ |= 1<<sq
            packed |= _CODES[ch]<<(4*n)
            n+=1;sq+=1
        else:raise ValueError("invalid FEN piece")
    if sq!=8:raise ValueError("invalid FEN rank width")
    return occ,packed,n

def pack_fen(fen,score,wdl,game):
    placement,turn,_=fen.split(maxsplit=2)
    ranks=placement.split("/")
    if len(ranks)!=8 or turn not in ("w","b"):raise ValueError("invalid FEN")
    occ=packed=n=0
    for i,rank in enumerate(reversed(ranks)):
        mask,codes,count=_rank_fields(rank)
        occ |= mask<<(8*i)
        packed |= codes<<(4*n)
        n+=count
    if not 2<=n<=32 or not -32768<=score<=32767:
        raise ValueError("piece count or score outside BTDATA contract")
    return RECORD.pack(occ,packed.to_bytes(16,"little"),score,wdl,int(turn=="b"),game)


def unpack_record(data):
    occ, nib, score, wdl, stm, game = RECORD.unpack(data)
    squares = [sq for sq in range(64) if occ >> sq & 1]
    pieces = {}
    for k, sq in enumerate(squares):
        code = nib[k // 2] >> (4 * (k % 2)) & 15
        if code > 11:
            raise ValueError("invalid piece code")
        pieces[sq] = chess.Piece(code % 6 + 1, chess.WHITE if code < 6 else chess.BLACK)
    return {"pieces": pieces, "score_cp": score, "wdl": wdl, "stm": stm, "game_index": game}


def wdl_of(result_stm):
    if result_stm is None:
        return WDL_UNKNOWN
    return {0.0: 0, 0.5: 1, 1.0: 2}[result_stm]


def network_key(record32):
    """Identity of a position for the network: occupancy + piece nibbles + side to move. Castling rights, en passant square and
    clocks are not stored in BTDATA and not seen by BT-A1, so rows that differ only in those are duplicates for training."""
    return bytes(record32[:24]) + bytes(record32[27:28])


def pack(source, out, teacher=None, dedup="network", workers=1):
    source, out = Path(source), Path(out)
    if out.exists():
        raise ValueError("pack directory must not exist; never overwrite a dataset")
    verify_dataset(source,workers=workers)  # full audit of the source (checksums, split, leakage) before anything is converted
    src_manifest = read_json(source / "manifest.json")
    tmanifest = None
    if teacher is not None:
        teacher = Path(teacher)
        from nnue_rescore import verify as verify_teacher
        tmanifest = verify_teacher(source, teacher)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / (out.name + ".partial")
    if tmp.exists():
        raise ValueError(f"stale partial directory {tmp}; remove it after checking that no writer is alive")
    tmp.mkdir()
    if dedup not in ("network", "none"):
        raise ValueError("dedup must be 'network' or 'none'")
    files, dropped = [], {"teacher_mate": 0, "network_duplicate": 0}
    games = {"train": set(), "validation": set()}
    seen_keys = set()
    black_rows = 0
    # validation shards first, so de-duplication never removes a validation row: a train row equal to a validation row
    # (or to an earlier train row) is the one that is dropped. Shard order inside a split is the manifest order.
    ordered = sorted(src_manifest["files"], key=lambda e: (0 if e["file"].startswith("validation-") else 1))
    for entry in ordered:
        name = entry["file"]
        split = name.split("-")[0]
        label_path = (teacher / name) if teacher is not None else (source / name)
        n = 0
        with label_path.open(encoding="utf-8") as stream, (tmp / (Path(name).stem + ".btd")).open("wb") as dst:
            for line in stream:
                row = json.loads(line)
                score = row["score_cp"]
                if teacher is not None:
                    t = row["teacher"]
                    if t["mate"] is not None:
                        dropped["teacher_mate"] += 1
                        continue
                    score = t["score_cp"]
                rec = pack_fen(row["fen"], score, wdl_of(row["result_stm"]), row["game_index"])
                if dedup == "network":
                    key = network_key(rec)
                    if key in seen_keys:
                        dropped["network_duplicate"] += 1
                        continue
                    seen_keys.add(key)
                dst.write(rec)
                black_rows += rec[27]
                games[split].add(row["game_index"])
                n += 1
        files.append({"file": Path(name).stem + ".btd", "split": split, "rows": n, "source_rows": entry["rows"],
                      "sha256": file_digest(tmp / (Path(name).stem + ".btd"))})
    if games["train"] & games["validation"]:
        raise ValueError("a game appears in both splits")
    manifest = {"schema": SCHEMA, "format": "BTDATA1", "record_bytes": 32,
                "label_source": "teacher" if teacher is not None else "own",
                "source_manifest_sha256": file_digest(source / "manifest.json"),
                "teacher_manifest_sha256": file_digest(teacher / "manifest.json") if teacher is not None else None,
                "packer_sha256": file_digest(__file__), "files": files, "dropped": dropped, "dedup": dedup,
                "rows": {s: sum(f["rows"] for f in files if f["split"] == s) for s in ("train", "validation")}}
    total_rows = sum(manifest["rows"].values())
    manifest["stm_black_fraction"] = round(black_rows / total_rows, 4) if total_rows else None
    if total_rows and not 0.4 <= black_rows / total_rows <= 0.6:
        print(f"WARNING: black-to-move fraction {black_rows / total_rows:.3f}: the sample step is probably even "
              "(use an odd --sample-every, docs/V0.5/N1-RESULTS.md)", file=sys.stderr)
    atomic_text(tmp / "manifest.json", canonical(manifest))
    tmp.rename(out)
    return manifest


# Vectorized full checks, using the same exact 25-byte network identity.
# No hash collisions, probabilistic filters, or skipped rows.
_POPCOUNT=np.array([i.bit_count() for i in range(256)],dtype=np.uint8)
_CHUNK=250_000

def record_piece_counts(rec):
    return _POPCOUNT[rec[:,:8]].sum(axis=1,dtype=np.int64)

def _validate_records(rec):
    for start in range(0,len(rec),_CHUNK):
        r=rec[start:start+_CHUNK]
        count=record_piece_counts(r)
        if np.any((count<2)|(count>32)):raise ValueError("invalid occupancy")
        nib=r[:,8:24]
        slots=np.arange(16,dtype=np.int64)*2
        if np.any(((nib&12)==12)&(slots<count[:,None])) or np.any(((nib&192)==192)&(slots+1<count[:,None])):
            raise ValueError("invalid piece code")
        if np.any((r[:,26]>2)&(r[:,26]!=WDL_UNKNOWN)):raise ValueError("invalid wdl")
        if np.any(r[:,27]>1):raise ValueError("invalid side to move")

def _intersection_count(a,b):
    # Both arrays are sorted unique. Chunk the smaller side to bound temporary memory.
    if len(a)>len(b):a,b=b,a
    if not len(a):return 0
    n=0
    for start in range(0,len(a),_CHUNK):
        small=a[start:start+_CHUNK]
        ix=np.searchsorted(b,small)
        good=ix<len(b)
        n+=int(np.count_nonzero(b[ix[good]]==small[good]))
    return n

def audit_pack(path,*,keep_records=False):
    path=Path(path);manifest_bytes=(path/"manifest.json").read_bytes()
    m=json.loads(manifest_bytes)
    if m["schema"]!=SCHEMA or m["format"]!="BTDATA1" or m["record_bytes"]!=32:
        raise ValueError("unsupported pack manifest")
    names={f["file"] for f in m["files"]}
    if {p.name for p in path.glob("*.btd")}!=names or len(names)!=len(m["files"]):
        raise ValueError("missing/extra shard files")
    splits=("train","validation")
    total={s:0 for s in splits}
    for f in m["files"]:
        if f["split"] not in total or not isinstance(f["rows"],int) or f["rows"]<0 or Path(f["file"]).name!=f["file"] or not f["file"].startswith(f["split"]+"-"):
            raise ValueError("invalid shard manifest")
        if (path/f["file"]).stat().st_size!=32*f["rows"]:
            raise ValueError("size mismatch")
        total[f["split"]]+=f["rows"]
    if total!=m["rows"]:raise ValueError("row totals differ from the manifest")
    keys={s:np.empty((total[s],25),dtype=np.uint8) for s in splits}
    records={s:np.empty((total[s],32),dtype=np.uint8) for s in splits} if keep_records else {}
    offsets={s:0 for s in splits};games={s:set() for s in splits}
    for f in m["files"]:
        data=(path/f["file"]).read_bytes()
        if len(data)!=32*f["rows"] or hashlib.sha256(data).hexdigest()!=f["sha256"]:
            raise ValueError("checksum or size mismatch: "+f["file"])
        rec=np.frombuffer(data,dtype=np.uint8).reshape(-1,32)
        _validate_records(rec)
        s=f["split"];start=offsets[s];end=start+len(rec)
        keys[s][start:end,:24]=rec[:,:24];keys[s][start:end,24]=rec[:,27]
        if keep_records:records[s][start:end]=rec
        ids=rec[:,28:32].copy().view("<u4").ravel()
        games[s].update(np.unique(ids).tolist())
        offsets[s]=end
    if games["train"]&games["validation"]:raise ValueError("train/validation share a game: leakage")
    unique={};dups={}
    for s in splits:
        unique[s]=np.unique(keys.pop(s).view("V25").ravel())
        dups[s]=total[s]-len(unique[s])
    overlap=_intersection_count(unique["train"],unique["validation"])
    if m.get("dedup")=="network" and (sum(dups.values())+overlap):
        raise ValueError("duplicate or overlapping network keys")
    if (path/"manifest.json").read_bytes()!=manifest_bytes:raise ValueError("manifest changed during audit")
    verified={"rows":total,"label_source":m["label_source"],"manifest_sha256":hashlib.sha256(manifest_bytes).hexdigest()}
    return verified,records,unique,dups,overlap

def verify_pack(path):
    return audit_pack(path)[0]



def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("pack")
    a.add_argument("--dataset", required=True, type=Path, help="verified exporter output (nnue_data.py export)")
    a.add_argument("--teacher", type=Path, help="rescored directory (nnue_rescore.py); labels come from the teacher")
    a.add_argument("--out", required=True, type=Path)
    a.add_argument("--workers",type=int,default=1,help="parallel source shard audits")
    a.add_argument("--dedup", choices=("network", "none"), default="network",
                   help="network (default): drop rows whose stored position (occupancy, pieces, side to move) already occurred; none: keep the exporter's rows")
    v = sub.add_parser("verify")
    v.add_argument("--pack", required=True, type=Path)
    args = p.parse_args()
    if args.cmd == "pack":
        m = pack(args.dataset, args.out, args.teacher, args.dedup,workers=args.workers)
        print(canonical({"rows": m["rows"], "dropped": m["dropped"], "label_source": m["label_source"]}), end="")
    else:
        print(canonical(verify_pack(args.pack)), end="")


if __name__ == "__main__":
    main()


