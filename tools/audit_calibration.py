#!/usr/bin/env python3
"""Independently reconcile PGNs with JSON game records."""
import argparse
import json
from pathlib import Path
import chess
import chess.pgn

def main():
    p=argparse.ArgumentParser()
    p.add_argument("directory")
    args=p.parse_args()
    d=Path(args.directory)
    rows=[json.loads(l) for l in (d/"games.jsonl").read_text().splitlines() if l]
    keys=set()
    with (d/"games.pgn").open() as f:
        for row in rows:
            game=chess.pgn.read_game(f)
            if game is None or game.errors: raise ValueError("missing or invalid PGN")
            white=row["blackthink_white"]
            w,b=(row["version"],row["opponent"]) if white else (row["opponent"],row["version"])
            for k,v in {"White":w,"Black":b,"Result":row["result"],"TimeControl":row["tc"],"Termination":row["termination"]}.items():
                if game.headers[k]!=v: raise ValueError(f"PGN mismatch {k}")
            moves=list(game.mainline_moves())
            if [m.uci() for m in moves[:len(row["opening"].split())]]!=row["opening"].split():
                raise ValueError("opening mismatch")
            board=game.board()
            for move in moves:
                if move not in board.legal_moves: raise ValueError("illegal move")
                board.push(move)
            if board.ply()!=row["plies"]: raise ValueError("ply count mismatch")
            if row["forfeit"] is None:
                outcome=board.outcome(claim_draw=True)
                if not outcome or outcome.result()!=row["result"] or outcome.termination.name.lower()!=row["termination"]:
                    raise ValueError("PGN outcome mismatch")
            k=(row["version"],row["opponent"],row["pair"],white)
            if k in keys: raise ValueError("duplicate game")
            keys.add(k)
        if chess.pgn.read_game(f) is not None: raise ValueError("unexpected extra PGN")
    for v,o,p,w in keys:
        if (v,o,p,not w) not in keys: raise ValueError("incomplete color pair")
    print(f"{len(rows)} games, {len(rows)//2} complete color pairs: PGN audit PASS")
if __name__=="__main__": main()
