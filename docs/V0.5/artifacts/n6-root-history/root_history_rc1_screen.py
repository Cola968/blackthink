"""Paired RC1 vs completed-iteration root-history screen, one engine at a time."""
import csv
import ctypes
import hashlib
import json
import queue
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "root-history-rc1-base.exe"
CANDIDATE = ROOT / "root-history-rc1-candidate.exe"
NET = Path(r"C:\Users\astad\OneDrive\Desktop\h512-scratch-25m.bnn")
SUITE = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\n51-night-2026-12-12\packages\Blackthink-N5-N6-Koenigssicherheit\tests\n5-recovery-504.csv")
RC1_REPORT = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\n51-night-2026-12-12\n6pilot\rc-quality\dev-504-A-A0-rc1.json")
OUT = ROOT / "root-history-rc1-25k.jsonl"
HASHES = {
    "net": "38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9",
    "suite": "a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76",
}
NODE_CAP = 25_000


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def load_suite():
    for label, path, expected in (("net", NET, HASHES["net"]), ("suite", SUITE, HASHES["suite"])):
        if not path.is_file() or sha(path).lower() != expected:
            raise RuntimeError(f"{label} missing or hash mismatch: {path}")
    with SUITE.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 504 or len({r["fen"] for r in rows}) != 504:
        raise RuntimeError(f"Expected 504 unique FENs, got {len(rows)}")
    return rows


class Uci:
    def __init__(self, exe):
        self.exe = exe
        self.p = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, bufsize=1)
        if hasattr(self.p, "_handle"):
            if not ctypes.windll.kernel32.SetPriorityClass(self.p._handle, 0x00004000):
                self.p.kill()
                raise OSError("Could not set engine process to BELOW_NORMAL_PRIORITY_CLASS")
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.q.put(line.rstrip("\r\n"))
        self.q.put(None)

    def send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def wait(self, ending, timeout=180):
        end, lines = time.monotonic() + timeout, []
        while time.monotonic() < end:
            try:
                line = self.q.get(timeout=min(1.0, max(0.01, end - time.monotonic())))
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError(f"{self.exe.name} exited before {ending}; {lines[-8:]}")
            lines.append(line)
            if line == ending or line.startswith(ending + " "):
                return lines
        raise TimeoutError(f"{self.exe.name} timed out waiting for {ending}: {lines[-8:]}")

    def ready(self):
        self.send("isready")
        return self.wait("readyok")

    def configure(self):
        self.send("uci")
        uci = self.wait("uciok")
        for name, value in (("Threads", 1), ("Hash", 128), ("Move Overhead", 0),
                            ("OwnBook", "false"), ("EvalFile", str(NET))):
            self.send(f"setoption name {name} value {value}")
        ready = self.ready()
        if not any("EvalFile loaded" in x and "hidden 512" in x for x in ready):
            raise RuntimeError(f"H512 load confirmation missing from {self.exe.name}: {ready}")
        return uci

    def search(self, fen):
        self.send("ucinewgame")
        self.ready()
        self.send("position fen " + fen)
        self.send(f"go nodes {NODE_CAP}")
        lines = self.wait("bestmove", 60)
        info = next((x for x in reversed(lines) if x.startswith("info depth ")), None)
        if not info:
            raise RuntimeError(f"No completed iteration from {self.exe.name}: {lines[-8:]}")
        t = info.split()
        fields = {}
        for key in ("depth", "seldepth", "score", "nodes", "nps", "pv"):
            if key not in t:
                continue
            i = t.index(key)
            fields[key] = t[i + 1:] if key == "pv" else ({t[i + 1]: int(t[i + 2])} if key == "score" else int(t[i + 1]))
        best = next((x.split() for x in reversed(lines) if x.startswith("bestmove ")), [])
        if len(best) < 2 or not fields.get("nodes"):
            raise RuntimeError(f"Incomplete result: {best}; {info}")
        return {"bestmove": best[1], "depth": fields.get("depth"), "seldepth": fields.get("seldepth"),
                "score": fields.get("score"), "nodes": fields.get("nodes"),
                "nps": fields.get("nps"), "pv": fields.get("pv", []), "info": info}

    def close(self):
        if self.p.poll() is None:
            self.send("quit")
            self.p.wait(timeout=10)


def main():
    suite = load_suite()
    if not BASE.is_file() or not CANDIDATE.is_file() or not RC1_REPORT.is_file():
        raise FileNotFoundError("Build both isolated binaries and verify RC1 report before screening")
    report = json.loads(RC1_REPORT.read_text(encoding="utf-8"))
    if report.get("suite_sha256", "").lower() != HASHES["suite"]:
        raise RuntimeError("RC1 report does not match pinned suite")
    baseline = {}
    candidate = {}
    for arm, exe, target in (("control", BASE, baseline), ("root_history", CANDIDATE, candidate)):
        engine = Uci(exe)
        try:
            engine.configure()
            for i, row in enumerate(suite):
                target[i] = engine.search(row["fen"])
                if (i + 1) % 12 == 0 or i == 503:
                    x = target[i]
                    print(f"checkpoint arm={arm} index={i+1}/504 move={x['bestmove']} "
                          f"depth={x['depth']} nodes={x['nodes']}", flush=True)
        finally:
            engine.close()
    mismatches = [i for i in range(504)
                  if baseline[i]["bestmove"] != report["results"]["25k"]["rows"][i]["A0"]["move"]]
    if mismatches:
        raise RuntimeError(f"Compiled control did not reproduce packaged RC1 at {mismatches[:12]}")
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for i, row in enumerate(suite):
            f.write(json.dumps({"index": i, "fen": row["fen"], "category": row.get("category"),
                                "budget": NODE_CAP, "control": baseline[i],
                                "root_history": candidate[i]}, separators=(",", ":")) + "\n")
    changes = [i for i in range(504) if baseline[i]["bestmove"] != candidate[i]["bestmove"]]
    print(json.dumps({"rows": 504, "control_mismatches_vs_rc1": len(mismatches),
                      "root_history_changed_moves": len(changes), "changed_indices": changes,
                      "control_sha256": sha(BASE), "candidate_sha256": sha(CANDIDATE)}, indent=2), flush=True)


if __name__ == "__main__":
    main()

