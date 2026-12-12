# N5 Windows offline candidate, 2026-12-12

Base 734d8d9 (bucketed q43b with evaluator cache reset and Lazy SMP).
The rejected per-clock q43 variant is excluded. Defaults enable SEEPrune,
HistGravity and Futility. Deferred search switches are compile-time zero.
OwnBook is disabled. The inherited UCI name is Blackthink 0.4, so identify
the candidate by SHA-256.

- N5 binary 694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e
- BT-A2 H256 wdl15 62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19
- N4b binary 3140311fe04f69dc06d307ea93eaf0735984a55d3817d84a36e63a15a3c6bf73
- B1 fallback 0f7ad3eade462c1653f29bdbb3442bb36fdb9da8e8f82446bbc65d668702de2f

The QAT export records a maximum grid error of 1.00013 cp on 100000 positions
(limit 1.1), zero integer mismatches on 1000 held-out positions and PTQ mean
error 6.47168 cp (5 cp limit applies only without QAT). The file hash matches.
The Windows build script uses llvm-mingw 20261202, static linking, znver3,
AVX2 and LTO, with an instrumented depth-9 NNUE bench for PGO. The candidate
reported hidden 256 and readyok. Only Windows CRT and kernel imports were seen.

## Protocol registered before play

Use the pinned shared SPRT runner with the confirmation openings, one game
at a time, both colours, 128 MiB per engine, 3+0.03, H0 0 vs H1 +20 Elo,
alpha and beta 0.05, 30 to 400 pairs per comparison. Each comparison is
independent. Record the ordered decision and final totals separately.
A compares 1T with N4b. B compares 2T and 4T with N5 1T and then N4b.
The fixed-node regression wrapper adds the two specified avoid moves at
1.5M and 5M nodes to the shared quick blunder suite. It is new for this branch.
The Windows driver polls known competing jobs before each stage. Review
background load and forfeits before accepting any result. Logs and PGNs
are local under build/n5. No strength result or deployment is claimed.
