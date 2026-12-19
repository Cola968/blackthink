#!/usr/bin/env python3
"""Paired, single-thread UCI snapshots at equal node budgets (not Elo)."""
import argparse
import hashlib
import json
import os
import platform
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


def parse_budgets(nodes, movetime_ms):
    if nodes and movetime_ms:
        raise ValueError("choose either --nodes or --movetime-ms, not both")
    if movetime_ms:
        values = [int(x) for x in movetime_ms.split(",")]
        kind = "movetime_ms"
    else:
        values = [int(x) for x in (nodes or "50000,100000").split(",")]
        kind = "nodes"
    if not values or any(x <= 0 for x in values):
        raise ValueError("all budgets must be positive integers")
    return kind, values


def suite_sha256():
    payload = json.dumps(POSITIONS, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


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
        try:
            self._configure(exe, net, mask)
        except BaseException:
            self.close()
            raise

    def _configure(self, exe, net, mask):
        self.affinity_applied = False
        self.priority_applied = False
        if os.name == "nt":
            import ctypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            kernel.SetPriorityClass.restype = ctypes.c_int
            kernel.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
            kernel.SetProcessAffinityMask.restype = ctypes.c_int
            handle = ctypes.c_void_p(self.p._handle)
            if not kernel.SetPriorityClass(handle, 0x4000):  # BELOW_NORMAL_PRIORITY_CLASS
                raise ctypes.WinError(ctypes.get_last_error())
            self.priority_applied = True
            if mask:
                if not kernel.SetProcessAffinityMask(handle, ctypes.c_size_t(mask)):
                    raise ctypes.WinError(ctypes.get_last_error())
                self.affinity_applied = True
        self.send("uci")
        opts = self.read_until("uciok")
        self.uci_id = [line for line in opts if line.startswith("id ")]
        self.hash_supported = any("option name Hash " in line for line in opts)
        self.threads_supported = any("option name Threads " in line for line in opts)
        if not any("option name EvalFile " in line for line in opts):
            raise RuntimeError("engine does not expose EvalFile")
        if self.hash_supported:
            self.send("setoption name Hash value 64")
        if self.threads_supported:
            self.send("setoption name Threads value 1")
        self.move_overhead_supported = any("option name Move Overhead " in line for line in opts)
        if self.move_overhead_supported:
            self.send("setoption name Move Overhead value 0")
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

    def search(self, fen, budget, budget_type="nodes"):
        self.send("ucinewgame")
        self.send("isready")
        self.read_until("readyok")
        self.send("position fen " + fen)
        self.send(f"go nodes {budget}" if budget_type == "nodes" else f"go movetime {budget}")
        timeout = max(180, budget / 2000) if budget_type == "nodes" else max(10, budget / 1000 + 5)
        end = time.monotonic() + timeout
        started = time.monotonic()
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
        elapsed_ms = (time.monotonic() - started) * 1000
        if best is None:
            raise TimeoutError(f"no bestmove for {budget_type}={budget}")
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
        # UCI info reports the last fully completed iteration. Its node count may differ
        # from exact final SearchResult count after a node/time stop.
        return {"bestmove": best, "depth": val("depth"),
                "completed_iteration_nodes": val("nodes"), "reported_nps": val("nps"),
                "reported_time_ms": val("time"), "wall_elapsed_ms": round(elapsed_ms, 3),
                "score": score, "pv": pv, "info": info}

    def close(self):
        try:
            self.send("quit")
        except (BrokenPipeError, OSError, ValueError):
            pass
        try:
            self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait(timeout=5)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--net", action="append", nargs=2, metavar=("LABEL", "PATH"), required=True)
    ap.add_argument("--nodes", default=None, help="comma-separated fixed-node budgets")
    ap.add_argument("--movetime-ms", default=None, help="comma-separated fixed-time budgets in ms (Move Overhead=0)")
    ap.add_argument("--repeats", type=int, default=1, help="repeat each position/budget after ucinewgame")
    ap.add_argument("--source-commit", default=None, help="source commit represented by the binary")
    ap.add_argument("--build-info", default=None, help="compiler/flags/profile note for the binary")
    ap.add_argument("--mask", type=lambda x: int(x, 0), default=0,
                    help="optional Windows processor affinity mask; 0 leaves scheduling to the OS")
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    if args.repeats < 1:
        ap.error("--repeats must be at least 1")
    try:
        budget_type, budgets = parse_budgets(args.nodes, args.movetime_ms)
    except ValueError as exc:
        ap.error(str(exc))
    result = {
        "engine": str(Path(args.engine).resolve()), "engine_sha256": sha256(args.engine),
        "source_commit": args.source_commit, "build_info": args.build_info,
        "platform": platform.platform(), "python": sys.version,
        "budget_type": budget_type, "budgets": budgets, "repeats": args.repeats,
        "requested_threads": 1, "requested_hash_mb": 64, "requested_move_overhead_ms": 0,
        "affinity_mask_requested": args.mask,
        "position_suite_sha256": suite_sha256(), "nets": [], "engine_ids": {}, "results": []
    }
    for label, net in args.net:
        result["nets"].append({"label": label, "path": str(Path(net).resolve()), "sha256": sha256(net)})
        uci = Uci(args.engine, net, args.mask)
        try:
            result["engine_ids"][label] = uci.uci_id
            result.setdefault("engine_settings", {})[label] = {
                "hash_option_available": uci.hash_supported,
                "hash_set_mb": 64 if uci.hash_supported else None,
                "threads_option_available": uci.threads_supported,
                "threads_set": 1 if uci.threads_supported else None,
                "move_overhead_option_available": uci.move_overhead_supported,
                "move_overhead_set_ms": 0 if uci.move_overhead_supported else None,
                "priority_applied": uci.priority_applied,
                "affinity_applied": uci.affinity_applied,
            }
            for repeat in range(args.repeats):
                for name, fen in POSITIONS.items():
                    for budget in budgets:
                        item = {"net": label, "repeat": repeat, "position": name,
                                "fen": fen, "budget_type": budget_type, "budget": budget}
                        item.update(uci.search(fen, budget, budget_type))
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
