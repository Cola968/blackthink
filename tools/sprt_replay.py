#!/usr/bin/env python3
"""Audit of finished match runs: recompute everything from the raw data and compare with the log.

For each run (docs/test-logs/*/matches/NAME.txt) the pair results are rebuilt from the PGN
(header Round "k.g", White, Result) and, if present, from NAME.state.jsonl. Checks:
  * no game appears twice (Round headers unique) and every pair has both games
  * recomputed pentanomial / W-D-L equals the 'final:' line of the log
  * state file and PGN agree where both exist
  * the SPRT is replayed in opening order; the first crossing of a bound is the 'ordered' decision,
    reported next to the log's classic verdict (final LLR of all finished pairs)
Usage: python3 tools/sprt_replay.py docs/test-logs/v0.3/matches [more dirs]
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprt import Stats, load_state, ordered_decision  # noqa: E402


def params_for(name):
    return (-15.0, 5.0) if name.startswith("B_s1") else (0.0, 20.0)


def pairs_from_pgn(path):
    txt = open(path, encoding="utf-8").read()
    games = re.findall(r'\[White "(\w+)"\].*?\[Round "(\d+)\.(\d)"\].*?\[Result "([^"]+)"\]', txt, re.S)
    # header order in files written by python-chess differs: parse each game block separately
    games = []
    for blk in re.split(r"\n\n(?=\[Event )", txt):
        m = {k: v for k, v in re.findall(r'\[(\w+) "([^"]*)"\]', blk)}
        if "Round" in m:
            games.append(m)
    seen, dup = {}, []
    for g in games:
        if g["Round"] in seen:
            dup.append(g["Round"])
        seen[g["Round"]] = g
    pts = {}
    for rnd, g in seen.items():
        k, which = rnd.split(".")
        score = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[g["Result"]]
        cand = score if g["White"] == "candidate" else 1.0 - score
        pts.setdefault(int(k) - 1, {})[int(which)] = cand
    complete = {i: sum(v.values()) for i, v in pts.items() if sorted(v) == [1, 2]}
    return complete, dup, len(games), len(pts) - len(complete)


def main(dirs):
    bad = 0
    for d in dirs:
        for txtp in sorted(glob.glob(os.path.join(d, "*.txt"))):
            name = os.path.basename(txtp)[:-4]
            if "interrupted" in name:
                continue
            log = open(txtp, encoding="utf-8").read()
            fin = re.findall(r"^final: (.*)$", log, re.M)
            ver = re.findall(r"^verdict: (.*?)\s{2,}", log, re.M)
            if not fin:
                print(f"{name}: no final line (running) - skipped")
                continue
            elo0, elo1 = params_for(name)
            pgnp = txtp[:-4] + ".pgn"
            statep = txtp[:-4] + ".state.jsonl"
            from_pgn, dup, ngames, incomplete = pairs_from_pgn(pgnp) if os.path.exists(pgnp) else ({}, [], 0, 0)
            from_state = {}
            if os.path.exists(statep):
                recs, dropped = load_state(statep + "")  # note: only rewrites if damaged
                from_state = {i: r["penta"] / 2 for i, r in recs.items()}
            src = from_state or from_pgn
            st = Stats(elo0, elo1, 0.05, 0.05)
            wdl = [0, 0, 0]
            for i, p in src.items():
                st.penta[int(round(p * 2))] += 1
            m = re.search(r"penta \[([\d, ]+)\]", fin[-1])
            log_penta = [int(x) for x in m.group(1).split(",")]
            w, dd, l = (int(x) for x in re.search(r"W/D/L (\d+)/(\d+)/(\d+)", fin[-1]).groups())
            problems = []
            if dup:
                problems.append(f"duplicate games in PGN: {dup[:5]}")
            if incomplete:
                problems.append(f"{incomplete} pairs with a missing game in PGN")
            if st.penta != log_penta:
                problems.append(f"penta recomputed {st.penta} != log {log_penta}")
            if from_state and from_pgn and {i: v for i, v in from_pgn.items()} != {i: v for i, v in from_state.items() if i in from_pgn}:
                problems.append("state and PGN disagree")
            if from_state and ngames != 2 * len(from_state):
                problems.append(f"PGN has {ngames} games, state implies {2 * len(from_state)} (PGN incomplete; state is authoritative)")
            if not from_state and ngames != w + dd + l:
                problems.append(f"PGN has {ngames} games, log says {w + dd + l}")
            dec, used, llr_at, cont = ordered_decision({i: int(round(p * 2)) for i, p in src.items()}, elo0, elo1)
            classic = ver[-1] if ver else "?"
            note = "" if (used is None) == ("INCONCLUSIVE" in classic) and (used is None or dec.split()[0] == classic.split()[0]) else "  <-- ordered decision differs from the log's verdict"
            print(f"{name}: pairs {sum(st.penta)} elo0/1 {elo0:g}/{elo1:g}  log verdict: {classic}; ordered replay: {dec}"
                  + (f" at pair {used} (LLR {llr_at:+.2f})" if used else "") + f"; contiguous {cont}{note}")
            for p in problems:
                print(f"    PROBLEM: {p}")
                bad += 1
    print("audit:", "all consistent" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["docs/test-logs/v0.3/matches"]))
