"""Complete AG01's frozen V3 dev reference without changing AG05's smaller panel.

Linux private worker. Plan and verify never invoke the teacher or write data.
An external review and live coordinator lease are required to run missing rows.
"""
import argparse
import csv
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess

from night_plan import GEN13, digest, need, plan, sha
from run_night_train import check_live

NODES = 200_000
DRIVER = "4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c"
SOURCE = "AG05-FRESH-V3-NORMAL-20261225T2050Z"
BATCH = 32
OUTPUT = "oracle-v3-full-dev200k"
BINDING = "BT-ORACLE-V3-DEV-EXTENSION-v1"


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def keyed(rows):
    by_id = {r["id"]: r for r in rows}
    need(len(by_id) == len(rows), "duplicate identity")
    return by_id


def validate_score(item):
    need(type(item["cp"]) is int and abs(item["cp"]) < 30_000 and
         item["actual_nodes"] == NODES and item["label_exact"] is True,
         "incomplete, non-exact or mate reference")


def align(ids, metadata, history, subset, frozen):
    """Use plan order exclusively. Never select by score, replace or resample."""
    import chess

    need(2500 <= len(ids) <= 3000 and len(set(ids)) == len(ids), "full dev size")
    need(set(ids) == {k for k, v in metadata.items() if v["split"] == "validation"},
         "incomplete validation membership")
    need(set(history) == {k for k, v in metadata.items() if v["split"] != "test"},
         "history coverage")
    old = keyed(subset)
    need(512 <= len(old) <= len(frozen) <= 768 and len(keyed(frozen)) == len(frozen),
         "original panel size")
    expected = [r for r in frozen if r["id"] in history]
    need([r["id"] for r in expected] == list(old),
         "missing/rejected frozen reference; do not retry an excluded row")
    need(len({r["game_id"] for r in subset}) == len(subset), "repeated original game")
    need(set(old) <= set(ids), "non-dev reference")
    for r in expected:
        h = history[r["id"]]
        need(h["history_sha256"] == r["history_sha256"] and h["game_sha256"] == r["game_id"],
             "frozen history changed")
    missing = []
    for key in ids:
        meta, h = metadata[key], history[key]
        moves = h["history_moves"]
        need(h["split"] == meta["split"] == "validation" and
             meta["game_id"] == h["game_sha256"] and meta["game_index"] == h["game_index"] and
             meta["canonical_id"] == h["canonical_sha256"] and
             meta["state_id"] == h["history_sha256"] == digest(moves) and
             key == digest([meta["game_id"], len(moves), meta["canonical_id"]]),
             "wrong game, split or history")
        board = chess.Board()
        for uci in moves:
            move = chess.Move.from_uci(uci)
            need(move in board.legal_moves, "illegal replay")
            board.push(move)
        need(board.fen(en_passant="fen") == h["true_fen"] and board.is_valid(),
             "dev full FEN mismatch")
        if key in old:
            validate_score(old[key])
            need(old[key]["game_id"] == meta["game_id"] and old[key]["fen"] == h["true_fen"],
                 "original reference state changed")
        else:
            missing.append(h)
    return old, missing


def prepare(root, plan_path, label_verify, original_verify, gate_hash):
    folder = root / "day25-expansion"
    admitted = folder / "agent05-v3-normal-admitted"
    labels = folder / "agent05-v3-normal-20k"
    dev = folder / "agent05-v3-normal-devref200k"
    gate_file, rows_file = admitted / "H512-INPUT-GATE.json", admitted / "ROWS.jsonl"
    need(sha(gate_file) == gate_hash, "wrong admission")
    gate, frozen_plan = read(gate_file), read(plan_path)
    need(gate["source_scope"] == "V3_NORMAL" and gate["source_run"] == SOURCE and
         gate["teacher_nodes"] == 20000, "only admitted V3 normal 20k")
    need(sha(rows_file) == gate["rows_sha256"] and
         sha(label_verify) == gate["label_gate_sha256"] and
         sha(original_verify) == gate["new_dev_reference_receipt_sha256"], "wrong input pins")
    rows = lines(rows_file)
    built = plan(rows, gate, False)
    built.update(gate_sha256=gate_hash, rows_sha256=gate["rows_sha256"])
    need(frozen_plan == built, "changed AG01 plan")
    lv, dv = read(label_verify), read(original_verify)
    need(lv["independent_replay"] is True and lv["status"] == "LABEL_PACK_REVIEW_PENDING"
         and dv["independent_replay"] is True and dv["status"] == "DEV_REFERENCE_REVIEW_PENDING"
         and dv["label_verify_sha256"] == sha(label_verify) and dv["whole_game_disjoint"] is True
         and dv["scope"] == "independent_dev_reference" and dv["teacher_gen13_sha256"] == GEN13
         and dv["teacher_nodes"] == NODES and dv["training_authorized"] is False,
         "missing AG05/07 verification")
    history = labels / "FULL-HISTORY.jsonl"
    orig_plan = labels / "DEV-REFERENCE-PLAN.jsonl"
    original = dev / "DEV-REFERENCE.jsonl"
    need(sha(history) == lv["full_history_sha256"] and
         sha(orig_plan) == lv["new_dev_reference_plan_sha256"] and
         sha(original) == dv["data_sha256"], "modified AG05 artifacts")
    ids = built["common_dev"]["ordered_ids"]
    old, missing = align(ids, keyed(rows), keyed(lines(history)), lines(original), lines(orig_plan))
    need(dv["rows"] == len(old) and not dv["excluded"] and dv["actual_nodes"] == NODES * len(old),
         "rejected or unaccounted original rows")
    spec = dict(schema=BINDING, script_sha256=sha(Path(__file__)), plan_sha256=sha(plan_path),
                original_verify_sha256=sha(original_verify), original_data_sha256=sha(original),
                label_verify_sha256=sha(label_verify), history_sha256=sha(history),
                gate_sha256=gate_hash, teacher_gen13_sha256=GEN13, driver_sha256=DRIVER,
                dev_order_sha256=digest(ids), missing_ids_sha256=digest([r["id"] for r in missing]),
                rows=len(ids), reused=len(old), missing=len(missing), extra_node_cap=len(missing)*NODES,
                budget_eur=0, threads=1, dev_only=True, training_authorized=False,
                production_approved=False, champion_approved=False)
    return spec, ids, old, missing


def request_bytes(offset, batch):
    return "".join(f"{offset+i} {' '.join(h['history_moves'])}\n"
                   for i, h in enumerate(batch)).encode()


def decode(raw, offset, batch):
    import chess
    parsed = csv.DictReader(io.StringIO(raw), delimiter="\t")
    cols = {"position", "actual_nodes", "depth", "bestmove", "score", "search_ns"}
    need(len(parsed.fieldnames or []) == len(cols) and set(parsed.fieldnames) == cols,
         "unexpected teacher header")
    output = []
    for i, (h, result) in enumerate(zip(batch, parsed, strict=True), offset):
        need(set(result) == cols and int(result["position"]) == i and
             int(result["depth"]) >= 2 and int(result["search_ns"]) >= 0, "wrong teacher row")
        board = chess.Board(h["true_fen"])
        need(chess.Move.from_uci(result["bestmove"]) in board.legal_moves, "illegal teacher move")
        ref = dict(id=h["id"], game_id=h["game_sha256"], fen=h["true_fen"],
                   cp=int(result["score"]), actual_nodes=int(result["actual_nodes"]), label_exact=True)
        validate_score(ref)
        output.append(ref)
    return output


def seal(path, content, write):
    need(not path.is_symlink(), "symlink in output")
    if path.exists():
        need(path.read_bytes() == content, "immutable file differs: " + path.name)
        return
    need(write, "missing verified artifact: " + path.name)
    tmp = path.with_name(".pending-" + path.name)
    with tmp.open("xb") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.link(tmp, path)
    tmp.unlink()
    need(path.read_bytes() == content, "readback failed")


def compute(root, prepared, execute=False, lease=None, lease_sha=None):
    """Rebuild from sealed raw outputs in verify mode; no second search."""
    import fcntl
    spec, ids, old, missing = prepared
    out = root / "day25-expansion" / OUTPUT
    driver, net = root / "gen17-night/deep_teacher_history", root / "gen17-recovery/gen13-c0.bnn"
    need(sha(driver) == DRIVER and sha(net) == GEN13, "teacher binary or network mismatch")
    if execute:
        need(lease and lease_sha and sha(lease) == lease_sha, "no pinned lease")
        auth = read(lease)
        check_live(auth, lease, lease_sha)
        required = dict(schema="BT-ORACLE-DEV-LEASE-v1", coordinator="Ram Dotman",
                        review_by="AG07", spec_sha256=digest(spec), budget_eur=0, threads=1,
                        local_only=True, dev_completion_authorized=True, training_authorized=False,
                        production_approved=False, champion_approved=False, out=str(out.resolve()))
        need(all(type(auth.get(k)) is type(v) and auth[k] == v for k,v in required.items())
             and auth.get("machine_lease_id"), "coordinator lease and AG07 review required")
        out.mkdir(mode=0o700, exist_ok=True)
    need(out.is_dir() and not out.is_symlink(), "missing or unsafe output folder")
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        names = [f"RAW-{i:06d}.json" for i in range(0, len(missing), BATCH)]
        present = {x.name for x in out.iterdir()}
        need(not (present - set(names) - {"SPEC.json", "FULL-DEV.jsonl"}),
             "foreign/partial file in output")
        existing = [n for n in names if n in present]
        need(existing == names[:len(existing)] and
             ("FULL-DEV.jsonl" not in present or existing == names) and
             (not present or "SPEC.json" in present), "noncontiguous run")
        seal(out / "SPEC.json", encode(spec)+b"\n", execute)
        combined = old.copy()
        raw_hashes = []
        for offset in range(0, len(missing), BATCH):
            path = out / names[offset // BATCH]
            batch = missing[offset:offset+BATCH]
            data = request_bytes(offset, batch)
            pin = hashlib.sha256(data).hexdigest()
            need(not path.is_symlink(), "unsafe batch")
            if not path.exists():
                need(execute, "verify cannot launch a search")
                check_live(auth, lease, lease_sha)
                space = shutil.disk_usage(out)
                need(space.free >= max(2**31, (space.total+9)//10) + 720*2**20, "storage reserve")
                expiry = datetime.datetime.fromisoformat(auth["expires_utc"].replace("Z","+00:00"))
                remaining = (expiry - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
                need(remaining > 1, "lease expiry")
                # Leave a marker on timeout/failure so an unknown amount of work is never retried silently.
                marker = out / ".pending-search"
                with marker.open("xb") as f:
                    f.write(pin.encode())
                proc = subprocess.run([str(driver), str(net), str(NODES)], input=data,
                                      env={**os.environ,"OMP_NUM_THREADS":"1"},
                                      capture_output=True, timeout=min(remaining, 240), check=True)
                need(len(proc.stdout) <= 2**20 and len(proc.stderr) <= 65536, "oversize driver response")
                raw = dict(input_sha256=pin, spec_sha256=digest(spec), stdout=proc.stdout.decode(),
                           stderr=proc.stderr.decode(), lease_sha256=lease_sha, exit=proc.returncode)
                seal(path, encode(raw)+b"\n", True)
                marker.unlink()
                check_live(auth, lease, lease_sha)
            raw = read(path)
            need(raw["input_sha256"] == pin and raw["spec_sha256"] == digest(spec) and
                 raw["exit"] == 0 and len(raw["lease_sha256"]) == 64, "raw receipt mismatch")
            raw_hashes.append(sha(path))
            for r in decode(raw["stdout"], offset, batch):
                need(r["id"] not in combined, "duplicate reference")
                combined[r["id"]] = r
        need(set(combined) == set(ids), "incomplete panel")
        buf = b"".join(encode(combined[k])+b"\n" for k in ids)
        final = out / "FULL-DEV.jsonl"
        seal(final, buf, execute)
        if execute:
            os.fsync(fd)
        return dict(spec=spec, raw_hashes_sha256=digest(raw_hashes), data_sha256=sha(final),
                    extra_actual_nodes=len(missing)*NODES, total_actual_nodes=len(ids)*NODES,
                    mode="execute" if execute else "verify", status="REVIEW_PENDING")
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "plan", "label-verify", "devref-verify"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--gate-sha", required=True)
    parser.add_argument("--mode", choices=["plan", "execute", "verify"], default="plan")
    parser.add_argument("--lease", type=Path)
    parser.add_argument("--lease-sha")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    prepared = prepare(root, args.plan, args.label_verify, args.devref_verify, args.gate_sha)
    if args.mode == "plan":
        print(json.dumps({"spec":prepared[0], "spec_sha256":digest(prepared[0])}, sort_keys=True))
    else:
        print(json.dumps(compute(root, prepared, args.mode == "execute", args.lease,
                                 args.lease_sha), sort_keys=True))


if __name__ == "__main__":
    main()
