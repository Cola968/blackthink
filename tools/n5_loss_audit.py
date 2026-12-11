#!/usr/bin/env python3
"""Audit of all lost/drawn Lichess games of the bot (saved PGNs with engine [%eval cp,depth] notes and [%clk]).

Stage 1 (always): per game, own-move eval series (from the engine's own search note), clock before each own move,
 candidates = own moves whose eval falls >= DROP cp (own perspective) vs the previous own move's note.
 Class per game: flag (Termination Time forfeit and we lost), plus per candidate: opening(ply<20) / endgame(<=6 non-pawn
 pieces) / middlegame, time_trouble (own clock < max(10s, 5% base)), and mate-score events.
Stage 2 (--replay ENGINE NET NODES): re-search the position before every non-time-trouble candidate with the current
 engine, and with searchmoves=[played move]; a screening candidate is marked at N nodes when a different best move is found and the played move scores
 >= DROP below the best move found. This is not a proved historical error; restricted and unrestricted searches distribute nodes differently. usage: n5_loss_audit.py PGN_DIR OUT.json [--replay EXE NET NODES]"""
import json, re, sys, hashlib
from pathlib import Path
import chess, chess.pgn, chess.engine

DROP = 150
def tcinfo(tc):
    try: b, i = (int(x) for x in tc.split("+")); return b, i
    except Exception: return 0, 0
def clk(c):
    m = re.search(r"\[%clk (\d+):(\d+):(\d+(?:\.\d+)?)\]", c or "")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None
def evnote(c):
    m = re.search(r"\[%eval (#?-?[\d.]+),(\d+)\]", c or "")
    if not m: return None
    v = m.group(1)
    if v.startswith("#"): return (30000 if int(v[1:]) > 0 else -30000), int(m.group(2))
    return round(float(v) * 100), int(m.group(2))
def npieces(b): return sum(len(b.pieces(t, c)) for t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) for c in (True, False))

def audit(d):
    out = []
    for f in sorted(Path(d).glob("*.pgn")):
        with open(f, encoding="utf-8", errors="replace") as fh: g = chess.pgn.read_game(fh)
        if not g or g.errors: continue
        h = g.headers; res = h.get("Result")
        if res not in ("1-0", "0-1", "1/2-1/2"): continue
        is_white = h.get("White", "").casefold() == "blackthink"
        is_black = h.get("Black", "").casefold() == "blackthink"
        if is_white == is_black: continue
        me_w = is_white
        score = 0.5 if res == "1/2-1/2" else 1.0 if (res == "1-0") == me_w else 0.0
        if score == 1.0: continue
        base, inc = tcinfo(h.get("TimeControl", ""))
        board = g.board(); series = []
        initial_fen = board.fen(en_passant="fen")
        nodes = list(g.mainline())
        for ply, n in enumerate(nodes):
            mover_w = board.turn
            if mover_w == me_w:
                # engine note sits at the end of the first alternative variation attached to the PARENT of this node
                ev = None
                for var in n.parent.variations[1:]:
                    last = var
                    while last.variations: last = last.variations[0]
                    ev = evnote(last.comment) or ev
                # clock before own move = clock after our previous move + increment (approx.); use previous own clk note
                series.append({"ply": ply + 1, "uci": n.move.uci(), "san": board.san(n.move), "fen": board.fen(en_passant="fen"), "history": [m.uci() for m in board.move_stack], "eval_white": ev[0] if ev else None,
                               "depth": ev[1] if ev else None, "clk_after": clk(n.comment), "pieces": npieces(board)})
            board.push(n.move)
        sgn = 1 if me_w else -1
        cands = []; last = None
        for s in series:
            if s["eval_white"] is None: continue
            if last is not None and s["ply"] == last["ply"] + 2:
                # surprise after our move `last`: our own next search sees the position (after the opponent's reply) much worse than
                # our search expected when it chose `last` -> blame move = last, position = last["fen"]
                drop = (last["eval_white"] - s["eval_white"]) * sgn
                if drop >= DROP and last["eval_white"] * sgn > -200:  # turning points only (not already lost)
                    tt = last["clk_after"] is not None and last["clk_after"] < max(10, 0.05 * base)
                    phase = "opening" if last["ply"] < 20 else "endgame" if last["pieces"] <= 6 else "middlegame"
                    cands.append({"ply": last["ply"], "move": last["san"], "uci": last["uci"], "fen_before": last["fen"], "initial_fen": initial_fen, "history_uci": last["history"], "eval_before_own": last["eval_white"] * sgn,
                                  "eval_next_own": s["eval_white"] * sgn, "drop": drop, "depth": last["depth"], "phase": phase, "time_trouble": tt,
                                  "clock_after": last["clk_after"]})
            last = s
        out.append({"id": h.get("GameId"), "date": h.get("UTCDate"), "tc": h.get("TimeControl"), "opp": h.get("Black" if me_w else "White"),
                    "opp_elo": h.get("BlackElo" if me_w else "WhiteElo"), "color": "W" if me_w else "B", "result": res, "score": score,
                    "term": h.get("Termination"), "flag_loss": h.get("Termination") == "Time forfeit" and score == 0.0,
                    "sha": h.get("BlackthinkNNUESHA256") or "", "src": h.get("BlackthinkSourceCommit") or "", "plies": len(nodes),
                    "last_clk_own": next((s["clk_after"] for s in reversed(series) if s["clk_after"] is not None), None), "candidates": cands})
    return out

def replay_board(c):
    # The same FEN can have different repetition history. Fail closed on old
    # audit JSON that lacks the move stack, rather than silently losing it.
    b = chess.Board(c["initial_fen"])
    for uci in c["history_uci"]:
        b.push_uci(uci)
    if b.fen(en_passant="fen") != c["fen_before"]:
        raise ValueError("history/FEN mismatch")
    played = chess.Move.from_uci(c["uci"])
    if played not in b.legal_moves:
        raise ValueError("recorded move is illegal")
    return b, played

def replay_candidate(eng, c, nodes):
    b, played = replay_board(c)
    limit = chess.engine.Limit(nodes=nodes)
    # Different game tokens send ucinewgame before each search on Blackthink.
    # This resets TT/history/correction state, including between candidates.
    best = eng.analyse(b, limit, game=object())
    alt = eng.analyse(b, limit, root_moves=[played], game=object())
    def valid(i):
        return bool(i.get("pv")) and "score" in i and not i.get("lowerbound") and not i.get("upperbound")
    if not valid(best) or not valid(alt):
        return {"nodes": nodes, "status": "incomplete_or_bound", "reproducible": False}
    bestmove=best["pv"][0]
    if bestmove not in b.legal_moves or alt["pv"][0] != played:
        raise ValueError("engine returned invalid or unrestricted PV")
    s1, s2 = best["score"].pov(b.turn), alt["score"].pov(b.turn)
    gap = s1.score() - s2.score() if not (s1.is_mate() or s2.is_mate()) else None
    return {"nodes":nodes, "status":"screening_only", "best":bestmove.uci(),
            "best_score":s1.score(), "played_score":s2.score(),
            "best_mate":s1.mate(), "played_mate":s2.mate(),
            "actual_best_nodes":best.get("nodes"), "actual_played_nodes":alt.get("nodes"),
            "best_depth":best.get("depth"), "played_depth":alt.get("depth"),
            "same_move":bestmove==played, "gap":gap,
            "reproducible":bestmove!=played and gap is not None and gap>=DROP,
            "mate_review":s1.is_mate() or s2.is_mate()}

def digest(p):
    with Path(p).open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def replay(games, exe, net, nodes):
    if nodes <= 0: raise ValueError("positive node budget required")
    exe, net = str(Path(exe).resolve(strict=True)), str(Path(net).resolve(strict=True))
    identity={"exe_sha256":digest(exe), "net_sha256":digest(net)}
    n=0
    with chess.engine.SimpleEngine.popen_uci([exe]) as eng:
        opts={"EvalFile":net,"Hash":256}
        if "EvalMode" in eng.options: opts["EvalMode"]="nnue"
        if "Threads" in eng.options: opts["Threads"]=1
        if "SyzygyPath" in eng.options: opts["SyzygyPath"]="<empty>"
        eng.configure(opts)
        for gm in games:
            for c in gm["candidates"]:
                if c["time_trouble"]: continue
                c["replay"] = replay_candidate(eng,c,nodes)
                c["replay"].update(identity)
                n+=1
    if identity!={"exe_sha256":digest(exe),"net_sha256":digest(net)}:
        raise ValueError("replay inputs changed")
    return n

if __name__ == "__main__":
    games = audit(sys.argv[1]); out = Path(sys.argv[2])
    if "--replay" in sys.argv:
        i = sys.argv.index("--replay"); replay(games, sys.argv[i + 1], sys.argv[i + 2], int(sys.argv[i + 3]))
    cands = [c for g in games for c in g["candidates"]]
    summ = {"losses_or_draws": len(games), "flag_losses": sum(g["flag_loss"] for g in games),
            "games_with_candidate": sum(1 for g in games if g["candidates"]), "candidates": len(cands),
            "time_trouble_candidates": sum(c["time_trouble"] for c in cands),
            "by_phase": {p: sum(c["phase"] == p for c in cands) for p in ("opening", "middlegame", "endgame")},
            "reproducible": sum(1 for c in cands if c.get("replay", {}).get("reproducible")),
            "replayed": sum(1 for c in cands if "replay" in c)}
    out.write_text(json.dumps({"summary": summ, "games": games}, indent=1), encoding="utf-8"); print(json.dumps(summ))

