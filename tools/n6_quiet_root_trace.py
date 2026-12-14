#!/usr/bin/env python3
"""Fixed-node, one-thread root telemetry. FEN replays lack pre-root history.
Use optional full UCI "position" commands if available. No engine settings are
inferred: pass the exact frozen options and verify the network hash.
"""
import argparse
import hashlib
import json
import queue
import re
import subprocess
import threading
from pathlib import Path


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def tokens(line):
    parts = line.split()[4:]
    if len(parts) % 2:
        raise ValueError(f"Malformed trace: {line}")
    return {k: int(v) if re.fullmatch(r"-?\d+", v) else v
            for k, v in zip(parts[::2], parts[1::2])}


def parse(lines, case, budget):
    attempts, active, final = [], None, None
    for line in lines:
        if not line.startswith("info string roottrace "):
            continue
        kind = line.split()[3]
        data = tokens(line)
        if kind == "begin":
            if active is not None:
                raise ValueError("Nested root attempt")
            active = {"start": data, "events": []}
        elif kind == "end":
            if active is None or min(data["spent"], data["index"], data["r"]) < 0:
                raise ValueError("Invalid root move event")
            active["events"].append(data)
        elif kind == "attempt":
            if active is None:
                raise ValueError("Attempt end without begin")
            active["end"] = data
            attempts.append(active)
            active = None
        elif kind == "final":
            final = data
    if not final or active is not None:
        raise ValueError("Missing or incomplete final telemetry")
    events = [e for a in attempts for e in a["events"]]
    if sum(e["spent"] for e in events) > final["nodes"] or final["nodes"] > budget:
        raise ValueError("Invalid root node accounting")
    def move_stats(move):
        selected = [(a, e) for a in attempts for e in a["events"] if e["move"] == move]
        visits = [(a, e) for a, e in selected if a["end"]["status"] == "complete" and not e["stop"]]
        last = visits[-1] if visits else None
        spent = sum(e["spent"] for a, e in selected)
        return {
            "move": move, "nodes": spent,
            "nodes_pct_budget": 100 * spent / budget,
            "nodes_pct_actual": 100 * spent / max(1, final["nodes"]),
            "nodes_in_completed_children": sum(e["spent"] for a, e in selected if not e["stop"]),
            "last_completed_iteration": last[0]["start"]["depth"] if last else None,
            "rank_last_completed_iteration": last[1]["index"] + 1 if last else None,
            "lmr_last_completed_iteration": last[1]["r"] if last else None,
            "max_lmr": max((e["r"] for a, e in selected), default=None),
            "first_visit_nodes": selected[0][1]["nodes"] - selected[0][1]["spent"] if selected else None,
            "confirmations": sum(e.get("confirm", 0) for a, e in selected),
            "pv_researches": sum(e.get("pvresearch", 0) for a, e in selected),
            "last_event": selected[-1][1] if selected else None,
            "attempts": len(selected),
        }
    return {"case": case, "budget": budget, "final": final,
            "reference": move_stats(case["ref"]), "played": move_stats(case["played"]),
            "attempts": attempts, "bestmove": next(x for x in lines if x.startswith("bestmove "))}


def run(args, case, budget, bad, trace=True):
    proc = subprocess.Popen([str(Path(args.engine).resolve())], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    q = queue.Queue()
    def read():
        for line in proc.stdout:
            q.put(line.rstrip())
        q.put(None)
    threading.Thread(target=read, daemon=True).start()
    def send(command):
        proc.stdin.write(command + "\n")
        proc.stdin.flush()
    def until(prefix):
        rows = []
        while True:
            line = q.get(timeout=args.timeout)
            if line is None:
                raise RuntimeError("Engine terminated")
            rows.append(line)
            if line.startswith(prefix):
                return rows
    try:
        send("uci")
        options = until("uciok")
        cfg = {"Threads": 1, "Hash": args.hash, "EvalFile": str(Path(args.net).resolve())}
        extra = json.loads(args.options)
        if any(k.lower() in {"threads", "hash", "evalfile", "roottrace", "badcaptorder"} for k in extra):
            raise ValueError("--options cannot override frozen harness controls")
        cfg.update(extra)
        cfg["BadCaptOrder"] = bad
        if trace is not None:
            cfg["RootTrace"] = int(trace)
        advertised = {r.split(" type ")[0][len("option name "):] for r in options if r.startswith("option name ")}
        for name, value in cfg.items():
            if name not in advertised:
                raise ValueError(f"Unsupported option {name}")
            send(f"setoption name {name} value {value}")
        send("isready")
        ready = until("readyok")
        if not any(x.startswith("info string EvalFile loaded:") for x in ready):
            raise RuntimeError(f"No successful EvalFile-load confirmation: {ready}")
        send("ucinewgame")
        send("isready")
        until("readyok")
        position = case.get("position", "position fen " + case["fen"])
        if not position.startswith("position ") or "\n" in position:
            raise ValueError("Invalid position command")
        send(position)
        send(f"go nodes {budget}")
        return until("bestmove ")
    finally:
        try:
            send("quit")
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
            proc.wait()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", required=True)
    p.add_argument("--net", required=True)
    p.add_argument("--net-sha", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--options", default="{}", help="Exact frozen UCI options as JSON")
    p.add_argument("--hash", type=int, default=64)
    p.add_argument("--budgets", default="25000,100000,500000")
    p.add_argument("--arms", default="0,2")
    p.add_argument("--suite", choices=["dev", "practical", "all"], default="all")
    p.add_argument("--limit", type=int)
    p.add_argument("--timeout", type=int, default=120)
    a = p.parse_args()
    network_hash = sha(a.net)
    if network_hash.lower() != a.net_sha.lower():
        raise SystemExit("Network SHA256 mismatch")
    cases = [json.loads(x) for x in Path(a.manifest).read_text().splitlines() if x.strip()]
    cases = [c for c in cases if a.suite == "all" or c["suite"] == a.suite][:a.limit]
    if len({c["id"] for c in cases}) != len(cases):
        raise SystemExit("Duplicate case IDs")
    engine_hash = sha(a.engine)
    with Path(a.output).open("x", encoding="utf-8") as out:
        for case in cases:
            for budget in map(int, a.budgets.split(",")):
                for arm in map(int, a.arms.split(",")):
                    result = parse(run(a, case, budget, arm), case, budget)
                    result.update(engine_sha256=engine_hash, net_sha256=network_hash,
                                  bad_capt_order=arm, options=json.loads(a.options),
                                  threads=1, hash_mb=a.hash, fen_only="position" not in case)
                    out.write(json.dumps(result) + "\n")
                    out.flush()
                    print(case["id"], budget, arm, result["bestmove"], flush=True)


if __name__ == "__main__":
    main()
