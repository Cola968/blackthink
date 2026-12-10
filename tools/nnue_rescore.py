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
import subprocess

import chess
import chess.engine

from nnue_data import atomic_text, canonical, file_digest, read_json, verify_dataset

SCHEMA = 1
N4_SHA = "f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1"

def teacher_net(args):
    path = getattr(args, "teacher_net", None)
    if path is None:
        if getattr(args, "require_n4", False):
            raise ValueError("--require-n4 needs --teacher-net")
        return None
    path = Path(path).resolve()
    if getattr(args, "require_n4", False) and file_digest(path) != N4_SHA:
        raise ValueError("wrong N4 network hash")
    return path

def verify_net_load(binary, net, require_n4=False):
    """Blackthink's UCI configure alone does not detect a rejected EvalFile."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)
    if any(c in str(net) for c in ("\n", "\r")):
        raise ValueError("invalid network path")
    inp = f"uci\nsetoption name EvalFile value {net}\nisready\nquit\n"
    proc = subprocess.run([str(Path(binary).resolve())], input=inp, text=True,
                          capture_output=True, timeout=30, check=True)
    lines = proc.stdout.splitlines()
    expected = "info string EvalFile loaded: hidden 256" if require_n4 else "info string EvalFile loaded:"
    if not any((x == expected if require_n4 else x.startswith(expected)) for x in lines) or "readyok" not in lines or any("EvalFile rejected" in x for x in lines):
        raise ValueError("teacher did not acknowledge network load")

def add_teacher_net_args(p):
    p.add_argument("--teacher-net", type=Path, help="explicit own network (required for N4)")
    p.add_argument("--require-n4", action="store_true", help="enforce verified N4 SHA-256")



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
    net = teacher_net(args)
    return {"schema": SCHEMA, **({"teacher_net_sha256": file_digest(net), "teacher_net_path": str(net)} if net else {}), "source_manifest_sha256": file_digest(source / "manifest.json"),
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
    net = teacher_net(args)
    frozen = read_json(out / "config.json")
    expected_net = frozen.get("teacher_net_sha256")
    if file_digest(args.teacher) != frozen["teacher_sha256"]:
        raise ValueError("teacher binary changed")
    if net is not None and file_digest(net) != expected_net:
        raise ValueError("teacher net changed")
    if net is not None and entry["rows"]:
        verify_net_load(args.teacher, net, getattr(args, "require_n4", False))
    with tempfile.NamedTemporaryFile(mode="wb", dir=out, prefix=".rescore-", delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            if entry["rows"]:
                with chess.engine.SimpleEngine.popen_uci(str(Path(args.teacher).resolve()), timeout=60) as engine:
                    options = {}
                    if net is not None:
                        if "EvalFile" not in engine.options:
                            raise ValueError("teacher has no EvalFile option")
                        options["EvalFile"] = str(net)
                        if "EvalMode" in engine.options:
                            options["EvalMode"] = "nnue"
                    if "SyzygyPath" in engine.options:
                        options["SyzygyPath"] = ""
                    if "Threads" in engine.options:
                        options["Threads"] = 1
                    if "Hash" in engine.options:
                        options["Hash"] = args.hash_mb
                    if "UCI_LimitStrength" in engine.options:
                        options["UCI_LimitStrength"] = False
                    if "Skill Level" in engine.options:
                        options["Skill Level"] = engine.options["Skill Level"].max
                    engine.configure(options)
                    engine.ping()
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
            if file_digest(args.teacher) != frozen["teacher_sha256"]:
                raise ValueError("teacher binary changed during shard")
            if net is not None and file_digest(net) != expected_net:
                raise ValueError("teacher net changed during shard")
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
            add_teacher_net_args(sp)
            sp.add_argument("--teacher-source", required=True, help="exact provenance/version of teacher binary")
            sp.add_argument("--teacher-license", required=True, help="reviewed licensing/provenance note")
            sp.add_argument("--nodes", type=int, default=10000)
            sp.add_argument("--hash-mb", type=int, default=16)
    args = p.parse_args()
    result = rescore(args) if args.cmd == "rescore" else verify(args.source, args.out)
    print(canonical({"rows": result["rows"], "shards": len(result["files"])}), end="")


if __name__ == "__main__":
    main()
