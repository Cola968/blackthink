#!/usr/bin/env python3
"""Stage 1 of the blunder audit (no engine needed): classify weaknesses in ALL saved Lichess games of the bot from the engine's own
[%eval cp,depth] notes, [%clk] and the moves. Builds on tools/n5_loss_audit.py helpers (no parallel system); the NDJSON diagnostics of
tools/n4_lichess_audit.py (ec6316c) remain the source for flag/latency statistics.

Detectors (own moves only; e_k = own-perspective eval note at the position before own move k):
  eval_loss     e_k - e_(k+1) >= 200 cp (blame = move k); tagged lost_already when e_k <= -200
  hung_piece    after own move k the opponent's actual reply wins >= 200 cp of material by a static exchange (SEE, python-chess swap list)
  squandered_win   max own eval >= +300 and the game is not won;  squandered_draw  own eval >= -50 at ply >= 20, then lost
  creeping      own eval falls >= 300 cp over <= 6 own moves with no single step >= 150
  missed_mate   a note shows a forced mate for us that is not delivered within its distance (+2 plies slack)
  mated_by      the opponent mates us after a note that did not see it (mate score against us appears right after a normal eval)
  draw_throw    stalemate or repetition/50-move draw while the last own eval was >= +200
Themes on each blame position (static): king_safety, development, pawn_structure, endgame, plus time_trouble (clock < max(10 s, 5 % base)).
Rates per 1000 own moves are reported per engine build (source commit prefix / net prefix).
usage: n5_blunder_audit.py PGN_DIR OUT.json [--since YYYY.MM.DD]"""
import json, re, sys, math
from collections import Counter, defaultdict
from pathlib import Path
import chess, chess.pgn
sys.path.insert(0, str(Path(__file__).resolve().parent))
from n5_loss_audit import clk, evnote, npieces, tcinfo

VAL = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 20000}
MATE = 30000


def tb_exempt():
    """(fen_before, uci) of own moves that independent tablebase evidence proves objectively WDL-preserving (never classified as blunders).
    Source: tests/fixtures/*tablebase*.json (e.g. research/vidbot-tablebase-evidence, commit 5e7f6fe). Used as audit validation only, not as labels."""
    ex = set()
    for f in sorted((Path(__file__).resolve().parents[1] / "tests/fixtures").glob("*tablebase*.json")):
        for c in json.loads(f.read_text(encoding="utf-8")).get("cases", []):
            if c.get("root_category") == c.get("child_category") and c["played"] in c.get("wdl_preserving_moves", []):
                ex.add((c["fen"], c["played"]))
    return ex


def see_gain(board, move):
    """Exchange value (cp) the mover wins with `move` (swap-list SEE, ignores pins/x-rays beyond simple removal)."""
    to = move.to_square
    victim = board.piece_at(to)
    gain = [VAL[victim.piece_type] if victim else (100 if board.is_en_passant(move) else 0)]
    b = board.copy(stack=False); b.push(move)
    attacker_val = VAL[board.piece_at(move.from_square).piece_type]
    side = b.turn
    while True:
        atk = b.attackers(side, to)
        if not atk: break
        # least valuable attacker
        sq = min(atk, key=lambda s: VAL[b.piece_at(s).piece_type])
        gain.append(attacker_val - gain[-1])
        attacker_val = VAL[b.piece_at(sq).piece_type]
        m = chess.Move(sq, to)
        if b.piece_at(sq).piece_type == chess.PAWN and chess.square_rank(to) in (0, 7): m.promotion = chess.QUEEN
        b.push(m); side = b.turn
        if len(gain) > 12: break
    while len(gain) > 1:
        gain[-2] = -max(-gain[-2], gain[-1]); gain.pop()
    return gain[0]


def best_capture_gain(board):
    best = 0
    for m in board.legal_moves:
        if board.is_capture(m):
            best = max(best, see_gain(board, m))
    return best


def themes(board, color, fen_plies):
    t = []
    ksq = board.king(color)
    if ksq is not None:
        zone = chess.SquareSet(chess.BB_KING_ATTACKS[ksq] | chess.BB_SQUARES[ksq])
        att = sum(1 for s in zone for a in board.attackers(not color, s))
        shield = 0
        r = 1 if color == chess.WHITE else -1
        kf, kr = chess.square_file(ksq), chess.square_rank(ksq)
        for df in (-1, 0, 1):
            f = kf + df
            if 0 <= f < 8 and 0 <= kr + r < 8 and board.piece_at(chess.square(f, kr + r)) == chess.Piece(chess.PAWN, color): shield += 1
        if att >= 4 and board.pieces(chess.QUEEN, not color) or (att >= 6) or (shield <= 1 and att >= 3 and len(board.pieces(chess.QUEEN, not color))):
            t.append("king_safety")
    home = 0 if color == chess.WHITE else 7
    undeveloped = sum(1 for sq in board.pieces(chess.KNIGHT, color) | board.pieces(chess.BISHOP, color) if chess.square_rank(sq) == home)
    if fen_plies >= 16 and undeveloped >= 2: t.append("development")
    pw = board.pieces(chess.PAWN, color); cnt = Counter(chess.square_file(s) for s in pw)
    doubled = sum(v - 1 for v in cnt.values()); iso = sum(1 for f in cnt if not cnt.get(f - 1) and not cnt.get(f + 1))
    if doubled + iso >= 3: t.append("pawn_structure")
    if npieces(board) <= 6: t.append("endgame")
    return t


def game_records(g):
    h = g.headers; me_w = h.get("White") == "Blackthink"; base, inc = tcinfo(h.get("TimeControl", ""))
    board = g.board(); rec = []
    nodes = list(g.mainline())
    for ply, n in enumerate(nodes):
        if (ply % 2 == 0) == me_w:
            ev = None
            for var in n.parent.variations[1:]:
                last = var
                while last.variations: last = last.variations[0]
                ev = evnote(last.comment) or ev
            rec.append({"ply": ply + 1, "uci": n.move.uci(), "san": board.san(n.move), "fen": board.fen(), "e": None if ev is None else ev[0] * (1 if me_w else -1),
                        "depth": None if ev is None else ev[1], "clk_after": clk(n.comment), "pieces": npieces(board)})
        board.push(n.move)
    return me_w, base, inc, rec, nodes


def audit_game(g):
    h = g.headers; res = h.get("Result")
    if res not in ("1-0", "0-1", "1/2-1/2"): return None
    me_w, base, inc, rec, nodes = game_records(g)
    score = 0.5 if res == "1/2-1/2" else 1.0 if (res == "1-0") == me_w else 0.0
    color = chess.WHITE if me_w else chess.BLACK
    out = {"id": h.get("GameId"), "date": h.get("UTCDate"), "tc": h.get("TimeControl"), "opp": h.get("Black" if me_w else "White"),
           "opp_elo": h.get("BlackElo" if me_w else "WhiteElo"), "color": "W" if me_w else "B", "result": res, "score": score,
           "term": h.get("Termination"), "net": (h.get("BlackthinkNNUESHA256") or "")[:8], "src": (h.get("BlackthinkSourceCommit") or "")[:7],
           "own_moves": len(rec), "events": []}
    ev = [r for r in rec if r["e"] is not None]
    # board after own move, for hung-piece check
    def add(kind, r, **kw):
        out["events"].append({"kind": kind, "ply": r["ply"], "move": r["san"], "uci": r["uci"], "fen_before": r["fen"], **kw})
    for a, b in zip(ev, ev[1:]):
        drop = a["e"] - b["e"]
        tt = a["clk_after"] is not None and a["clk_after"] < max(10, 0.05 * base)
        if drop >= 200 and abs(a["e"]) < 29000:
            bd = chess.Board(a["fen"]); mv = chess.Move.from_uci(a["uci"])
            th = themes(bd, color, a["ply"]) + (["time_trouble"] if tt else [])
            add("eval_loss", a, eval_before=a["e"], eval_next=b["e"], drop=drop, depth=a["depth"], lost_already=a["e"] <= -200, themes=th)
    # hung pieces (actual opponent reply)
    for idx, r in enumerate(rec):
        pos = r["ply"]  # ply number of own move (1-based)
        if pos >= len(nodes): continue
        bd0 = chess.Board(r["fen"]); mv = chess.Move.from_uci(r["uci"])
        own_gain = (VAL[bd0.piece_at(mv.to_square).piece_type] if bd0.piece_at(mv.to_square) else 100 if bd0.is_en_passant(mv) else 0)
        bd = bd0.copy(stack=False); bd.push(mv)
        nxt = nodes[pos].move  # opponent reply (index pos = ply pos+1)
        if nxt in bd.legal_moves and bd.is_capture(nxt):
            g_ = see_gain(bd, nxt) - own_gain  # net swing of the pair of moves (our capture is credited)
            if g_ >= 200 and (r["e"] is None or r["e"] > -500):
                add("hung_piece", r, loss_cp=g_, reply=bd.san(nxt), e_before=r["e"])
    # squandered / creeping / mates
    es = [r["e"] for r in ev]
    if ev:
        mx = max(ev, key=lambda r: r["e"])
        if mx["e"] >= 300 and score < 1.0 and mx["e"] < 29000:
            nxt = next((r for r in ev if r["ply"] > mx["ply"] and r["e"] < 100), None)
            add("squandered_win", mx, max_eval=mx["e"], first_below_100=None if nxt is None else nxt["ply"], result=res)
        if score == 0.0:
            for r in ev:
                if r["ply"] >= 20 and r["e"] >= -50:
                    j = next((q for q in ev if q["ply"] > r["ply"] and q["e"] <= -150), None)
                    if j and not any(q["e"] > -150 for q in ev if q["ply"] > j["ply"] and False):
                        last_ok = max((q for q in ev if q["ply"] < j["ply"] and q["e"] >= -50), key=lambda q: q["ply"], default=None)
                        if last_ok: add("squandered_draw", last_ok, eval_ok=last_ok["e"], first_bad_ply=j["ply"], result=res)
                        break
        for i in range(len(ev) - 1):
            for k in range(2, 7):
                if i + k >= len(ev): break
                if ev[i]["e"] - ev[i + k]["e"] >= 300 and abs(ev[i]["e"]) < 29000:
                    steps = [ev[j]["e"] - ev[j + 1]["e"] for j in range(i, i + k)]
                    if max(steps) < 150:
                        add("creeping", ev[i], eval_start=ev[i]["e"], eval_end=ev[i + k]["e"], own_moves=k, to_ply=ev[i + k]["ply"]); break
            else: continue
            break
        for i, r in enumerate(ev):
            if MATE - 100 < r["e"] <= MATE:  # mate for us found by the note (white-view +30000 flag is lost: use own perspective)
                later = [q for q in ev if q["ply"] > r["ply"]]
                delivered = out["result"] in (("1-0",) if me_w else ("0-1",)) and out["term"] == "Normal" and len(nodes) <= r["ply"] + 40
                if not delivered: add("missed_mate", r, e=r["e"], delivered=False)
                break
        for a, b in zip(ev, ev[1:]):
            if b["e"] <= -(MATE - 100) and a["e"] > -1000: add("mated_by", a, eval_before=a["e"], eval_next=b["e"]); break
    if score == 0.5 and ev:
        last = ev[-1]; pk = max((r["e"] for r in ev[-8:]), default=0)
        if pk >= 200: add("draw_throw", last, peak_recent=pk, how=nodes[-1].board().is_stalemate() and "stalemate" or ("repetition/rule" if True else ""))
    ex = tb_exempt()
    kept = []
    for e in out["events"]:
        if (e.get("fen_before") and (" ".join(e["fen_before"].split()[:4]) in {" ".join(f.split()[:4]) for f, _ in ex})
                and any(e["uci"] == u and " ".join(e["fen_before"].split()[:4]) == " ".join(f.split()[:4]) for f, u in ex)):
            out.setdefault("tb_exempt", []).append({"ply": e["ply"], "move": e["move"], "kind": e["kind"]}); continue
        kept.append(e)
    out["events"] = kept
    out["last_own_eval"] = None if not ev else ev[-1]["e"]
    return out


def main():
    d, outp = sys.argv[1], sys.argv[2]; since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else "0000.00.00"
    games = []
    for f in sorted(Path(d).glob("*.pgn")):
        with open(f, encoding="utf-8", errors="replace") as fh: g = chess.pgn.read_game(fh)
        if not g or g.headers.get("UTCDate", "9") < since: continue
        a = audit_game(g)
        if a: games.append(a)
    builds = defaultdict(lambda: Counter())
    for g in games:
        key = f"{g['src'] or 'old'}/{g['net'] or 'old'}"; b = builds[key]
        b["games"] += 1; b["own_moves"] += g["own_moves"]; b["score"] += g["score"]
        for e in g["events"]: b[e["kind"]] += 1
    rates = {k: {**dict(v), **{f"{kind}_per_1000": round(1000 * v[kind] / max(1, v["own_moves"]), 2) for kind in ("eval_loss", "hung_piece", "creeping", "missed_mate", "squandered_win", "squandered_draw", "mated_by", "draw_throw")}} for k, v in builds.items()}
    th = Counter(t for g in games for e in g["events"] if e["kind"] == "eval_loss" for t in e["themes"])
    Path(outp).write_text(json.dumps({"games": len(games), "by_build": rates, "eval_loss_themes": dict(th), "detail": games}, indent=1), encoding="utf-8")
    print(json.dumps({"games": len(games), "eval_loss_themes": dict(th), "by_build": rates}, indent=1)[:3500])


if __name__ == "__main__":
    main()
