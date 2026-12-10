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

Restart safety (--state): every finished pair is appended as ONE json line (pair result and both
games as PGN text) with fsync. A truncated last line (kill during write) is dropped on resume,
duplicate pair indices are ignored, and the PGN file is regenerated from the state records, so a
restart can neither lose nor double-count games. Pairs that were in flight are replayed from scratch.

Decision rule (SeqTest): pairs are fed to the SPRT in opening order 0,1,2,... (a pair only after all lower
indices) and the FIRST crossing of a bound decides and is latched. Pairs that were still in flight when the
bound was crossed are recorded (the 'final:' line includes them) but cannot change the decision. Older versions
took the verdict from the LLR of *all* finished pairs at the end, so in-flight pairs could move it back inside
the bounds (INCONCLUSIVE although a bound had been crossed) and the stop check depended on completion order.
The old value is still printed as 'classic-verdict:' for information.
"""
import argparse
import concurrent.futures as cf
import fcntl
import hashlib
import json
import math
import os
import subprocess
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


def load_state(path):
    """Read the JSONL state. Returns (records_by_idx, dropped_lines). A truncated or invalid line is
    dropped, duplicate pair indices keep the first record. The file is rewritten if lines were dropped."""
    recs, dropped, keep = {}, 0, []
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
        for line in lines:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                assert isinstance(r["idx"], int) and r["penta"] in range(5) and len(r["game_points"]) == 2
            except Exception:
                dropped += 1
                continue
            if r["idx"] in recs:
                dropped += 1
                continue
            recs[r["idx"]] = r
            keep.append(line if line.endswith("\n") else line + "\n")
        if dropped:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.writelines(keep)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
    return recs, dropped


def append_record(path, rec):
    """Append one record as a single write + fsync."""
    data = (json.dumps(rec) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)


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

    def line(self, with_wdl=True):
        e, lo, hi = self.elo_ci()
        w, d, l = self.wdl
        games = f"games {w + d + l:4d}  W/D/L {w}/{d}/{l}  " if with_wdl else f"games {2 * self.pairs():4d}  "
        return (f"pairs {self.pairs():4d} {games}penta {self.penta}  "
                f"Elo {e:+.1f} [{lo:+.1f}, {hi:+.1f}]  LLR {self.llr():+.2f} ({self.lower:.2f}, {self.upper:.2f})  "
                f"forfeits c/b {self.forfeits['candidate']}/{self.forfeits['baseline']}")


class SeqTest:
    """The sequential decision of the SPRT, evaluated on pairs in opening order 0,1,2,...

    Pairs may finish in any order (concurrent games); a pair is fed to the test only when all lower
    indices have been fed. The first time the LLR leaves (lower, upper) after at least `min_pairs` pairs the
    decision is *latched*: later pairs (in flight when the bound was crossed) never change it. The decision
    therefore depends only on the pair results themselves, not on game durations or on restarts.
    """

    def __init__(self, elo0, elo1, alpha=0.05, beta=0.05, min_pairs=10):
        self.stats = Stats(elo0, elo1, alpha, beta)
        self.min_pairs = min_pairs
        self.pending = {}
        self.next = 0
        self.decision = None   # "H1 accepted (PASS)" / "H0 accepted (FAIL)" once latched
        self.pairs_used = None
        self.llr_at = None
        self.snapshot = None   # stats.line() at the moment of the decision

    def add(self, idx, penta):
        """Feed one finished pair; returns the latched decision or None."""
        if idx < self.next or idx in self.pending:
            raise ValueError(f"pair {idx} fed twice")
        self.pending[idx] = penta
        while self.next in self.pending:
            self.stats.penta[self.pending.pop(self.next)] += 1
            self.next += 1
            if self.decision is None and self.next >= self.min_pairs:
                l = self.stats.llr()
                if l >= self.stats.upper:
                    self._latch("H1 accepted (PASS)", l)
                elif l <= self.stats.lower:
                    self._latch("H0 accepted (FAIL)", l)
        return self.decision

    def _latch(self, decision, llr):
        self.decision, self.pairs_used, self.llr_at, self.snapshot = decision, self.next, llr, self.stats.line(with_wdl=False)

    def verdict(self):
        return self.decision or "INCONCLUSIVE"


def ordered_decision(penta_by_idx, elo0, elo1, alpha=0.05, beta=0.05, min_pairs=10):
    """Replay finished pairs in opening order (contiguous prefix only).
    Returns (decision, pairs_used, llr_at_decision, contiguous_pairs)."""
    t = SeqTest(elo0, elo1, alpha, beta, min_pairs=min_pairs)
    for idx in sorted(penta_by_idx):
        t.add(idx, penta_by_idx[idx])  # pairs after a gap stay pending: only the contiguous prefix counts
    return t.verdict(), t.pairs_used, t.llr_at, t.next


def play(engines, cand_white, opening, base, inc, nodes=None):
    """engines: dict 'candidate'/'baseline' -> SimpleEngine. Returns (board, result, reason)."""
    board = chess.Board()
    for mv in opening.split():
        board.push_uci(mv)
    by_colour = {chess.WHITE: "candidate" if cand_white else "baseline",
                 chess.BLACK: "baseline" if cand_white else "candidate"}
    clock = {chess.WHITE: base, chess.BLACK: base}
    game_id = object()  # new object -> python-chess sends ucinewgame
    while True:
        outcome = board.outcome(claim_draw=False)  # no draw claims: games end by rule only (5-fold, 75-move, mate, material)
        if outcome:
            return board, outcome.result(), outcome.termination.name.lower(), None
        side = board.turn
        who = by_colour[side]
        limit = (chess.engine.Limit(nodes=nodes) if nodes is not None else
                 chess.engine.Limit(white_clock=clock[chess.WHITE], black_clock=clock[chess.BLACK],
                                    white_inc=inc, black_inc=inc))
        t0 = time.monotonic()
        res = engines[who].play(board, limit, game=game_id)
        if nodes is None:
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
    budget = ap.add_mutually_exclusive_group()
    budget.add_argument("--tc", default=None)
    budget.add_argument("--nodes", type=int, help="fixed search-node limit per move for both engines; no chess clocks")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--max-pairs", type=int, default=400)
    ap.add_argument("--elo0", type=float, default=0.0)
    ap.add_argument("--elo1", type=float, default=20.0)
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--beta", type=float, default=0.05)
    ap.add_argument("--min-pairs", type=int, default=30,
                    help="no SPRT decision before this many pairs (the normal approximation is unreliable for tiny "
                         "samples; runs made before 2026-12-07 used 10)")
    ap.add_argument("--no-sprt-stop", action="store_true", help="play all pairs even after a bound is crossed")
    ap.add_argument("--pgn")
    ap.add_argument("--state", help="JSONL file with one line per finished pair; a restarted run resumes from it "
                                    "(game play and statistics are unchanged)")
    ap.add_argument("--checkpoint-every", type=int, default=0,
                    help="every N finished pairs write <state>.ckpt.json (compact, atomic) and start --checkpoint-cmd")
    ap.add_argument("--checkpoint-cmd", help="executable called as CMD <ckpt.json> <state.jsonl> (detached, one at a time)")
    a = ap.parse_args()

    if a.nodes is not None and a.nodes <= 0:
        ap.error("--nodes must be positive")
    a.tc = a.tc or "3+0.03"
    base, inc = (float(x) for x in a.tc.split("+"))
    openings = [l.strip() for l in open(a.openings) if l.strip() and not l.startswith("#")]
    stats = Stats(a.elo0, a.elo1, a.alpha, a.beta)
    cfg = {}
    if a.state:
        # one runner per state file: the kernel drops the lock when the process dies, so a recycled VM never blocks a restart
        lock_fd = os.open(a.state + ".lock", os.O_WRONLY | os.O_CREAT, 0o644)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            ap.error(f"another runner already holds {a.state}.lock; refusing to start a second one")
        os.ftruncate(lock_fd, 0)
        os.write(lock_fd, f"{os.getpid()}\n".encode())
        sha = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
        cfg = {"candidate_sha256": sha(a.candidate), "baseline_sha256": sha(a.baseline), "cand_opt": str(a.cand_opt),
               "base_opt": str(a.base_opt), "tc": a.tc, "nodes": a.nodes, "openings_sha256": sha(a.openings),
               "elo0": a.elo0, "elo1": a.elo1}
        for role, opts in (("cand", a.cand_opt), ("base", a.base_opt)):  # nets are part of the configuration
            for o in ([opts] if isinstance(opts, str) else (opts or [])):
                if o.startswith("EvalFile=") and os.path.exists(o[9:]):
                    cfg[role + "_net_sha256"] = sha(o[9:])
        cfg_path = a.state + ".cfg.json"
        if os.path.exists(cfg_path):
            old = json.load(open(cfg_path))
            diff = [k for k in cfg if k in old and old[k] != cfg[k]]
            if diff:
                ap.error(f"state was started with a different configuration ({', '.join(diff)}); use a new --state file")
            if any(k not in old for k in cfg):  # older sidecar without e.g. the net hash: extend, never overwrite values
                with open(cfg_path, "w") as f:
                    json.dump({**cfg, **old}, f)
        else:
            with open(cfg_path, "w") as f:
                json.dump(cfg, f)
                f.flush()
                os.fsync(f.fileno())
    pgn_lock = threading.Lock()
    done_idx = set()
    records = {}
    legacy_pgn = False
    if a.state:
        records, dropped = load_state(a.state)
        if any(r.get("nodes") != a.nodes for r in records.values()):
            ap.error("state belongs to a different node/time mode; use a separate --state file")
        for idx, r in sorted(records.items()):
            done_idx.add(idx)
            stats.penta[r["penta"]] += 1
            for p in r["game_points"]:
                stats.wdl[0 if p == 1 else 1 if p == 0.5 else 2] += 1
            for who in r["forfeits"]:
                stats.forfeits[who] += 1
        if done_idx:
            print(f"resumed {len(done_idx)} finished pairs from {a.state}"
                  + (f" (dropped {dropped} truncated/duplicate state lines)" if dropped else ""), flush=True)
        legacy_pgn = any("pgn" not in r for r in records.values())
        if legacy_pgn and a.pgn and os.path.exists(a.pgn) and not os.path.exists(a.pgn + ".legacy-partial"):
            os.replace(a.pgn, a.pgn + ".legacy-partial")  # games of old-format records: kept, but incomplete
    seq = SeqTest(a.elo0, a.elo1, a.alpha, a.beta, min_pairs=a.min_pairs)
    for idx in sorted(records):
        seq.add(idx, records[idx]["penta"])
    pgn_out = open(a.pgn, "a" if (done_idx and not a.state) else "w") if a.pgn and not a.state else None

    def write_pgn_from_state():
        if not (a.state and a.pgn):
            return
        tmp = a.pgn + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for idx in sorted(records):
                for g in records[idx].get("pgn", []):
                    f.write(g + "\n\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, a.pgn)

    write_pgn_from_state()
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

    hook = {"proc": None}

    def write_checkpoint():
        """Compact atomic checkpoint of the last complete pair state; then sync it off the VM (non-blocking)."""
        ck = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "pairs": stats.pairs(), "wdl": stats.wdl,
              "penta": stats.penta, "llr": round(stats.llr(), 4), "bounds": [stats.lower, stats.upper],
              "contiguous_pairs": seq.next, "next_opening_idx": seq.next % len(openings),
              "state_lines": len(records), "config": cfg}
        path = a.state + ".ckpt.json"
        with open(path + ".tmp", "w") as f:
            json.dump(ck, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(path + ".tmp", path)
        if a.checkpoint_cmd and (hook["proc"] is None or hook["proc"].poll() is not None):
            hook["proc"] = subprocess.Popen([a.checkpoint_cmd, path, a.state], start_new_session=True,
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def run_pair(idx):
        if stop.is_set() or idx in done_idx:
            return
        opening = openings[idx % len(openings)]
        eng = engines_for_thread()
        pts = 0.0
        game_points, forfeits, pgns = [], [], []
        for cand_white in (True, False):
            board, result, reason, forfeiter = play(eng, cand_white, opening, base, inc, nodes=a.nodes)
            score = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[result]
            cand_pts = score if cand_white else 1.0 - score
            pts += cand_pts
            game_points.append(cand_pts)
            if forfeiter:
                forfeits.append(forfeiter)
            g = chess.pgn.Game.from_board(board)
            g.headers.update({"Event": "Blackthink SPRT", "Round": f"{idx + 1}.{1 if cand_white else 2}",
                              "White": "candidate" if cand_white else "baseline",
                              "Black": "baseline" if cand_white else "candidate",
                              "Result": result, "Termination": reason, "TimeControl": "-" if a.nodes is not None else a.tc})
            if a.nodes is not None:
                g.headers["NodeLimit"] = str(a.nodes)
            pgns.append(str(g))
        rec = {"idx": idx, "penta": int(round(pts * 2)), "game_points": game_points, "forfeits": forfeits,
               "pgn": pgns}
        if a.nodes is not None:
            rec["nodes"] = a.nodes
        with stats.lock:  # one atomic update per finished pair
            for cp in game_points:
                stats.wdl[0 if cp == 1 else 1 if cp == 0.5 else 2] += 1
            for who in forfeits:
                stats.forfeits[who] += 1
            stats.penta[rec["penta"]] += 1
            records[idx] = rec
            if a.state:
                append_record(a.state, rec)
            elif pgn_out:
                for g in pgns:
                    print(g, file=pgn_out, end="\n\n")
                pgn_out.flush()
            n = stats.pairs()
            if a.state and a.checkpoint_every and n % a.checkpoint_every == 0:
                write_checkpoint()
            if n % 20 == 0:
                print(stats.line(), flush=True)
            if seq.add(idx, rec["penta"]) and not a.no_sprt_stop:
                stop.set()  # no new pairs; pairs already in flight finish but cannot change the decision

    print(f"candidate {a.candidate} {a.cand_opt or ''}\nbaseline  {a.baseline} {a.base_opt or ''}")
    mode = f"nodes {a.nodes} per move (no chess clocks)" if a.nodes is not None else f"tc {a.tc}"
    print(f"{mode}, concurrency {a.concurrency}, openings {a.openings} ({len(openings)}), max pairs {a.max_pairs}, "
          f"SPRT elo0={a.elo0} elo1={a.elo1} alpha={a.alpha} beta={a.beta} min_pairs={a.min_pairs}", flush=True)
    if seq.decision and not a.no_sprt_stop:
        stop.set()  # the resumed state already decided the test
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
        write_pgn_from_state()
    llr = stats.llr()
    classic = "H1 accepted (PASS)" if llr >= stats.upper else "H0 accepted (FAIL)" if llr <= stats.lower else "INCONCLUSIVE"
    print("final: " + stats.line())
    if seq.snapshot:
        print("decision-point: " + seq.snapshot)
    print(f"ordered-replay: {seq.verdict()}" + (f" at pair {seq.pairs_used} (LLR {seq.llr_at:+.2f})" if seq.pairs_used else "")
          + f"; contiguous pairs {seq.next}, finished pairs {len(records)}")
    print(f"classic-verdict: {classic} (LLR of all finished pairs; informational, not the decision)")
    print(f"verdict: {seq.verdict()}   wall time {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

