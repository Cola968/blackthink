#!/usr/bin/env python3
"""Paired, single-thread UCI snapshots at equal node budgets (not Elo)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

POSITIONS = {
    "start": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "kiwipete": "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "fine70": "8/k7/3p4/p2P1p2/P2P1P2/8/8/K7 w - - 0 1",
    "zugzwang_mate16": "8/8/8/2p5/1pp5/brpp4/qpprpK1P/1nkbn3 w - - 0 1",
    "null_move_zugzwang": "8/8/p1p5/1p5p/1P5p/8/PPP2K1p/4R1rk w - - 0 1",
    "tactical_mate": "rnb1kbnr/pppp1ppp/8/4p3/4P2q/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
    "rook_endgame": "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class Uci:
    def __init__(self, exe, net, mask):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, bufsize=1)
        if os.name == "nt":
            import ctypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.SetPriorityClass(self.p._handle, 0x4000)  # BELOW_NORMAL_PRIORITY_CLASS
            if mask:
                kernel.SetProcessAffinityMask(self.p._handle, mask)
        self.send("uci")
        opts = self.read_until("uciok")
        if not any("option name EvalFile " in line for line in opts):
            raise RuntimeError("engine does not expose EvalFile")
        if any("option name Hash " in line for line in opts):
            self.send("setoption name Hash value 64")
        # Current V5 is intrinsically single-threaded and may not advertise Threads.
        if any("option name Threads " in line for line in opts):
            self.send("setoption name Threads value 1")
        self.send("setoption name EvalFile value " + str(net))
        self.send("isready")
        ready = self.read_until("readyok", timeout=60)
        if not any("EvalFile loaded" in line for line in ready):
            raise RuntimeError("network load was not confirmed: " + repr(ready))
        self.send("position startpos")
        self.send("eval")
        eval_lines = self.read_until_prefix("info string eval ", timeout=30)
        if not any("NNUE" in line for line in eval_lines):
            raise RuntimeError("NNUE mode not confirmed by eval output: " + repr(eval_lines))

    def send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def readline(self, deadline):
        # Engine UCI output is line buffered. Windows selectors do not support pipes,
        # so a daemon reader thread feeds a queue.
        if not hasattr(self, "q"):
            import queue, threading
            self.q = queue.Queue()
            def pump():
                for line in self.p.stdout:
                    self.q.put(line.rstrip("\r\n"))
                self.q.put(None)
            threading.Thread(target=pump, daemon=True).start()
        try:
            return self.q.get(timeout=max(0.01, deadline - time.monotonic()))
        except Exception as e:
            raise TimeoutError("UCI engine timed out") from e

    def read_until(self, ending, timeout=30):
        lines, end = [], time.monotonic() + timeout
        while time.monotonic() < end:
            line = self.readline(end)
            if line is None:
                break
            lines.append(line)
            if line == ending:
                return lines
        raise TimeoutError("missing UCI marker " + ending)

    def read_until_prefix(self, prefix, timeout=30):
        lines, end = [], time.monotonic() + timeout
        while time.monotonic() < end:
            line = self.readline(end)
            if line is None:
                break
            lines.append(line)
            if line.startswith(prefix):
                return lines
        raise TimeoutError("missing UCI output " + prefix)

    def search(self, fen, nodes):
        self.send("ucinewgame")
        self.send("isready")
        self.read_until("readyok")
        self.send("position fen " + fen)
        self.send(f"go nodes {nodes}")
        end = time.monotonic() + max(180, nodes / 2000)
        infos, best = [], None
        while time.monotonic() < end:
            line = self.readline(end)
            if line is None:
                break
            if line.startswith("info ") and " depth " in line:
                infos.append(line)
            elif line.startswith("bestmove "):
                best = line.split()[1]
                break
        if best is None:
            raise TimeoutError(f"no bestmove for {nodes} nodes")
        info = infos[-1] if infos else ""
        tokens = info.split()
        def val(key):
            try: return tokens[tokens.index(key) + 1]
            except (ValueError, IndexError): return None
        score = None
        if "score" in tokens:
            i = tokens.index("score")
            if i + 2 < len(tokens): score = tokens[i + 1] + " " + tokens[i + 2]
        pv = tokens[tokens.index("pv") + 1:] if "pv" in tokens else []
        # UCI info reports the last fully completed iteration. The final SearchResult
        # node count is not exposed by this engine, so do not label this as actual nodes.
        return {"bestmove": best, "depth": val("depth"),
                "completed_iteration_nodes": val("nodes"),
                "score": score, "pv": pv, "info": info}

    def close(self):
        try:
            self.send("quit")
            self.p.wait(timeout=5)
        except Exception:
            self.p.kill()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--net", action="append", nargs=2, metavar=("LABEL", "PATH"), required=True)
    ap.add_argument("--nodes", default="50000,100000")
    ap.add_argument("--mask", type=lambda x: int(x, 0), default=1 << 15,
                    help="Windows processor affinity mask; 0 disables pinning")
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    budgets = [int(x) for x in args.nodes.split(",")]
    result = {"engine": str(Path(args.engine).resolve()), "engine_sha256": sha256(args.engine),
              "budgets": budgets, "threads": 1, "affinity_mask": args.mask,
              "nets": [], "results": []}
    for label, net in args.net:
        record = {"label": label, "path": str(Path(net).resolve()), "sha256": sha256(net)}
        result["nets"].append(record)
        uci = Uci(args.engine, net, args.mask)
        try:
            for name, fen in POSITIONS.items():
                for budget in budgets:
                    item = {"net": label, "position": name, "fen": fen, "budget": budget}
                    item.update(uci.search(fen, budget))
                    result["results"].append(item)
                    print(json.dumps(item), flush=True)
        finally:
            uci.close()
    encoded = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
    else:
        print(encoded)


if __name__ == "__main__":
    main()
