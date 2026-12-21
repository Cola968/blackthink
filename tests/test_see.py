#!/usr/bin/env python3
"""Differential test: Blackthink's SEE ('see <move>' UCI diagnostic) against an independent
reference SEE written with python-chess (recursive exchange with physically removed pieces).

Usage: test_see.py <path-to-blackthink> [positions]   (exit code 1 on any mismatch)
Covers every capture (incl. en passant, excluding promotions) in random game positions.
"""
import random
import subprocess
import sys

import chess

VAL = {chess.PAWN: 100, chess.KNIGHT: 310, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 950, chess.KING: 20000}


def least_valuable(board, color, sq):
    mask = board.attackers_mask(color, sq)
    for pt in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING):
        m = mask & board.pieces_mask(pt, color)
        while m:
            origin = chess.lsb(m)
            m &= m - 1
            # A recapture is unavailable if it leaves the king exposed along an
            # absolute pin. Captures that stay on the pin ray remain candidates.
            if board.is_pinned(color, origin) and not (board.pin(color, origin) & chess.BB_SQUARES[sq]):
                continue
            return origin, pt
    return None, None


def exch(board, sq, side, target_val):
    """Best gain for `side` capturing the piece worth target_val on sq (may also decline: >= 0)."""
    a_sq, pt = least_valuable(board, side, sq)
    if a_sq is None:
        return 0
    if pt == chess.KING and board.attackers_mask(not side, sq):
        return 0  # king may not capture into a defended square
    b = board.copy(stack=False)
    b.remove_piece_at(a_sq)
    return max(0, target_val - exch(b, sq, not side, VAL[pt]))


def reference_see(board, move):
    us = board.turn
    b = board.copy(stack=False)
    mover = b.piece_type_at(move.from_square)
    if board.is_en_passant(move):
        victim_val = VAL[chess.PAWN]
        b.remove_piece_at(move.to_square + (-8 if us == chess.WHITE else 8))
    else:
        victim_val = VAL[b.piece_type_at(move.to_square)]
    b.remove_piece_at(move.from_square)
    return victim_val - exch(b, move.to_square, not us, VAL[mover])


def main():
    exe = sys.argv[1]
    n_pos = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    rng = random.Random(20261207)
    cases = []
    # Regression: e2xf3 is a pseudo-recapture but illegal because the e2 pawn
    # is absolutely pinned to the e1 king by the queen on e7. SEE is +310,
    # not -20; this distinguishes the oracle's pin handling from engine logic.
    pinned_fen = "1r6/p2pq3/2b3k1/8/2P2pPR/P4N2/3PP3/RNB1KB2 b Q - 1 23"
    pinned_board = chess.Board(pinned_fen)
    pinned_move = chess.Move.from_uci("c6f3")
    if not pinned_board.is_legal(pinned_move) or not pinned_board.is_pinned(chess.WHITE, chess.E2):
        print("FAIL: pinned-recapture fixture is invalid")
        return 1
    pinned_reference = reference_see(pinned_board, pinned_move)
    if pinned_reference != 310:
        print(f"FAIL: pinned-recapture reference expected +310, got {pinned_reference}")
        return 1
    cases.append((pinned_fen, pinned_move.uci(), pinned_reference))
    for _ in range(n_pos):
        b = chess.Board()
        for _ in range(rng.randint(8, 90)):
            moves = list(b.legal_moves)
            if not moves:
                break
            # prefer captures a bit so tactical positions are well represented
            caps = [m for m in moves if b.is_capture(m)]
            b.push(rng.choice(caps) if caps and rng.random() < 0.35 else rng.choice(moves))
        if b.is_game_over():
            continue
        for m in b.legal_moves:
            if b.is_capture(m) and not m.promotion:
                cases.append((b.fen(), m.uci(), reference_see(b, m)))
    script = "".join(f"position fen {f}\nsee {m}\n" for f, m, _ in cases) + "quit\n"
    out = subprocess.run([exe], input=script, capture_output=True, text=True, timeout=300).stdout
    got = [int(l.split()[-1]) for l in out.splitlines() if l.startswith("info string see ")]
    if len(got) != len(cases):
        print(f"FAIL: expected {len(cases)} answers, got {len(got)}")
        return 1
    bad = [(c, g) for c, g in zip(cases, got) if c[2] != g]
    for (f, m, ref), g in bad[:10]:
        print(f"MISMATCH {f} {m}: reference {ref}, engine {g}")
    print(f"{len(cases)} captures in {n_pos} positions: {len(bad)} mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
