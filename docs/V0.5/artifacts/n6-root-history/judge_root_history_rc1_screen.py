"""Judge only bestmoves changed by the Root History 25k screen."""
import json
import queue
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEARCH = ROOT / "root-history-rc1-25k.jsonl"
OUT = ROOT / "root-history-rc1-25k-stockfish.jsonl"
ENGINE = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\stockfish\stockfish\stockfish-windows-x86-64-universal.exe")
REPORT = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\n51-night-2026-12-12\n6pilot\rc-quality\dev-504-A-A0-rc1.json")
EXPECTED = "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0"
NODES = 500_000


def sha(path):
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


class Uci:
    def __init__(self):
        self.p = subprocess.Popen([str(ENGINE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, bufsize=1)
        import ctypes
        if not ctypes.windll.kernel32.SetPriorityClass(self.p._handle, 0x00004000):
            self.p.kill()
            raise OSError("Could not lower Stockfish test-process priority")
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
                line = self.q.get(timeout=min(1, max(.01, end - time.monotonic())))
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError(f"Stockfish exited before {ending}: {lines[-8:]}")
            lines.append(line)
            if line == ending or line.startswith(ending + " "):
                return lines
        raise TimeoutError(f"Stockfish timed out at {ending}: {lines[-8:]}")

    def ready(self):
        self.send("isready")
        self.wait("readyok")

    def forced_score(self, fen, move):
        self.send("ucinewgame")
        self.ready()
        self.send("position fen " + fen)
        self.send(f"go nodes {NODES} searchmoves {move}")
        lines = self.wait("bestmove", 240)
        info = next((x for x in reversed(lines) if x.startswith("info depth ")), None)
        best = next((x.split() for x in reversed(lines) if x.startswith("bestmove ")), [])
        if not info or len(best) < 2 or best[1] != move:
            raise RuntimeError(f"Invalid forced-search response for {move}: {lines[-8:]}")
        t = info.split()
        if "score" not in t or t[t.index("score") + 1] != "cp":
            raise RuntimeError(f"Unexpected non-cp score: {info}")
        return {"move": move, "score_cp": int(t[t.index("score") + 2]),
                "depth": int(t[t.index("depth") + 1]),
                "nodes": int(t[t.index("nodes") + 1]) if "nodes" in t else None, "info": info}

    def close(self):
        if self.p.poll() is None:
            self.send("quit")
            self.p.wait(timeout=10)


def main():
    if not REPORT.is_file() or not SEARCH.is_file() or not ENGINE.is_file():
        raise FileNotFoundError("Missing pinned RC1 report, screen, or Stockfish binary")
    if sha(ENGINE).lower() != EXPECTED:
        raise RuntimeError("Stockfish binary SHA mismatch")
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    if report["judge_sha256"].lower() != EXPECTED:
        raise RuntimeError("Stockfish judge SHA does not match the RC1 baseline report")
    baseline = report["results"]["25k"]["rows"]
    screen = [json.loads(x) for x in SEARCH.read_text(encoding="utf-8").splitlines() if x.strip()]
    if len(baseline) != 504 or len(screen) != 504:
        raise RuntimeError("Expected full 504-row baseline and candidate screen")
    changed = [i for i in range(504)
               if screen[i]["control"]["bestmove"] != screen[i]["root_history"]["bestmove"]]
    if any(screen[i]["control"]["bestmove"] != baseline[i]["A0"]["move"] for i in range(504)):
        raise RuntimeError("Control arm differs from the accepted RC1 report")
    existing = {}
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                existing[r["index"]] = r
    uci = Uci()
    try:
        uci.send("uci")
        uci.wait("uciok")
        for n, i in enumerate(changed, 1):
            if i in existing:
                continue
            row, new_move = screen[i], screen[i]["root_history"]["bestmove"]
            judge = uci.forced_score(row["fen"], new_move)
            ref, old = baseline[i]["judge_best_cp"], baseline[i]["A0"]
            loss = max(0, int(ref) - judge["score_cp"])
            rec = {"index": i, "fen": row["fen"], "category": row.get("category"),
                   "reference_cp": ref, "old_move": old["move"], "old_loss_cp": old["loss_cp"],
                   "old_gross": old["gross"], "new_move": new_move,
                   "search_score": row["root_history"]["score"], "new_judge": judge,
                   "new_loss_cp": loss, "new_gross": int(ref) >= -150 and loss >= 150}
            with OUT.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(rec, separators=(",", ":")) + "\n")
            existing[i] = rec
            if n % 8 == 0 or n == len(changed):
                print(f"judge checkpoint {n}/{len(changed)} index={i} move={new_move} "
                      f"loss={loss} gross={rec['new_gross']}", flush=True)
    finally:
        uci.close()
    new_gross = sum((baseline[i]["A0"]["gross"] if i not in changed else existing[i]["new_gross"])
                    for i in range(504))
    old_gross = sum(bool(x["A0"]["gross"]) for x in baseline)
    rescues = [i for i in changed if baseline[i]["A0"]["gross"] and not existing[i]["new_gross"]]
    added = [i for i in changed if not baseline[i]["A0"]["gross"] and existing[i]["new_gross"]]
    total_old_loss = sum(float(baseline[i]["A0"]["loss_cp"]) if i not in changed else float(existing[i]["old_loss_cp"])
                         for i in range(504))
    total_new_loss = sum(float(baseline[i]["A0"]["loss_cp"]) if i not in changed else float(existing[i]["new_loss_cp"])
                         for i in range(504))
    print(json.dumps({"changed_moves": len(changed), "base_gross": old_gross,
                      "candidate_gross": new_gross, "rescued": rescues, "new_gross": added,
                      "mean_base_loss_cp": round(total_old_loss / 504, 3),
                      "mean_candidate_loss_cp": round(total_new_loss / 504, 3),
                      "mean_loss_delta_cp": round((total_new_loss - total_old_loss) / 504, 3)}, indent=2), flush=True)


if __name__ == "__main__":
    main()

