#!/usr/bin/env python3
"""Independently audit N3 export positions against prior verified datasets."""
import argparse
import json
import sqlite3
import tempfile
from pathlib import Path

import nnue_data as nd


def key(fen):
    return nd.digest(" ".join(fen.split()[:4]).encode())


def rows(dataset):
    for shard in sorted(Path(dataset).glob("*.jsonl")):
        with shard.open(encoding="utf-8") as stream:
            for line in stream:
                yield json.loads(line)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", required=True, type=Path)
    p.add_argument("--exclude-dataset", required=True, type=Path, action="append")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    report = {"dataset": str(a.dataset), "dataset_manifest_sha256": nd.file_digest(a.dataset / "manifest.json"),
              "prior": [], "dataset_rows": 0, "prior_unique_positions": 0, "overlap_positions": 0}
    with tempfile.TemporaryDirectory() as tmp:
        db = sqlite3.connect(Path(tmp) / "audit.sqlite")
        db.execute("CREATE TABLE prior (key TEXT PRIMARY KEY) WITHOUT ROWID")
        db.execute("CREATE TABLE candidate (key TEXT PRIMARY KEY) WITHOUT ROWID")
        for path in a.exclude_dataset:
            manifest = nd.read_json(path / "manifest.json")
            before = db.total_changes
            for row in rows(path):
                db.execute("INSERT OR IGNORE INTO prior VALUES (?)", (key(row["fen"]),))
            db.commit()
            report["prior"].append({"manifest_sha256": nd.file_digest(path / "manifest.json"),
                                    "positions": sum(int(x["rows"]) for x in manifest["files"]),
                                    "new_unique_keys": db.total_changes - before})
        report["prior_unique_positions"] = db.execute("SELECT COUNT(*) FROM prior").fetchone()[0]
        duplicates = 0
        for row in rows(a.dataset):
            before = db.total_changes
            db.execute("INSERT OR IGNORE INTO candidate VALUES (?)", (key(row["fen"]),))
            if db.total_changes == before:
                duplicates += 1
        db.commit()
        report["dataset_rows"] = db.execute("SELECT COUNT(*) FROM candidate").fetchone()[0]
        report["candidate_duplicates"] = duplicates
        report["overlap_positions"] = db.execute(
            "SELECT COUNT(*) FROM candidate JOIN prior USING (key)").fetchone()[0]
        db.close()
    report["result"] = "PASS" if report["overlap_positions"] == 0 and report["candidate_duplicates"] == 0 else "FAIL"
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    if report["result"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
