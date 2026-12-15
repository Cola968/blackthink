"""Paired fixed-node screen of RC1 BadCaptOrder 0 vs 2 on the 504 suite.

One engine process, one search at a time, fixed H512 net and node ceiling.
Results are append-only JSONL and resume by (arm, suite index).
"""
import csv
import hashlib
import json
import queue
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\n51-night-2026-12-12\n6pilot\rc-package1\package\blackthink.exe")
NET = Path(r"C:\Users\astad\OneDrive\Desktop\h512-scratch-25m.bnn")
SUITE = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\n51-night-2026-12-12\packages\Blackthink-N5-N6-Koenigssicherheit\tests\n5-recovery-504.csv")
OUT = ROOT / "bad-capture-order-rc1-25k.jsonl"
EXPECTED = {
    "engine": "d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58",
    "net": "38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9",
    "suite": "a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76",
}
NODES = 25_000


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_inputs():
    for label, path in (("engine", ENGINE), ("net", NET), ("suite", SUITE)):
        if not path.is_file():
            raise FileNotFoundError(f"{label}: {path}")
        actual = sha(path)
        if actual.lower() != EXPECTED[label]:
            raise RuntimeError(f"{label} SHA mismatch: expected {EXPECTED[label]}, got {actual}")


def read_suite():
    with SUITE.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 504 or len({r["fen"] for r in rows}) != 504:
        raise RuntimeError(f"Expected 504 unique FENs, got {len(rows)}")
    return rows


class Uci:
    def __init__(self):
        self.p = subprocess.Popen([str(ENGINE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.q = queue.Queue()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        for line in self.p.stdout:
            self.q.put(line.rstrip("\r\n"))
        self.q.put(None)

    def send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def wait(self, ending, timeout=180):
        deadline = time.monotonic() + timeout
        lines = []
        while time.monotonic() < deadline:
            try:
                line = self.q.get(timeout=min(1.0, max(0.01, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError(f"Engine exited before {ending}; tail={lines[-10:]}")
            lines.append(line)
            if line == ending or line.startswith(ending + " "):
                return lines
        raise TimeoutError(f"Timed out waiting for {ending}; tail={lines[-10:]}")

    def ready(self):
        self.send("isready")
        return self.wait("readyok")

    def configure(self, arm):
        for name, value in (("Threads", 1), ("Hash", 128), ("Move Overhead", 0),
                            ("OwnBook", "false"), ("EvalFile", str(NET)),
                            ("BadCaptOrder", arm)):
            self.send(f"setoption name {name} value {value}")
        lines = self.ready()
        if not any("EvalFile loaded" in line and "hidden 512" in line for line in lines):
            raise RuntimeError(f"NNUE load confirmation missing: {lines}")

    def search(self, fen):
        self.send("ucinewgame")
        self.ready()
        self.send("position fen " + fen)
        t0 = time.perf_counter()
        self.send(f"go nodes {NODES}")
        lines = self.wait("bestmove", timeout=60)
        wall_ms = (time.perf_counter() - t0) * 1000
        info = next((line for line in reversed(lines) if line.startswith("info depth ")), None)
        if not info:
            raise RuntimeError(f"Search returned no completed info line: {lines[-8:]}")
        tok = info.split()
        fields = {}
        for key in ("depth", "seldepth", "score", "nodes", "nps", "pv"):
            if key in tok:
                i = tok.index(key)
                if key == "pv":
                    fields[key] = tok[i + 1:]
                elif key == "score":
                    fields[key] = {tok[i + 1]: int(tok[i + 2])}
                else:
                    fields[key] = int(tok[i + 1])
        best = next((line.split() for line in reversed(lines) if line.startswith("bestmove ")), [])
        if len(best) < 2 or not fields.get("nodes"):
            raise RuntimeError(f"Incomplete result: bestmove={best}, info={info}")
        return {"bestmove": best[1], "depth": fields.get("depth"),
                "seldepth": fields.get("seldepth"), "score": fields.get("score"),
                "nodes": fields.get("nodes"), "nps": fields.get("nps"),
                "pv": fields.get("pv", []), "wall_ms": round(wall_ms, 3), "info": info}

    def close(self):
        if self.p.poll() is None:
            self.send("quit")
            self.p.wait(timeout=10)


def done_keys():
    out = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                out.add((row["arm"], row["index"]))
    return out


def main():
    verify_inputs()
    suite = read_suite()
    done = done_keys()
    engine = Uci()
    try:
        engine.send("uci")
        uci = engine.wait("uciok")
        if not any("option name BadCaptOrder type spin" in line and "max 2" in line for line in uci):
            raise RuntimeError("RC1 binary does not expose BadCaptOrder 0..2")
        for arm in (0, 2):
            engine.configure(arm)
            for i, row in enumerate(suite):
                if (arm, i) in done:
                    continue
                result = engine.search(row["fen"])
                record = {"arm": arm, "index": i, "fen": row["fen"],
                          "category": row.get("category"), "budget": NODES, "search": result}
                with OUT.open("a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(record, separators=(",", ":")) + "\n")
                done.add((arm, i))
                if (i + 1) % 12 == 0 or i == len(suite) - 1:
                    print(f"checkpoint arm={arm} index={i+1}/504 move={result['bestmove']} "
                          f"depth={result['depth']} nodes={result['nodes']} nps={result['nps']}", flush=True)
    finally:
        engine.close()
    print(f"DONE rows={len(done)} output={OUT}", flush=True)


if __name__ == "__main__":
    main()

