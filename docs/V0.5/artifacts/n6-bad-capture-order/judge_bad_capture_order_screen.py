"""Judge only changed BadCaptOrder=2 moves with the pinned common SF oracle."""
import hashlib
import json
import queue
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEARCH = ROOT / "bad-capture-order-rc1-25k.jsonl"
OUT = ROOT / "bad-capture-order-rc1-25k-stockfish.jsonl"
ENGINE = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\stockfish\stockfish\stockfish-windows-x86-64-universal.exe")
REPORT = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\n51-night-2026-12-12\n6pilot\rc-quality\dev-504-A-A0-rc1.json")
EXPECTED = {
    "stockfish": "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0",
    "report_judge": "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0",
}
NODES = 500_000


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


class Uci:
    def __init__(self):
        self.p = subprocess.Popen([str(ENGINE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, bufsize=1)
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
        lines, end = [], time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                line = self.q.get(timeout=min(1, max(.01, end - time.monotonic())))
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError(f"Stockfish exited before {ending}; {lines[-8:]}")
            lines.append(line)
            if line == ending or line.startswith(ending + " "):
                return lines
        raise TimeoutError(f"Stockfish timed out at {ending}; {lines[-8:]}")

    def ready(self):
        self.send("isready")
        return self.wait("readyok")

    def search(self, fen, move):
        self.send("ucinewgame")
        self.ready()
        self.send("position fen " + fen)
        self.send(f"go nodes {NODES} searchmoves {move}")
        lines = self.wait("bestmove", 240)
        info = next((x for x in reversed(lines) if x.startswith("info depth ")), None)
        if not info:
            raise RuntimeError(f"No score for forced move {move}: {lines[-8:]}")
        t = info.split()
        if "score" not in t or t[t.index("score") + 1] != "cp":
            raise RuntimeError(f"Unexpected forced score for {move}: {info}")
        best = next((x.split() for x in reversed(lines) if x.startswith("bestmove ")), [])
        if len(best) < 2 or best[1] != move:
            raise RuntimeError(f"Stockfish did not honor searchmoves={move}: {best}")
        return {"move": move, "score_cp": int(t[t.index("score") + 2]),
                "depth": int(t[t.index("depth") + 1]),
                "nodes": int(t[t.index("nodes") + 1]) if "nodes" in t else None,
                "info": info}

    def close(self):
        if self.p.poll() is None:
            self.send("quit")
            self.p.wait(timeout=10)


def load_searches():
    rows = {}
    for line in SEARCH.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        rows.setdefault(r["index"], {})[r["arm"]] = r
    if len(rows) != 504 or any(set(v) != {0, 2} for v in rows.values()):
        raise RuntimeError("Search screen must have both arms for all 504 indices")
    return rows


def main():
    if sha(ENGINE).lower() != EXPECTED["stockfish"]:
        raise RuntimeError("Stockfish binary SHA mismatch")
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    if report["judge_sha256"].lower() != EXPECTED["report_judge"]:
        raise RuntimeError("The published RC1 screen used a different judge")
    base_rows = report["results"]["25k"]["rows"]
    if len(base_rows) != 504:
        raise RuntimeError("Expected 504 RC1 baseline rows")
    searches = load_searches()
    existing = {}
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                existing[row["index"]] = row
    changed = [i for i in range(504)
               if searches[i][0]["search"]["bestmove"] != searches[i][2]["search"]["bestmove"]]
    # Ensure this exact RC1 control reproduces the already accepted, common-judge data.
    mismatches = [i for i in range(504)
                  if searches[i][0]["search"]["bestmove"] != base_rows[i]["A0"]["move"]]
    if mismatches:
        raise RuntimeError(f"Control arm differs from frozen RC1 result at indices {mismatches[:10]}")
    engine = Uci()
    try:
        engine.send("uci")
        engine.wait("uciok")
        engine.options = None
        engine.send("setoption name Threads value 1")
        engine.send("setoption name Hash value 128")
        engine.send("setoption name Move Overhead value 0")
        engine.send("setoption name MultiPV value 1")
        engine.ready()
        for n, i in enumerate(changed, 1):
            if i in existing:
                continue
            row = searches[i][2]
            fen = row["fen"]
            move = row["search"]["bestmove"]
            score = engine.search(fen, move)
            ref = base_rows[i]["judge_best_cp"]
            old = base_rows[i]["A0"]
            loss = max(0, int(ref) - score["score_cp"])
            result = {"index": i, "fen": fen, "category": row.get("category"),
                      "reference_cp": ref, "old_move": old["move"],
                      "old_loss_cp": old["loss_cp"], "old_gross": old["gross"],
                      "new_move": move, "new_search_cp": row["search"]["score"],
                      "new_judge": score, "new_loss_cp": loss,
                      "new_gross": int(ref) >= -150 and loss >= 150}
            with OUT.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(result, separators=(",", ":")) + "\n")
            existing[i] = result
            if n % 8 == 0 or n == len(changed):
                print(f"judge checkpoint {n}/{len(changed)} index={i} move={move} "
                      f"loss={loss} gross={result['new_gross']}", flush=True)
    finally:
        engine.close()
    candidate_gross = sum((base_rows[i]["A0"]["gross"] if i not in changed else existing[i]["new_gross"])
                          for i in range(504))
    base_gross = sum(bool(x["A0"]["gross"]) for x in base_rows)
    rescues = sum(bool(base_rows[i]["A0"]["gross"]) and not existing[i]["new_gross"] for i in changed)
    new = sum(not bool(base_rows[i]["A0"]["gross"]) and bool(existing[i]["new_gross"]) for i in changed)
    print(json.dumps({"changed_moves": len(changed), "base_gross": base_gross,
                      "candidate_gross": candidate_gross, "rescued": rescues,
                      "new_gross": new, "net_gross_delta": candidate_gross - base_gross,
                      "judged_changed": len(existing)}, indent=2), flush=True)


if __name__ == "__main__":
    main()

