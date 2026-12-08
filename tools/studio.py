#!/usr/bin/env python3
"""Local, read-only spectator dashboard. Never attach it to a rated human game."""
import argparse
import json
import math
import re
import threading
import time
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "studio"
FINAL_RE = re.compile(r"^final:.*?games\s+(\d+).*?W/D/L\s+(\d+)/(\d+)/(\d+).*?Elo\s+([+-]?\d+\.\d+)\s+\[([+-]?\d+\.\d+),\s*([+-]?\d+\.\d+)\]", re.M)


def training_samples(path):
    """Read only complete JSONL records from a bounded tail; never invent metrics."""
    if path is None:
        return []
    try:
        with path.open("rb") as f:
            size = f.seek(0, 2)
            start = max(0, size - 65536)
            f.seek(start)
            raw = f.read()
    except OSError:
        return []
    lines = raw.split(b"\n")
    if start:
        lines = lines[1:]
    lines = lines[:-1]  # final line may still be written
    result = []
    for line in lines:
        try:
            obj = json.loads(line)
            if not isinstance(obj, dict):
                continue
            row = {k: obj[k] for k in ("step", "loss", "val_loss", "epoch", "positions")
                   if type(obj.get(k)) in (int, float) and math.isfinite(obj[k])}
            if type(row.get("step")) is not int or row["step"] < 0:
                continue
            if isinstance(obj.get("checkpoint"), str):
                row["checkpoint"] = obj["checkpoint"][:200]
            result.append(row)
        except (ValueError, TypeError, OverflowError):
            continue
    return result[-150:]


def completed_matches(directory):
    if directory is None:
        return []
    result = []
    for path in sorted(directory.glob("A_s[1-9]*_vs_v02.txt")):
        if not re.fullmatch(r"A_s[1-9][0-9]*_vs_v02\.txt", path.name):
            continue
        try:
            if path.stat().st_size > 1024 * 1024:
                continue
            raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        m = FINAL_RE.search(raw)
        v = re.search(r"^verdict:\s+(.*?)\s+wall time", raw, re.M)
        if not m or not v:
            continue
        games, w, d, l = map(int, m.groups()[:4])
        if games != w + d + l:
            continue
        result.append(dict(stage=path.name.split("_")[1].upper(), games=games,
                           wdl=[w, d, l], elo=float(m[5]), lower=float(m[6]),
                           upper=float(m[7]), verdict=v[1]))
    return sorted(result, key=lambda r: int(r["stage"][1:]))


class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.data = dict(status="waiting", fen=None, moves=[], last_move=None,
                         white=None, black=None, search={}, evaluations=[], result="*",
                         reason=None, turn=None)
    def update(self, **kw):
        with self.lock:
            self.data = {**self.data, **kw}
    def snapshot(self):
        with self.lock:
            return dict(self.data)


def search_metrics(board, info):
    metrics = {k: info[k] for k in ("depth", "seldepth", "nodes", "nps", "time", "hashfull")
               if k in info}
    if "score" in info:
        score = info["score"].white()
        metrics["cp"] = score.score()
        metrics["mate"] = score.mate()
        metrics["bound"] = ("lower" if info.get("lowerbound") else "upper" if info.get("upperbound") else None)
        if not board.turn and metrics["bound"]:
            metrics["bound"] = "upper" if metrics["bound"] == "lower" else "lower"
    if info.get("pv"):
        try:
            metrics["pv"] = board.variation_san(info["pv"][:16])
        except ValueError:
            metrics["pv"] = None
    return metrics


def play(state, white, black, seconds, max_plies, stop, pgn_path=None):
    import chess
    import chess.engine
    import chess.pgn

    board = chess.Board()
    moves, evaluations = [], []
    state.update(status="starting", fen=board.fen(), turn="white")
    try:
        with ExitStack() as stack:
            engines = {}
            for color, path in ((chess.WHITE, white), (chess.BLACK, black)):
                engine = chess.engine.SimpleEngine.popen_uci(str(Path(path).resolve()), timeout=10)
                stack.callback(engine.close)
                stack.callback(engine.quit)
                engines[color] = engine
                opts = {k: v for k, v in {"Threads": 1, "Hash": 16}.items() if k in engine.options}
                if opts:
                    engine.configure(opts)
            names = {c: e.id.get("name", Path(white if c else black).name) for c, e in engines.items()}
            state.update(white=names[chess.WHITE] + " (W)", black=names[chess.BLACK] + " (B)")
            game_id = object()
            while not stop.is_set():
                outcome = board.outcome(claim_draw=True)
                if outcome:
                    state.update(status="finished", result=outcome.result(), reason=outcome.termination.name.lower())
                    break
                if max_plies and board.ply() >= max_plies:
                    state.update(status="stopped", reason="ply limit (not a draw)")
                    break
                state.update(status="playing", turn="white" if board.turn else "black", search={})
                with engines[board.turn].analysis(board, chess.engine.Limit(time=seconds), game=game_id) as analysis:
                    last_update = 0.0
                    for _ in analysis:
                        if stop.is_set():
                            analysis.stop()
                            break
                        now = time.monotonic()
                        if now - last_update >= 0.1:
                            state.update(search=search_metrics(board, analysis.info))
                            last_update = now
                    best = analysis.wait()
                    metrics = search_metrics(board, analysis.info)
                if stop.is_set():
                    break
                move = best.move
                if move is None or move not in board.legal_moves:
                    raise RuntimeError("Engine returned an illegal or missing move")
                moves.append(board.san(move))
                if metrics.get("cp") is not None and not metrics.get("bound"):
                    evaluations.append({"ply": board.ply() + 1, "cp": metrics["cp"]})
                board.push(move)
                state.update(fen=board.fen(), moves=moves.copy(), last_move=move.uci(),
                             evaluations=evaluations.copy(), search=metrics,
                             turn="white" if board.turn else "black")
            if stop.is_set():
                state.update(status="stopped", reason="operator stopped")
            if pgn_path:
                game = chess.pgn.Game.from_board(board)
                game.headers.update({"Event": "Blackthink Studio exhibition", "White": names[chess.WHITE],
                                     "Black": names[chess.BLACK], "Result": state.snapshot()["result"]})
                pgn_path.write_text(str(game) + "\n", encoding="utf-8")
    except Exception as exc:
        state.update(status="error", reason=str(exc))


def serve(args):
    state = State()
    stop = threading.Event()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                data = (ASSETS / "index.html").read_bytes()
                mime = "text/html; charset=utf-8"
            elif self.path == "/api/state":
                data = json.dumps({**state.snapshot(), "training": training_samples(args.training_log),
                                   "matches": completed_matches(args.matches_dir)}, allow_nan=False).encode()
                mime = "application/json"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self';")
            self.end_headers()
            self.wfile.write(data)
        def log_message(self, *unused):
            pass

    # Loopback only: no remote shell, engine commands, path serving or browser writes.
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as http:
        print(f"Blackthink Studio: http://127.0.0.1:{http.server_port}", flush=True)
        worker = None
        if args.white:
            worker = threading.Thread(target=play, args=(state, args.white, args.black, args.seconds,
                                                        args.max_plies, stop, args.pgn))
            worker.start()
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            if worker:
                worker.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--white", help="path to local UCI engine, optional for log-only mode")
    parser.add_argument("--black", help="path to local UCI engine")
    parser.add_argument("--seconds", type=float, default=0.75, help="fixed seconds per move (exhibition, not rating)")
    parser.add_argument("--max-plies", type=int, default=0, help="0 = no limit")
    parser.add_argument("--pgn", type=Path, help="optional output PGN, overwritten after game")
    parser.add_argument("--training-log", type=Path, help="optional trainer JSONL metrics file")
    parser.add_argument("--matches-dir", type=Path, help="optional completed Claude A-series logs")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if bool(args.white) != bool(args.black):
        parser.error("--white and --black must be supplied together")
    if not math.isfinite(args.seconds) or not 0.05 <= args.seconds <= 60 or args.max_plies < 0:
        parser.error("--seconds must be 0.05–60 and --max-plies nonnegative")
    if args.white:
        try:
            import chess.engine
            import chess.pgn
        except ImportError:
            parser.error("Install python-chess first: python -m pip install python-chess")
    serve(args)


if __name__ == "__main__":
    main()
