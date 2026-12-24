#!/usr/bin/env python3
"""Preserve self-play data and add independent, auditable UCI teacher labels."""
import argparse
import contextlib
import itertools
import json
import os
from pathlib import Path
import platform
import tempfile

import chess
import chess.engine

from nnue_data import atomic_text, canonical, file_digest, read_json, verify_dataset

SCHEMA = 1


def teacher_label(engine, board, nodes):
    # FEN-only evaluation has no pre-FEN repetition history. Each position starts
    # a separate UCI game to avoid search-history/order dependencies.
    info = engine.analyse(board, chess.engine.Limit(nodes=nodes), game=object(),
                          info=chess.engine.INFO_ALL)
    if info.get("lowerbound") or info.get("upperbound"):
        raise ValueError("teacher returned a bound, not an exact search score")
    score = info.get("score")
    pv = info.get("pv", [])
    if score is None or not pv or not board.is_legal(pv[0]):
        raise ValueError("teacher omitted score or legal PV move")
    pov = score.pov(board.turn)
    label = {"score_cp": pov.score(), "mate": pov.mate(), "bestmove": pv[0].uci(),
             "nodes": info.get("nodes"), "depth": info.get("depth")}
    validate_label(label, board)
    return label


def validate_label(label, board):
    if set(label) != {"score_cp", "mate", "bestmove", "nodes", "depth"}:
        raise ValueError("invalid teacher label fields")
    cp, mate = label["score_cp"], label["mate"]
    if (cp is None) == (mate is None) or type(cp if cp is not None else mate) is not int:
        raise ValueError("expected exactly one integer cp/mate")
    for key in ("nodes", "depth"):
        if type(label[key]) is not int or label[key] <= 0:
            raise ValueError(f"teacher omitted positive {key}")
    if not board.is_legal(board.parse_uci(label["bestmove"])):
        raise ValueError("illegal teacher move")


def verify_shard(source, out, entry):
    name = entry["file"]
    path = out / name
    receipt = read_json(out / (name + ".receipt.json"))
    if receipt != {"file": name, "rows": entry["rows"],
                   "source_sha256": entry["sha256"], "sha256": file_digest(path),
                   "config_sha256": file_digest(out / "config.json")}:
        raise ValueError(f"teacher receipt mismatch: {name}")
    count = 0
    with (source / name).open(encoding="utf-8") as original, path.open(encoding="utf-8") as rescored:
        for a, b in itertools.zip_longest(original, rescored):
            if a is None or b is None:
                raise ValueError("teacher row count mismatch")
            src, dst = json.loads(a), json.loads(b)
            label = dst.pop("teacher")
            if src != dst:
                raise ValueError("original sample modified")
            validate_label(label, chess.Board(src["fen"]))
            count += 1
    if count != entry["rows"]:
        raise ValueError("teacher row count mismatch")
    return receipt


def check_paths(source, out):
    source, out = Path(source).resolve(), Path(out).resolve()
    if source == out or source in out.parents or out in source.parents:
        raise ValueError("source and output must be separate directories")
    return source, out


def dataset_manifest(source):
    verify_dataset(source)
    return read_json(source / "manifest.json")


def config_for(args, source):
    if args.nodes <= 0 or args.hash_mb <= 0:
        raise ValueError("positive node and hash budget required")
    if not all(x.strip() for x in (args.teacher_source, args.teacher_license)):
        raise ValueError("teacher source/version and license required")
    return {"schema": SCHEMA, "source_manifest_sha256": file_digest(source / "manifest.json"),
            "teacher_sha256": file_digest(args.teacher),
            "teacher_source": args.teacher_source, "teacher_license": args.teacher_license,
            "nodes": args.nodes, "hash_mb": args.hash_mb, "threads": 1,
            "position_context": "FEN-only", "python": platform.python_version(),
            "python_chess": chess.__version__, "rescoring_sha256": file_digest(__file__)}


@contextlib.contextmanager
def lock(out):
    path = out / ".writer"
    try:
        path.mkdir()
    except FileExistsError as exc:
        raise ValueError("output already locked; check for a live writer before removal") from exc
    try:
        yield
    finally:
        path.rmdir()


def generate_shard(source, out, entry, args):
    name = entry["file"]
    with tempfile.NamedTemporaryFile(mode="wb", dir=out, prefix=".rescore-", delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            if entry["rows"]:
                with chess.engine.SimpleEngine.popen_uci(str(Path(args.teacher).resolve()), timeout=60) as engine:
                    options = {}
                    if "Threads" in engine.options:
                        options["Threads"] = 1
                    if "Hash" in engine.options:
                        options["Hash"] = args.hash_mb
                    if "UCI_LimitStrength" in engine.options:
                        options["UCI_LimitStrength"] = False
                    if "Skill Level" in engine.options:
                        options["Skill Level"] = engine.options["Skill Level"].max
                    engine.configure(options)
                    identity = {"id": engine.id, "options": options}
                    identity_path = out / "teacher.json"
                    if identity_path.exists() and read_json(identity_path) != identity:
                        raise ValueError("teacher identity/options changed")
                    if not identity_path.exists():
                        atomic_text(identity_path, canonical(identity))
                    with (source / name).open(encoding="utf-8") as stream:
                        for line in stream:
                            row = json.loads(line)
                            if "teacher" in row:
                                raise ValueError("source already contains teacher labels")
                            row["teacher"] = teacher_label(engine, chess.Board(row["fen"]), args.nodes)
                            tmp.write(canonical(row).encode())
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()  # required before replacement on Windows
            os.replace(temporary, out / name)
            receipt = {"file": name, "rows": entry["rows"],
                       "source_sha256": entry["sha256"], "sha256": file_digest(out / name),
                       "config_sha256": file_digest(out / "config.json")}
            atomic_text(out / (name + ".receipt.json"), canonical(receipt))
        finally:
            temporary.unlink(missing_ok=True)
    return verify_shard(source, out, entry)


def verify(source, out):
    source, out = check_paths(source, out)
    manifest = dataset_manifest(source)
    config = read_json(out / "config.json")
    if config["schema"] != SCHEMA or config["source_manifest_sha256"] != file_digest(source / "manifest.json"):
        raise ValueError("source/config mismatch")
    final = read_json(out / "manifest.json")
    receipts = [verify_shard(source, out, entry) for entry in manifest["files"]]
    names = {e["file"] for e in manifest["files"]}
    if {p.name for p in out.glob("*.jsonl")} != names:
        raise ValueError("unexpected shard")
    if final != {"schema": SCHEMA, "config_sha256": file_digest(out / "config.json"),
                 "teacher_sha256": file_digest(out / "teacher.json"), "files": receipts,
                 "rows": sum(e["rows"] for e in receipts)}:
        raise ValueError("final manifest mismatch")
    return final


def rescore(args):
    source, out = check_paths(args.source, args.out)
    manifest = dataset_manifest(source)
    if not sum(e["rows"] for e in manifest["files"]):
        raise ValueError("empty dataset")
    config = config_for(args, source)
    out.mkdir(parents=True, exist_ok=True)
    with lock(out):
        cp = out / "config.json"
        if cp.exists():
            if read_json(cp) != config:
                raise ValueError("resume rejected: source, teacher or settings changed")
        else:
            if any(p.name != ".writer" for p in out.iterdir()):
                raise ValueError("new output directory must be empty")
            atomic_text(cp, canonical(config))
        if (out / "manifest.json").exists():
            return verify(source, out)
        receipts = []
        for entry in manifest["files"]:
            name = entry["file"]
            if (out / (name + ".receipt.json")).exists():
                receipt = verify_shard(source, out, entry)
            else:
                # An interrupted shard without a receipt is regenerated.
                receipt = generate_shard(source, out, entry, args)
            receipts.append(receipt)
            print(f"{name}: {entry['rows']} verified teacher labels", flush=True)
        final = {"schema": SCHEMA, "config_sha256": file_digest(cp),
                 "teacher_sha256": file_digest(out / "teacher.json"), "files": receipts,
                 "rows": sum(e["rows"] for e in receipts)}
        atomic_text(out / "manifest.json", canonical(final))
        return verify(source, out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("rescore", "verify"):
        sp = sub.add_parser(name)
        sp.add_argument("--source", required=True, type=Path)
        sp.add_argument("--out", required=True, type=Path)
        if name == "rescore":
            sp.add_argument("--teacher", required=True, type=Path)
            sp.add_argument("--teacher-source", required=True, help="exact provenance/version of teacher binary")
            sp.add_argument("--teacher-license", required=True, help="reviewed licensing/provenance note")
            sp.add_argument("--nodes", type=int, default=10000)
            sp.add_argument("--hash-mb", type=int, default=16)
    args = p.parse_args()
    result = rescore(args) if args.cmd == "rescore" else verify(args.source, args.out)
    print(canonical({"rows": result["rows"], "shards": len(result["files"])}), end="")


if __name__ == "__main__":
    main()
