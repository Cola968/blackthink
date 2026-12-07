#!/usr/bin/env python3
"""Paired-opening match with a sequential probability ratio test (SPRT).

Each opening from the opening file is played twice with colours reversed (a "pair").
Games run concurrently; every move is validated by python-chess and the harness keeps its
own clocks (time forfeits are counted, not hidden).

Statistics (normal approximation on pair scores, as used by common engine-testing tools):
  * score / Elo with a 95 % confidence interval from the pentanomial pair distribution
  * GSPRT log-likelihood ratio for H0: elo = elo0 vs H1: elo = elo1 (logistic Elo),
    alpha = beta = 0.05 by default -> stops when LLR leaves [-2.94, 2.94]
A run that hits --max-pairs without crossing a bound is reported as INCONCLUSIVE.
"""
import argparse
import concurrent.futures as cf
import json
import math
import os
import sys
import threading
import time

import chess
import chess.engine
import chess.pgn


def parse_opts(items):
    opts = {}
    for it in items or []:
        k, v = it.split("=", 1)
        if v.lower() in ("true", "false"):
            opts[k] = v.lower() == "true"
        else:
            opts[k] = int(v) if v.lstrip("-").isdigit() else v
    return opts


def expected_score(elo):
    return 1.0 / (1.0 + 10.0 ** (-elo / 400.0))


def elo_from_score(s):
    s = min(max(s, 1e-6), 1 - 1e-6)
    return -400.0 * math.log10(1.0 / s - 1.0)


class Stats:
    def __init__(self, elo0, elo1, alpha, beta):
        self.penta = [0] * 5          # pair scores 0, .5, 1, 1.5, 2 (candidate's points)
        self.wdl = [0, 0, 0]          # candidate wins / draws / losses
        self.forfeits = {"candidate": 0, "baseline": 0}
        self.elo0, self.elo1 = elo0, elo1
        self.lower = math.log(beta / (1 - alpha))
        self.upper = math.log((1 - beta) / alpha)
        self.lock = threading.Lock()

    def pairs(self):
        return sum(self.penta)

    def mean_var(self):
        n = self.pairs()
        if n == 0:
            return 0.5, 0.0
        mu = sum(i * 0.25 * c for i, c in enumerate(self.penta)) / n
        var = sum(c * (i * 0.25 - mu) ** 2 for i, c in enumerate(self.penta)) / n
        return mu, var

    def llr(self):
        n = self.pairs()
        mu, var = self.mean_var()
        if n < 2 or var <= 0:
            return 0.0
        s0, s1 = expected_score(self.elo0), expected_score(self.elo1)
        return n * (s1 - s0) * (2 * mu - s0 - s1) / (2 * var)

    def elo_ci(self):
        n = self.pairs()
        mu, var = self.mean_var()
        if n < 2:
            return elo_from_score(mu), float("nan"), float("nan")
        se = math.sqrt(var / n)
        return elo_from_score(mu), elo_from_score(mu - 1.96 * se), elo_from_score(mu + 1.96 * se)

    def line(self):
        e, lo, hi = self.elo_ci()
        w, d, l = self.wdl
        return (f"pairs {self.pairs():4d} games {w + d + l:4d}  W/D/L {w}/{d}/{l}  penta {self.penta}  "
                f"Elo {e:+.1f} [{lo:+.1f}, {hi:+.1f}]  LLR {self.llr():+.2f} ({self.lower:.2f}, {self.upper:.2f})  "
                f"forfeits c/b {self.forfeits['candidate']}/{self.forfeits['baseline']}")


def play(engines, cand_white, opening, base, inc):
    """engines: dict 'candidate'/'baseline' -> SimpleEngine. Returns (board, result, reason)."""
    board = chess.Board()
    for mv in opening.split():
        board.push_uci(mv)
    by_colour = {chess.WHITE: "candidate" if cand_white else "baseline",
                 chess.BLACK: "baseline" if cand_white else "candidate"}
    clock = {chess.WHITE: base, chess.BLACK: base}
    game_id = object()  # new object -> python-chess sends ucinewgame
    while True:
        outcome = board.outcome(claim_draw=True)
        if outcome:
            return board, outcome.result(), outcome.termination.name.lower(), None
        side = board.turn
        who = by_colour[side]
        limit = chess.engine.Limit(white_clock=clock[chess.WHITE], black_clock=clock[chess.BLACK],
                                   white_inc=inc, black_inc=inc)
        t0 = time.monotonic()
        res = engines[who].play(board, limit, game=game_id)
        clock[side] -= time.monotonic() - t0
        if clock[side] < 0:
            return board, ("0-1" if side == chess.WHITE else "1-0"), "time_forfeit", who
        clock[side] += inc
        if res.move is None or res.move not in board.legal_moves:
            raise RuntimeError(f"{who} played illegal/missing move {res.move} in {board.fen()}")
        board.push(res.move)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--cand-opt", action="append")
    ap.add_argument("--base-opt", action="append")
    ap.add_argument("--openings", default="tools/openings/balanced_8ply.txt")
    ap.add_argument("--tc", default="3+0.03")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--max-pairs", type=int, default=400)
    ap.add_argument("--elo0", type=float, default=0.0)
    ap.add_argument("--elo1", type=float, default=20.0)
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--beta", type=float, default=0.05)
    ap.add_argument("--no-sprt-stop", action="store_true", help="play all pairs even after a bound is crossed")
    ap.add_argument("--pgn")
    ap.add_argument("--state", help="JSONL file with one line per finished pair; a restarted run resumes from it "
                                    "(game play and statistics are unchanged)")
    a = ap.parse_args()

    base, inc = (float(x) for x in a.tc.split("+"))
    openings = [l.strip() for l in open(a.openings) if l.strip() and not l.startswith("#")]
    stats = Stats(a.elo0, a.elo1, a.alpha, a.beta)
    pgn_lock = threading.Lock()
    done_idx = set()
    if a.state and os.path.exists(a.state):
        for line in open(a.state):
            r = json.loads(line)
            done_idx.add(r["idx"])
            stats.penta[r["penta"]] += 1
            for p in r["game_points"]:
                stats.wdl[0 if p == 1 else 1 if p == 0.5 else 2] += 1
            for who in r["forfeits"]:
                stats.forfeits[who] += 1
        print(f"resumed {len(done_idx)} finished pairs from {a.state}", flush=True)
    pgn_out = open(a.pgn, "a" if done_idx else "w") if a.pgn else None
    stop = threading.Event()
    local = threading.local()
    all_engines = []

    def engines_for_thread():
        if not hasattr(local, "eng"):
            c = chess.engine.SimpleEngine.popen_uci(a.candidate)
            b = chess.engine.SimpleEngine.popen_uci(a.baseline)
            c.configure(parse_opts(a.cand_opt))
            b.configure(parse_opts(a.base_opt))
            local.eng = {"candidate": c, "baseline": b}
            with pgn_lock:
                all_engines.extend([c, b])
        return local.eng

    def run_pair(idx):
        if stop.is_set() or idx in done_idx:
            return
        opening = openings[idx % len(openings)]
        eng = engines_for_thread()
        pts = 0.0
        game_points, forfeits = [], []
        for cand_white in (True, False):
            board, result, reason, forfeiter = play(eng, cand_white, opening, base, inc)
            score = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[result]
            cand_pts = score if cand_white else 1.0 - score
            pts += cand_pts
            game_points.append(cand_pts)
            if forfeiter:
                forfeits.append(forfeiter)
            with stats.lock:
                stats.wdl[0 if cand_pts == 1 else 1 if cand_pts == 0.5 else 2] += 1
                if forfeiter:
                    stats.forfeits[forfeiter] += 1
            if pgn_out:
                g = chess.pgn.Game.from_board(board)
                g.headers.update({"Event": "Blackthink SPRT", "Round": f"{idx + 1}.{1 if cand_white else 2}",
                                  "White": "candidate" if cand_white else "baseline",
                                  "Black": "baseline" if cand_white else "candidate",
                                  "Result": result, "Termination": reason, "TimeControl": a.tc})
                with pgn_lock:
                    print(g, file=pgn_out, end="\n\n")
        with stats.lock:
            stats.penta[int(round(pts * 2))] += 1
            if a.state:
                with open(a.state, "a") as f:
                    f.write(json.dumps({"idx": idx, "penta": int(round(pts * 2)), "game_points": game_points,
                                        "forfeits": forfeits}) + "\n")
            n = stats.pairs()
            if n % 20 == 0:
                print(stats.line(), flush=True)
            llr = stats.llr()
            if not a.no_sprt_stop and n >= 10 and (llr <= stats.lower or llr >= stats.upper):
                stop.set()

    print(f"candidate {a.candidate} {a.cand_opt or ''}\nbaseline  {a.baseline} {a.base_opt or ''}")
    print(f"tc {a.tc}, concurrency {a.concurrency}, openings {a.openings} ({len(openings)}), max pairs {a.max_pairs}, "
          f"SPRT elo0={a.elo0} elo1={a.elo1} alpha={a.alpha} beta={a.beta}", flush=True)
    if done_idx and not a.no_sprt_stop and stats.pairs() >= 10 and not (stats.lower < stats.llr() < stats.upper):
        stop.set()  # the resumed state already crossed a bound
    t0 = time.time()
    try:
        with cf.ThreadPoolExecutor(a.concurrency) as ex:
            futs = [ex.submit(run_pair, i) for i in range(a.max_pairs)]
            for f in cf.as_completed(futs):
                f.result()  # re-raise errors (illegal move, crash)
    finally:
        for e in all_engines:
            try:
                e.quit()
            except Exception:
                pass
        if pgn_out:
            pgn_out.close()
    llr = stats.llr()
    verdict = "H1 accepted (PASS)" if llr >= stats.upper else "H0 accepted (FAIL)" if llr <= stats.lower else "INCONCLUSIVE"
    print("final: " + stats.line())
    print(f"verdict: {verdict}   wall time {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
