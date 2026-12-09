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


def pack(source, out, teacher=None, dedup="network"):
    source, out = Path(source), Path(out)
    if out.exists():
        raise ValueError("pack directory must not exist; never overwrite a dataset")
    verify_dataset(source)  # full audit of the source (checksums, split, leakage) before anything is converted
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
                board = chess.Board(row["fen"])
                rec = pack_board(board, score, wdl_of(row["result_stm"]), row["game_index"])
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


def verify_pack(path):
    path = Path(path)
    m = read_json(path / "manifest.json")
    if m["schema"] != SCHEMA or m["format"] != "BTDATA1" or m["record_bytes"] != 32:
        raise ValueError("unsupported pack manifest")
    names = {f["file"] for f in m["files"]}
    if {p.name for p in path.glob("*.btd")} != names or len(names) != len(m["files"]):
        raise ValueError("missing/extra shard files")
    games = {"train": set(), "validation": set()}
    total = {"train": 0, "validation": 0}
    seen_keys, dups = set(), 0
    for f in m["files"]:
        p = path / f["file"]
        if file_digest(p) != f["sha256"]:
            raise ValueError(f"checksum mismatch: {f['file']}")
        data = p.read_bytes()
        if len(data) != 32 * f["rows"]:
            raise ValueError(f"size mismatch: {f['file']}")
        if not f["file"].startswith(f["split"] + "-"):
            raise ValueError("shard name does not match its split")
        for off in range(0, len(data), 32):
            rec = data[off:off + 32]
            occ, nib, _score, wdl, _stm, game = RECORD.unpack(rec)
            # Same occupied-nibble checks as unpack_record, without building
            # an unused per-square dictionary and chess.Piece objects.
            count = occ.bit_count()
            if count > 32:
                raise ValueError("invalid occupancy")
            for k in range(count):
                if (nib[k // 2] >> (4 * (k % 2)) & 15) > 11:
                    raise ValueError("invalid piece code")
            if wdl not in (0, 1, 2, WDL_UNKNOWN):
                raise ValueError("invalid wdl")
            games[f["split"]].add(game)
            key = network_key(rec)
            dups += key in seen_keys
            seen_keys.add(key)
        total[f["split"]] += f["rows"]
    if games["train"] & games["validation"]:
        raise ValueError("train/validation share a game: leakage")
    if total != m["rows"]:
        raise ValueError("row totals differ from the manifest")
    if m.get("dedup") == "network" and dups:
        raise ValueError(f"{dups} rows share a network key although the pack claims network de-duplication")
    return {"rows": total, "label_source": m["label_source"], "manifest_sha256": file_digest(path / "manifest.json")}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("pack")
    a.add_argument("--dataset", required=True, type=Path, help="verified exporter output (nnue_data.py export)")
    a.add_argument("--teacher", type=Path, help="rescored directory (nnue_rescore.py); labels come from the teacher")
    a.add_argument("--out", required=True, type=Path)
    a.add_argument("--dedup", choices=("network", "none"), default="network",
                   help="network (default): drop rows whose stored position (occupancy, pieces, side to move) already occurred; none: keep the exporter's rows")
    v = sub.add_parser("verify")
    v.add_argument("--pack", required=True, type=Path)
    args = p.parse_args()
    if args.cmd == "pack":
        m = pack(args.dataset, args.out, args.teacher, args.dedup)
        print(canonical({"rows": m["rows"], "dropped": m["dropped"], "label_source": m["label_source"]}), end="")
    else:
        print(canonical(verify_pack(args.pack)), end="")


if __name__ == "__main__":
    main()

