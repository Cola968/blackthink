# Integration smoke test (not an Elo measurement)

Local scratch Linux x86-64, GCC 14.2.0, flags `-O2 -std=c++20 -pthread`,
Python 3.12, python-chess 1.11.2. Baseline source from V0.3 snapshot
`b40fef7d69e48326e754b4994705729871dca4f6`; only the LMR divisor
2.25 → 2.35 was changed in a private scratch candidate. No change
was applied to the development engine.

The runner compiled the candidate, executed a fixed-depth bench, and
played two independent one-pair matches. No time forfeits occurred.
All four PGNs were replayed and every move checked independently
with python-chess.

| Phase | TC | W/D/L candidate | Games | Outcome |
|---|---|---|---:|---|
| Screen | 0.6+0.05 | 1/0/1 | 2 | Inconclusive |
| Confirmation | 1+0.05 | 0/1/1 | 2 | Inconclusive |

The one-pair confidence intervals are undefined. The smoke-mode
champion marker retained the identical initial baseline SHA-256
`ab4f230b332027c66100ff1405b1625f8fe7fad0be0d48711f7984b73d820014`
and set `release_approved: false`. The candidate SHA-256 was
`2a3d4d79b0320f30a447a5a88e74578ad2d6a9f4ea240343187b004d108683ef`.
The proposal generator independently produced the same edited
`search.cpp`. Eight unit tests passed. Raw games:
[screen.pgn](screen.pgn), [confirm.pgn](confirm.pgn).

This verifies pipeline plumbing, not a strength gain, complete C++ regression
coverage, sanitizer compatibility, or neural training. No GPU was used.

A second integration run with the same already compiled candidate, the
frozen match-runner copy and identical smoke settings completed another
four legal games without forfeits (screen 2/0/0, confirmation 1/1/0).
It again retained the baseline. These tiny, fluctuating samples are
not rating estimates; the controller suppresses smoke-mode Elo numbers
in published experiment events. Raw games:
[retest-screen.pgn](retest-screen.pgn), [retest-confirm.pgn](retest-confirm.pgn).
