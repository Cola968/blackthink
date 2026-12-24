"""One real UCI engine per network audit, never one process per FEN."""
import re
import subprocess
from pathlib import Path


def engine_evals(engine, net_path, fens, *, timeout=120):
    fens = list(fens)
    if not fens:
        raise ValueError("empty FEN audit")
    net_path = str(Path(net_path).resolve())
    if any("\n" in s or "\r" in s for s in [net_path, *fens]):
        raise ValueError("newlines in UCI input")
    commands = ["uci", "setoption name EvalFile value " + net_path,
                "setoption name EvalMode value nnue", "isready"]
    for fen in fens:
        commands += ["position fen " + fen, "eval"]
    commands.append("quit")
    proc = subprocess.run([str(Path(engine).resolve())],
                          input="\n".join(commands) + "\n", capture_output=True,
                          text=True, timeout=timeout, check=True)
    lines = proc.stdout.splitlines()
    if ("uciok" not in lines or "readyok" not in lines or
            not any(x.startswith("info string EvalFile loaded:") for x in lines) or
            any("EvalFile rejected" in x or "invalid fen" in x or
                "invalid position" in x for x in lines)):
        raise RuntimeError("engine preflight failed: " + proc.stdout[:3000] + proc.stderr[:1000])
    scores = []
    for line in lines:
        match = re.fullmatch(r"info string eval (-?\d+) \(side to move, NNUE\)", line)
        if match:
            scores.append(int(match[1]))
    if len(scores) != len(fens):
        raise RuntimeError(f"expected {len(fens)} pure NNUE evals, got {len(scores)}")
    return scores


def record_fen(record):
    """BTDATA stores position/turn, not rights or clocks. NNUE sees only these."""
    import chess
    if len(record) != 32:
        raise ValueError("invalid BTDATA record length")
    occupancy = int.from_bytes(bytes(record[:8]), "little")
    board = chess.Board(None)
    stm = int(record[27])
    if stm not in (0, 1):
        raise ValueError("invalid side")
    board.turn = stm == 0
    for i, sq in enumerate(chess.scan_forward(occupancy)):
        code = (int(record[8+i//2]) >> (4*(i%2))) & 15
        if code > 11:
            raise ValueError("invalid piece nibble")
        board.set_piece_at(sq, chess.Piece(code % 6 + 1, code < 6))
    if not board.is_valid():
        raise ValueError("invalid packed board")
    return board.fen()
