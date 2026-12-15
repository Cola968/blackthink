#!/usr/bin/env python3
"""Read-only fixed-node A/B screen, not an Elo or independent quality test."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import time

def args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", required=True, type=Path)
    p.add_argument("--candidate", required=True, type=Path)
    p.add_argument("--net", required=True, type=Path)
    p.add_argument("--positions", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--nodes", type=int, default=25000)
    p.add_argument("--hash", type=int, default=8)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--switch", default="RootCandidateHistory", help="candidate-only UCI spin switch (0/1)")
    p.add_argument("--option", action="append", default=[], metavar="NAME=VALUE")
    return p.parse_args()

class Engine:
    def __init__(self, path, a, enabled=False):
        self.p = subprocess.Popen([str(path.resolve())], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, bufsize=1)
        self.send("uci")
        handshake = self.until("uciok")
        if enabled and not any(f"option name {a.switch} " in line for line in handshake):
            raise RuntimeError(f"candidate missing {a.switch} option")
        for key, value in [("Hash", a.hash), ("Threads", 1), ("EvalFile", a.net.resolve())]:
            self.send(f"setoption name {key} value {value}")
        for opt in a.option:
            key, value = opt.split("=", 1)
            if key in {"Threads", "Hash", "EvalFile", a.switch}:
                raise ValueError(f"reserved option: {key}")
            self.send(f"setoption name {key} value {value}")
        if enabled:
            self.send(f"setoption name {a.switch} value 1")
        self.send("isready")
        lines = self.until("readyok")
        if not any("EvalFile loaded" in line for line in lines):
            raise RuntimeError(f"network not confirmed: {lines}")

    def send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def until(self, prefix):
        lines = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine exited")
            line = line.strip()
            lines.append(line)
            if line.startswith(prefix):
                return lines

    def search(self, fen, nodes):
        self.send("ucinewgame")
        self.send("isready")
        self.until("readyok")
        self.send("position fen " + fen)
        self.send(f"go nodes {nodes}")
        lines = self.until("bestmove")
        info = [x for x in lines if x.startswith("info depth ")]
        result = {"bestmove": lines[-1].split()[1]}
        if info:
            last = info[-1].split()
            def get(k):
                return last[last.index(k) + 1]
            result.update(score_type=get("score"), score=int(last[last.index("score") + 2]),
                          depth=int(get("depth")), nodes=int(get("nodes")),
                          pv=last[last.index("pv") + 1:])
        return result

    def close(self):
        self.send("quit")
        self.p.wait()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    a = args()
    if a.out.exists():
        raise SystemExit("output exists; choose a fresh path")
    with a.positions.open(newline="") as stream:
        positions = list(csv.DictReader(stream))
    if a.start < 0 or a.limit < 0 or a.nodes < 1 or a.hash < 1:
        raise SystemExit("invalid numeric argument")
    positions = positions[a.start:]
    if a.limit:
        positions = positions[:a.limit]
    meta = {"base_sha256": digest(a.base), "candidate_sha256": digest(a.candidate),
            "net_sha256": digest(a.net), "positions_sha256": digest(a.positions),
            "nodes": a.nodes, "hash_mb": a.hash, "threads": 1, "options": a.option,
            "switch": a.switch, "start": a.start, "limit": a.limit}
    engines = [Engine(a.base, a), Engine(a.candidate, a), Engine(a.candidate, a, True)]
    rows = []
    start = time.monotonic()
    def checkpoint():
        summary = {"positions": len(rows),
                   "default_off_mismatches": sum(r["base"] != r["off"] for r in rows),
                   "changed_moves": sum(r["base"]["bestmove"] != r["on"]["bestmove"] for r in rows)}
        tmp = a.out.with_suffix(a.out.suffix + ".tmp")
        tmp.write_text(json.dumps({"meta": meta, "summary": summary, "rows": rows}, indent=2))
        tmp.replace(a.out)
        return summary
    try:
        for i, row in enumerate(positions):
            base, off, on = [e.search(row["fen"], a.nodes) for e in engines]
            rows.append({"i": i + a.start, "fen": row["fen"], "category": row.get("category", ""),
                         "base": base, "off": off, "on": on})
            if (i + 1) % 25 == 0:
                checkpoint()
                print(i + 1, "positions,", round(time.monotonic() - start), "seconds", flush=True)
    finally:
        for e in engines:
            e.close()
        summary = checkpoint()
        print(summary)
    return int(summary["default_off_mismatches"] != 0)

if __name__ == "__main__":
    raise SystemExit(main())
