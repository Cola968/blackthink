#!/usr/bin/env python3
"""Deterministic, provenance-bound old/new BTDATA1 mixture for N3.

Keep all non-overlapping validation positions, select exactly the requested train
quotas by seeded hash of the network key, preserve labels, and namespace game IDs.
Validation wins every cross-source duplicate; evaluation-opening keys are removed.
SQLite bounds memory use while selecting millions of rows.
"""
import argparse
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path

import chess
import nnue_pack as npk
from nnue_data import canonical, file_digest, read_json, atomic_text


def read_input(pack, dataset_manifest):
    pack = Path(pack)
    npk.verify_pack(pack)
    manifest = read_json(pack / "manifest.json")
    if file_digest(dataset_manifest) != manifest["source_manifest_sha256"]:
        raise ValueError("dataset manifest does not match pack provenance")
    source = read_json(dataset_manifest)
    if source.get("source_config_sha256") != hashlib.sha256(canonical(source["source_config"]).encode()).hexdigest():
        raise ValueError("source config hash mismatch")
    return manifest, source


def records(pack, manifest, split):
    for entry in manifest["files"]:
        if entry["split"] != split:
            continue
        with (Path(pack) / entry["file"]).open("rb") as stream:
            while rec := stream.read(32):
                if len(rec) != 32:
                    raise ValueError("truncated BTDATA record")
                yield rec


def opening_keys(paths):
    keys = set()
    for path in paths:
        for line in Path(path).read_text().splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            board = chess.Board()
            keys.add(npk.network_key(npk.pack_board(board, 0, 1, 0)))
            for move in line.split():
                board.push_uci(move)
                keys.add(npk.network_key(npk.pack_board(board, 0, 1, 0)))
    if not keys:
        raise ValueError("no excluded opening positions")
    return keys


def mix(old, new, old_manifest, new_manifest, out, train_rows, old_percent, seed, openings):
    out = Path(out)
    if out.exists():
        raise ValueError("output exists; refusing overwrite")
    if train_rows < 2 or not 0 < old_percent < 100:
        raise ValueError("invalid mixture")
    quotas = [train_rows * old_percent // 100, train_rows - train_rows * old_percent // 100]
    if min(quotas) < 1:
        raise ValueError("both sources need positive quotas")
    packs = [Path(old), Path(new)]
    inputs = [read_input(old, old_manifest), read_input(new, new_manifest)]
    old_cfg, new_cfg = [x[1]["source_config"] for x in inputs]
    if old_cfg["seed"] == new_cfg["seed"]:
        raise ValueError("new generation must use a disjoint seed")
    if not new_cfg.get("eval_file_sha256"):
        raise ValueError("new pack lacks an NNUE teacher hash")
    if old_cfg.get("eval_file_sha256") == new_cfg["eval_file_sha256"]:
        raise ValueError("new teacher must differ from old teacher")
    excluded = opening_keys(openings)
    out.parent.mkdir(parents=True, exist_ok=True)
    counts = {f"{split}_{source}_{reason}": 0 for split in ("validation", "train")
              for source in ("old", "new") for reason in ("accepted", "duplicate", "opening")}
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".mix-") as tmp:
        target = Path(tmp) / "output"
        target.mkdir()
        db = sqlite3.connect(Path(tmp) / "rows.sqlite")
        try:
            db.execute("CREATE TABLE rows (key BLOB PRIMARY KEY, split TEXT, src INTEGER, rank BLOB, rec BLOB) WITHOUT ROWID")
            for split in ("validation", "train"):
                # prefer old validation (frozen holdout), then new teacher train labels on cross-source duplicates
                order = (0, 1) if split == "validation" else (1, 0)
                for src in order:
                    prefix = f"{split}_{('old','new')[src]}_"
                    for rec in records(packs[src], inputs[src][0], split):
                        key = npk.network_key(rec)
                        if key in excluded:
                            counts[prefix + "opening"] += 1
                            continue
                        game_id = int.from_bytes(rec[28:], "little")
                        if game_id >= 2**31:
                            raise ValueError("input game index exceeds namespace range")
                        rec = rec[:28] + (game_id | (src << 31)).to_bytes(4, "little")
                        rank = hashlib.sha256(str(seed).encode() + b":" + key).digest()
                        added = db.execute("INSERT OR IGNORE INTO rows VALUES (?,?,?,?,?)",
                                           (key, split, src, rank, rec)).rowcount
                        counts[prefix + ("accepted" if added else "duplicate")] += 1
                    db.commit()
            files, totals, black = [], {"train": 0, "validation": 0}, 0
            chosen = {"train": {}, "validation": {}}
            for split in ("train", "validation"):
                for src in (0, 1):
                    available = counts[f"{split}_{('old','new')[src]}_accepted"]
                    limit = quotas[src] if split == "train" else available
                    if limit > available or limit == 0:
                        raise ValueError(f"{split} source {src}: need {limit}, have {available}")
                    name = f"{split}-{src:03d}.btd"
                    with (target / name).open("wb") as dst:
                        for (rec,) in db.execute("SELECT rec FROM rows WHERE split=? AND src=? ORDER BY rank,key LIMIT ?",
                                                 (split, src, limit)):
                            dst.write(rec)
                            black += rec[27]
                    files.append({"file": name, "split": split, "rows": limit,
                                  "source_rows": available, "sha256": file_digest(target / name)})
                    totals[split] += limit
                    chosen[split][("old", "new")[src]] = limit
            # Bind both sources and exclude-opening contents; no labels or weights fabricated.
            source_hashes = [file_digest(p / "manifest.json") for p in packs]
            manifest = {"schema": npk.SCHEMA, "format": "BTDATA1", "record_bytes": 32,
                        "label_source": "own_mixed_generations", "dedup": "network",
                        "source_manifest_sha256": hashlib.sha256(canonical(source_hashes).encode()).hexdigest(),
                        "teacher_manifest_sha256": None, "mixer_sha256": file_digest(__file__),
                        "input_pack_sha256": source_hashes,
                        "input_dataset_sha256": [file_digest(old_manifest), file_digest(new_manifest)],
                        "input_generation_configs": [old_cfg, new_cfg], "seed": seed, "old_percent": old_percent,
                        "opening_sha256": [file_digest(p) for p in openings],
                        "counts": counts, "selected": chosen, "files": files, "rows": totals,
                        "stm_black_fraction": round(black / sum(totals.values()), 4)}
            atomic_text(target / "manifest.json", canonical(manifest))
            npk.verify_pack(target)
            target.rename(out)
            return manifest
        finally:
            db.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("old", "new", "old-manifest", "new-manifest", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--train-rows", type=int, required=True)
    p.add_argument("--old-percent", type=int, default=25)
    p.add_argument("--seed", type=int, default=20261208)
    p.add_argument("--exclude-openings", type=Path, action="append", required=True)
    a = p.parse_args()
    m = mix(a.old, a.new, a.old_manifest, a.new_manifest, a.out,
            a.train_rows, a.old_percent, a.seed, a.exclude_openings)
    print(json.dumps({"rows": m["rows"], "selected": m["selected"], "counts": m["counts"]}, indent=2))


if __name__ == "__main__":
    main()
