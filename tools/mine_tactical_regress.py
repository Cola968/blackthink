#!/usr/bin/env python3
"""Mine provable tactical mistakes in our own saved calibration/bot PGNs.

No engine labels; enumerate legal moves with python-chess. Only an observed
missed mate-in-one or an avoidable immediate opponent mate becomes a case.
Optional mate-in-two proofs are bounded to positions with at most eight pieces.
The result is a regression holdout, never training data.
"""
import argparse
import hashlib
import json
from pathlib import Path
import chess
import chess.pgn


def actual_terminal(board):
    return (board.outcome(claim_draw=False) is not None
            or board.is_repetition(3) or board.is_fifty_moves())


def mates_in_one(board):
    if actual_terminal(board):
        return []
    out=[]
    for move in list(board.generate_legal_moves()):
        if not board.gives_check(move):
            continue
        board.push(move)
        if board.is_checkmate():out.append(move)
        board.pop()
    return out


def allows_mate(board, move):
    board.push(move)
    try:return bool(mates_in_one(board))
    finally:board.pop()


def winning_in_two(board, move):
    board.push(move)
    try:
        if board.is_checkmate():return True
        if actual_terminal(board):return False
        for reply in list(board.legal_moves):
            board.push(reply)
            try:
                if not mates_in_one(board):return False
            finally:board.pop()
        return True
    finally:board.pop()


def tactical_case(board, played, mate2=False):
    # FEN regression runner cannot replay historical repetition. Exclude
    # positions where a draw could affect a one/two-ply proof.
    if board.halfmove_clock>=96 or actual_terminal(board):
        return None
    b=chess.Board(board.fen())
    best=mates_in_one(b)
    if best:
        if played not in best:
            return "missed-mate1",best,[]
        return None
    if mate2 and len(b.piece_map())<=8 and not winning_in_two(b,played):
        # Exhaustive proof, including quiet first moves. Historical and
        # FEN-only solution sets must match before publishing a case.
        best=[m for m in b.legal_moves if winning_in_two(b,m)]
        if best and set(best)=={m for m in board.legal_moves if winning_in_two(board,m)}:
            return "missed-mate2",best,[]
    if not allows_mate(board,played) or not allows_mate(b,played):
        return None
    avoid=[m for m in b.legal_moves if allows_mate(b,m)]
    if not avoid or len(avoid)==b.legal_moves.count() or set(avoid)!={m for m in board.legal_moves if allows_mate(board,m)}:
        return None
    return "allows-mate1",[],avoid


def mine(path, player, min_ply=8, mate2=False, max_cases=64):
    raw=Path(path).read_bytes()
    source=hashlib.sha256(raw).hexdigest()
    cases=[];seen=set()
    with Path(path).open(encoding="utf-8-sig") as file:
        ordinal=0
        while (game:=chess.pgn.read_game(file)) is not None:
            ordinal+=1
            if game.errors:raise ValueError(f"invalid PGN game {ordinal}")
            board=game.board()
            for ply,move in enumerate(game.mainline_moves()):
                label=game.headers["White" if board.turn else "Black"]
                if ply>=min_ply and label==player:
                    hit=tactical_case(board,move,mate2)
                    if hit:
                        kind,best,avoid=hit
                        key=" ".join(board.fen().split()[:4])
                        if key not in seen:
                            seen.add(key)
                            cases.append(dict(id=f"own-{source[:8]}-{ordinal}-{ply}-{kind}",
                                kind=kind,fen=board.fen(),bm=sorted(board.san(m) for m in best),
                                am=sorted(board.san(m) for m in avoid),played=board.san(move),
                                source_sha256=source,game=ordinal,ply=ply,
                                opponent=game.headers["Black" if board.turn else "White"],
                                result=game.headers.get("Result","*")))
                            if len(cases)>=max_cases:return cases
                board.push(move)
    return cases


def epd(cases):
    lines=["# Own-game tactical proof cases. Evaluation-only; never training labels."]
    for c in cases:
        ops=[]
        for key in ("bm","am"):
            if c[key]:ops.append(key+" "+" ".join(c[key]))
        ops.append('id '+json.dumps(c["id"]))
        ops.append('c0 '+json.dumps(f'PGN {c["source_sha256"][:12]} game {c["game"]} ply {c["ply"]} played {c["played"]}'))
        lines.append(c["fen"]+" "+"; ".join(ops)+";")
    return "\n".join(lines)+"\n"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pgn",required=True,type=Path)
    p.add_argument("--player",required=True)
    p.add_argument("--epd",required=True,type=Path)
    p.add_argument("--json",required=True,type=Path)
    p.add_argument("--mate2",action="store_true")
    p.add_argument("--max-cases",type=int,default=64)
    a=p.parse_args()
    if a.max_cases<1:p.error("positive case limit required")
    cases=mine(a.pgn,a.player,mate2=a.mate2,max_cases=a.max_cases)
    if a.epd.exists() or a.json.exists():raise ValueError("use fresh outputs")
    a.epd.write_text(epd(cases),encoding="utf-8")
    a.json.write_text(json.dumps(cases,indent=2)+"\n",encoding="utf-8")
    print(f"{len(cases)} proven observed mistakes")
if __name__=="__main__":main()
