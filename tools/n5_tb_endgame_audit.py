#!/usr/bin/env python3
"""Objective endgame audit with local 3-5 man Syzygy tablebases (WDL+DTZ) over all saved games of the bot. Post-game analysis only; the tables
are never used as training labels.

For every own move played from a position with <= 5 men (replayed from the start, so the halfmove clock is exact):
  win_thrown     tablebase win (WDL +2) for us before the move, but the move leaves a draw or worse (cursed win +1 counts as a draw by the
                 50-move rule and is reported separately as win_cursed)
  draw_lost      drawn position (0, or blessed loss -1 = draw) turned into a lost one
  win_cursed     win turned into a cursed win that the 50-move rule turns into a draw (conversion too slow)
Won tablebase endgames that end drawn are listed with the draw reason (repetition / fifty_move / stalemate): a TB win drawn by repetition or the
50-move rule is a conversion failure even though every single move kept the WDL value.
Per game: first <= 5-man position that is a tablebase win for us and the final result -> 'conversion rate' of won endgames.
Rates per 1000 own endgame moves per build; all event positions are listed with FEN so they can become permanent regression tests.
usage: n5_tb_endgame_audit.py PGN_DIR SYZYGY_DIR OUT.json"""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
import chess, chess.pgn, chess.syzygy

SHUF = 0


def men(b): return chess.popcount(b.occupied)


def wdl_own(tb, b, color):
    try: w = tb.probe_wdl(b)
    except Exception: return None
    return w if b.turn == color else -w


def audit_game(tb, g):
    h = g.headers; res = h.get("Result")
    if res not in ("1-0", "0-1", "1/2-1/2"): return None
    me = chess.WHITE if h.get("White") == "Blackthink" else chess.BLACK
    score = 0.5 if res == "1/2-1/2" else 1.0 if (res == "1-0") == (me == chess.WHITE) else 0.0
    b = g.board(); ev = []; moves = 0; first_win = None; first_draw = None
    for ply, mv in enumerate(g.mainline_moves()):
        if b.turn == me and men(b) <= 5 and not b.is_game_over(claim_draw=False):
            w0 = wdl_own(tb, b, me)
            if w0 is not None:
                moves += 1
                if w0 == 2 and first_win is None: first_win = {"ply": ply + 1, "fen": b.fen()}
                if w0 == 0 and first_draw is None: first_draw = {"ply": ply + 1, "fen": b.fen()}
                try: d0 = tb.probe_dtz(b)
                except Exception: d0 = None
                fen = b.fen(); san = b.san(mv); cap = b.is_capture(mv) or b.piece_at(mv.from_square).piece_type == chess.PAWN
                b.push(mv); w1 = wdl_own(tb, b, me)
                if b.is_checkmate(): w1 = 2
                elif b.is_stalemate() or b.is_insufficient_material(): w1 = 0
                if w1 is not None:
                    k = None
                    if w0 == 2 and w1 <= 0: k = "win_thrown"
                    elif w0 == 2 and w1 == 1: k = "win_cursed"
                    elif w0 >= 0 and w1 == -2: k = "draw_lost" if w0 in (0, -1, 1) else "win_thrown"
                    elif w0 == 1 and w1 <= 0 and w1 > -2: k = "win_thrown"
                    if k: ev.append({"kind": k, "ply": ply + 1, "move": san, "uci": mv.uci(), "fen_before": fen, "wdl_before": w0, "wdl_after": w1})
                b.pop()
        b.push(mv)
    why = None
    if res == "1/2-1/2":
        why = ("stalemate" if b.is_stalemate() else "insufficient" if b.is_insufficient_material() else "repetition" if b.is_repetition(3)
               else "fifty_move" if b.halfmove_clock >= 100 else "agreed_or_other")
    return {"draw_reason": why, "id": h.get("GameId"), "opp": h.get("Black" if me == chess.WHITE else "White"), "result": res, "score": score, "src": (h.get("BlackthinkSourceCommit") or "")[:7],
            "net": (h.get("BlackthinkNNUESHA256") or "")[:8], "tb_own_moves": moves, "events": ev, "first_tb_win": first_win, "first_tb_draw": first_draw}


def main():
    pgn_dir, tbdir, outp = sys.argv[1:4]
    tb = chess.syzygy.open_tablebase(tbdir)
    games = []
    for f in sorted(Path(pgn_dir).glob("*.pgn")):
        with open(f, encoding="utf-8", errors="replace") as fh: g = chess.pgn.read_game(fh)
        if g:
            a = audit_game(tb, g)
            if a: games.append(a)
    per = defaultdict(Counter)
    for a in games:
        k = f"{a['src'] or 'old'}/{a['net'] or 'old'}"; c = per[k]
        c["games"] += 1; c["tb_own_moves"] += a["tb_own_moves"]
        for e in a["events"]: c[e["kind"]] += 1
        if a["first_tb_win"]: c["won_endgames"] += 1; c["won_endgame_points"] += a["score"]; c["won_endgames_converted"] += a["score"] == 1.0
        if a["first_tb_draw"] and not a["first_tb_win"]: c["drawn_endgames"] += 1; c["drawn_endgame_points"] += a["score"]
    rep = {}
    for k, c in per.items():
        n = max(1, c["tb_own_moves"])
        rep[k] = {**dict(c), "errors_per_1000_tb_moves": round(1000 * (c["win_thrown"] + c["win_cursed"] + c["draw_lost"]) / n, 2),
                  "conversion_rate": round(c["won_endgames_converted"] / c["won_endgames"], 3) if c["won_endgames"] else None}
    Path(outp).write_text(json.dumps({"games": len(games), "by_build": rep, "detail": games}, indent=1), encoding="utf-8")
    print(json.dumps({"games": len(games), "by_build": rep}, indent=1))
    for a in games:
        if a["first_tb_win"] and a["score"] < 1: print("UNCONVERTED", a["id"], a["opp"], a["result"], a["draw_reason"], a["src"], a["first_tb_win"]["fen"])
    ev = [(a["id"], a["opp"], e) for a in games for e in a["events"]]
    for gid, opp, e in ev[:40]: print(gid, opp, e["kind"], e["ply"], e["move"], e["wdl_before"], "->", e["wdl_after"])


if __name__ == "__main__":
    main()
