#!/usr/bin/env python3
"""N4 teacher-qualification pilot (labels on a fixed, game-stratified subset).

Separate from the immutable 25M pack: reads the exported JSONL set, never
modifies it. Three stages, each deterministic and restart-safe:

  select  choose whole games by hash (no adjacent-ply leakage), write pilot.jsonl + manifest
  label   re-label every selected FEN with a UCI teacher at fixed nodes (own net only)
  report  compare teacher labels with the original labels (score delta, move agreement, phase)

Original labels came from the same engine binary with the N3 net at 4000 nodes, so
this isolates (net, nodes). It makes no strength claim; strength is decided only by
paired matches of a net trained on these labels.
"""
import argparse
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def game_selected(game_index, seed, rate_ppm):
    d = hashlib.sha256(f"{seed}:{game_index}".encode()).digest()
    return int.from_bytes(d[:4], "big") % 1_000_000 < rate_ppm


def select(a):
    src, out = Path(a.source), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in a.shards:
        with (src / name).open(encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if game_selected(r["game_index"], a.seed, a.rate_ppm):
                    rows.append(r)
    # Cap by whole games (never cut a game): take games in hash order until the cap is reached.
    by_game = {}
    for r in rows:
        by_game.setdefault(r["game_index"], []).append(r)
    kept = []
    for g in sorted(by_game, key=lambda g: hashlib.sha256(f"order:{a.seed}:{g}".encode()).hexdigest()):
        if len(kept) + len(by_game[g]) <= a.max_rows:
            kept += by_game[g]
    rows = sorted(kept, key=lambda r: r["position_id"])
    if len(rows) < a.max_rows // 2:
        sys.exit(f"selection too small ({len(rows)}); raise --rate-ppm")
    text = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in rows)
    write_atomic(out / "pilot.jsonl", text)
    phases = {}
    for r in rows:
        phases[r["phase"]] = phases.get(r["phase"], 0) + 1
    manifest = {"schema": 1, "source": str(src), "source_manifest_sha256": sha_file(src / "manifest.json"),
                "shards": a.shards, "seed": a.seed, "rate_ppm": a.rate_ppm, "rows": len(rows),
                "games": len({r["game_index"] for r in rows}), "phases": phases,
                "pilot_sha256": sha_file(out / "pilot.jsonl")}
    write_atomic(out / "pilot-manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps(manifest, indent=2))


def _label_chunk(job):
    engine_path, net, nodes, hash_mb, rows = job
    import chess
    import chess.engine
    out = []
    with chess.engine.SimpleEngine.popen_uci(engine_path, timeout=120) as eng:
        opts = {"Hash": hash_mb, "EvalFile": net}
        if "Threads" in eng.options:
            opts["Threads"] = 1
        eng.configure(opts)
        for r in rows:
            board = chess.Board(r["fen"])
            info = eng.analyse(board, chess.engine.Limit(nodes=nodes), game=object(), info=chess.engine.INFO_ALL)
            if info.get("lowerbound") or info.get("upperbound") or not info.get("pv"):
                raise ValueError(f"inexact teacher result for {r['position_id']}")
            pov = info["score"].pov(board.turn)
            mv = info["pv"][0]
            if not board.is_legal(mv):
                raise ValueError("illegal teacher move")
            out.append({"position_id": r["position_id"], "score_cp": pov.score(), "mate": pov.mate(),
                        "bestmove": mv.uci(), "nodes": info.get("nodes"), "depth": info.get("depth")})
    return out


def label(a):
    out = Path(a.out)
    rows = [json.loads(x) for x in (out / "pilot.jsonl").read_text(encoding="utf-8").splitlines()]
    if a.limit:
        rows = rows[: a.limit]
    manifest = json.loads((out / "pilot-manifest.json").read_text(encoding="utf-8"))
    if sha_file(out / "pilot.jsonl") != manifest["pilot_sha256"]:
        sys.exit("pilot.jsonl changed since selection")
    tag = f"teacher-n{a.nodes}" + ("-limit%d" % a.limit if a.limit else "")
    target = out / f"{tag}.jsonl"
    if target.exists():
        sys.exit(f"{target} exists; refusing to overwrite")
    chunk = max(1, math.ceil(len(rows) / (a.workers * 8)))
    jobs = [(a.engine, a.net, a.nodes, a.hash_mb, rows[i:i + chunk]) for i in range(0, len(rows), chunk)]
    t0 = time.monotonic()
    labels = []
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for part in pool.map(_label_chunk, jobs):  # ordered -> deterministic output
            labels += part
    wall = time.monotonic() - t0
    text = "".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in labels)
    write_atomic(target, text)
    meta = {"labels": len(labels), "wall_s": round(wall, 1), "workers": a.workers,
            "positions_per_s": round(len(labels) / wall, 2), "cpu_s_per_position": round(wall * a.workers / len(labels), 4),
            "nodes_limit": a.nodes, "engine_sha256": sha_file(a.engine), "net_sha256": sha_file(a.net),
            "labels_sha256": sha_file(target), "pilot_sha256": manifest["pilot_sha256"]}
    write_atomic(out / f"{tag}.meta.json", json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(json.dumps(meta, indent=2))


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None


def validated_report_inputs(out, labels):
    """Only compare the exact, hash-bound pilot and its complete labelled prefix."""
    pilot = out / "pilot.jsonl"
    manifest = json.loads((out / "pilot-manifest.json").read_text(encoding="utf-8"))
    match = re.fullmatch(r"teacher-n([1-9]\d*)(?:-limit([1-9]\d*))?", labels.stem)
    if not match:
        raise ValueError("expected a teacher-nN[-limitN].jsonl label file")
    meta = json.loads(labels.with_suffix(".meta.json").read_text(encoding="utf-8"))
    pilot_hash = sha_file(pilot)
    if pilot_hash != manifest["pilot_sha256"] or pilot_hash != meta["pilot_sha256"]:
        raise ValueError("pilot hash mismatch")
    if sha_file(labels) != meta["labels_sha256"]:
        raise ValueError("label hash mismatch")
    if meta["nodes_limit"] != int(match.group(1)):
        raise ValueError("node budget mismatch")
    rows = [json.loads(x) for x in pilot.read_text(encoding="utf-8").splitlines()]
    lab = [json.loads(x) for x in labels.read_text(encoding="utf-8").splitlines()]
    ids = [r["position_id"] for r in rows]
    if len(set(ids)) != len(ids) or manifest["rows"] != len(ids):
        raise ValueError("pilot has duplicate IDs or wrong count")
    expected = ids[:int(match.group(2))] if match.group(2) else ids
    if not expected or [r["position_id"] for r in lab] != expected or meta["labels"] != len(lab):
        raise ValueError("labels are incomplete, duplicated, reordered or from another pilot")
    for t in lab:
        if t["mate"] is None and (type(t["score_cp"]) not in (int, float) or not math.isfinite(t["score_cp"])):
            raise ValueError("invalid teacher centipawn score")
    return dict(zip(ids, rows)), lab


def report(a):
    out, labels = Path(a.out), Path(a.labels)
    orig, lab = validated_report_inputs(out, labels)
    res = {"rows": len(lab), "mate_rows": 0, "by_phase": {},
           "domain_audit": {"score_limit_cp": 1000, "by_phase": {}}}
    deltas, agree = [], 0
    by = {}
    for t in lab:
        o = orig[t["position_id"]]
        old_mate, new_mate = o.get("mate") is not None, t["mate"] is not None
        if not old_mate and (type(o.get("score_cp")) not in (int, float) or not math.isfinite(o["score_cp"])):
            raise ValueError("invalid original centipawn score")
        domain = res["domain_audit"]["by_phase"].setdefault(o["phase"],
                    {"rows": 0, "original_over_limit": 0, "teacher_over_limit": 0,
                     "either_over_limit": 0, "either_mate": 0})
        old_over = not old_mate and abs(o["score_cp"]) > 1000
        new_over = not new_mate and abs(t["score_cp"]) > 1000
        domain["rows"] += 1
        domain["original_over_limit"] += int(old_over)
        domain["teacher_over_limit"] += int(new_over)
        domain["either_over_limit"] += int(old_over or new_over)
        domain["either_mate"] += int(old_mate or new_mate)
        if old_mate or new_mate:
            res["mate_rows"] += 1
            continue
        d = t["score_cp"] - o["score_cp"]
        deltas.append(d)
        ag = t["bestmove"] == o["bestmove"]
        agree += ag
        b = by.setdefault(o["phase"], {"d": [], "a": 0, "n": 0, "ta": [], "sign_flips": 0})
        b["d"].append(d); b["a"] += ag; b["n"] += 1; b["ta"].append(abs(d))
        b["sign_flips"] += int((o["score_cp"] > 50 and t["score_cp"] < -50) or
                               (o["score_cp"] < -50 and t["score_cp"] > 50))
    n = len(deltas)
    res["compared"] = n
    res["score_delta_cp"] = {"mean": round(statistics.fmean(deltas), 2), "median": statistics.median(deltas),
                             "stdev": round(statistics.pstdev(deltas), 2),
                             "abs_p50": pct([abs(d) for d in deltas], .5), "abs_p90": pct([abs(d) for d in deltas], .9),
                             "abs_p99": pct([abs(d) for d in deltas], .99)} if n else None
    res["bestmove_agreement"] = round(agree / n, 4) if n else None
    res["teacher_depth_mean"] = round(statistics.fmean(t["depth"] for t in lab), 2)
    res["teacher_nodes_mean"] = round(statistics.fmean(t["nodes"] for t in lab), 1)
    for ph, b in sorted(by.items()):
        res["by_phase"][ph] = {"n": b["n"], "mean_delta": round(statistics.fmean(b["d"]), 2),
                               "abs_p90": pct(b["ta"], .9), "agreement": round(b["a"] / b["n"], 4),
                               "strong_sign_flips": b["sign_flips"]}
    res["labels_sha256"] = sha_file(labels)
    write_atomic(labels.with_suffix(".report.json"), json.dumps(res, indent=2, sort_keys=True) + "\n")
    print(json.dumps(res, indent=2, sort_keys=True))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("--source", required=True); s.add_argument("--out", required=True)
    s.add_argument("--shards", nargs="+", default=["train-000.jsonl", "train-001.jsonl", "train-002.jsonl", "train-003.jsonl"])
    s.add_argument("--seed", type=int, default=20261210)
    s.add_argument("--rate-ppm", type=int, default=7000)
    s.add_argument("--max-rows", type=int, default=20000)
    s.set_defaults(fn=select)
    l = sub.add_parser("label")
    l.add_argument("--out", required=True); l.add_argument("--engine", required=True); l.add_argument("--net", required=True)
    l.add_argument("--nodes", type=int, default=40000); l.add_argument("--hash-mb", type=int, default=64)
    l.add_argument("--workers", type=int, default=1); l.add_argument("--limit", type=int, default=0)
    l.set_defaults(fn=label)
    r = sub.add_parser("report")
    r.add_argument("--out", required=True); r.add_argument("--labels", required=True)
    r.set_defaults(fn=report)
    a = p.parse_args()
    for k in ("engine", "net", "out", "source", "labels"):  # child processes need absolute paths
        if getattr(a, k, None):
            setattr(a, k, str(Path(getattr(a, k)).resolve()))
    a.fn(a)


if __name__ == "__main__":
    main()

