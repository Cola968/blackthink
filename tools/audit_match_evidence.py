"""Strict, read-only replay of embedded PGNs before a teacher is promoted.
No external scores, no prospective draws, no tablebase adjudication.
"""
import io
import chess
import chess.pgn
from sprt import adjudicate_position


def opening_list(path):
    with open(path,encoding="utf-8") as f:
        out=[line.split() for line in f if line.strip() and not line.lstrip().startswith("#")]
    if not out:raise ValueError("empty openings")
    seen=set()
    for opening in out:
        b=chess.Board()
        for uci in opening:
            if adjudicate_position(b):raise ValueError("terminal opening")
            b.push_uci(uci)
        if adjudicate_position(b):raise ValueError("terminal opening")
        key=" ".join(b.fen().split()[:4])
        if key in seen:raise ValueError("duplicate opening position")
        seen.add(key)
    return out


def audit_pair(record, opening, nodes=None, tc=None):
    idx=record["idx"]
    actual_nodes=record.get("nodes")
    if actual_nodes!=nodes or (nodes is None and not tc):
        raise ValueError("match mode does not match persisted pair")
    pgn=record.get("pgn")
    if not isinstance(pgn,list) or len(pgn)!=2 or record["forfeits"]:
        raise ValueError("missing complete forfeit-free PGN pair")
    points=[]
    for i,raw in enumerate(pgn):
        f=io.StringIO(raw)
        g=chess.pgn.read_game(f)
        if not g or g.errors or chess.pgn.read_game(f) is not None:
            raise ValueError("invalid PGN evidence")
        h=g.headers
        if (h.get("Round")!=f"{idx+1}.{i+1}" or
            h.get("White")!=("candidate" if i==0 else "baseline") or
            h.get("Black")!=("baseline" if i==0 else "candidate")):
            raise ValueError("round or colour mismatch")
        if nodes is not None:
            if h.get("NodeLimit")!=str(nodes) or h.get("TimeControl")!="-":
                raise ValueError("fixed node PGN header mismatch")
        elif h.get("TimeControl")!=tc or "NodeLimit" in h:
            raise ValueError("clock PGN header mismatch")
        b=g.board()
        if b.fen()!=chess.STARTING_FEN:raise ValueError("unexpected start position")
        moves=list(g.mainline_moves())
        if [m.uci() for m in moves[:len(opening)]]!=opening:
            raise ValueError("opening mismatch")
        for move in moves:
            if adjudicate_position(b):raise ValueError("continued after result")
            if move not in b.legal_moves:raise ValueError("illegal game move")
            b.push(move)
        result=adjudicate_position(b)
        if not result or h.get("Result")!=result.result() or h.get("Termination")!=result.termination.name.lower():
            raise ValueError("non-rule or mismatched game termination")
        score={"1-0":1,"0-1":0,"1/2-1/2":.5}[result.result()]
        points.append(score if i==0 else 1-score)
    if points!=record["game_points"] or int(2*sum(points))!=record["penta"]:
        raise ValueError("score not supported by PGN")
    return points
