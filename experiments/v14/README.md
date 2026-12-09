# Blackthink V14 experiments — 2026-12-09
Separate Linux experiment only; not a new release. No changes to main, N3, Lichess or the Windows machine.
Exact V11 source snapshot in baseline/src. SHA256SUMS-baseline.txt identifies it. The V11 source is the 02c2c0fe5803cfbd639863331df35bb05d8fb265 base plus the V3, Lazy SMP, SMP prefetch/diversity, and atomic TT/voting patch chain from the previous V11 package. All options off by default. Do not silently substitute the older single-threaded Windows production binary.
The patch files and summary are on codex/v14-search-experiments in experiments/v14. Apply to V11 only after checking source hashes and git apply --check. Keep search-options separate from the speed patch combination.

## New changes
- search-options.patch: experimental independent UCI options BadCaptureOrder, QSDelta, NullEval, default zero. No adoption on the initial pilot.
- see-ray-mask.patch: precomputed reverse pawn, knight, king and slider masks, first occupied square per ray. Same SEE values across 158,164 positions and 3,229,805 threshold evaluations (both digests 11475444052326111084). Whole-search benchmark same 974,538 nodes at depth 9.
- deferred-legal-check.patch: avoid redundant has_legal_move() on paths where the full move list is generated; preserve terminal priority before TT, reverse futility and rule50 returns. Same node count and search outputs.
- Speed candidate: apply both speed patches. Depth 9 12 interleaved repetitions median 1,743,359 -> 1,974,765.5 NPS (+13.27%); distinct depth 10, 12 repetitions 1,703,804 -> 1,877,550.5 NPS (+10.20%). Exact full bench outputs excluding time/NPS in each series. Paired median bootstrap approximate CI: depth 9 +2.69..+14.93%, depth 10 +7.69..+14.88%. Xeon 8573C Linux, not Ryzen 5700X; pinned one core. No guarantee of same acceleration on another CPU/network.
- Search, UCI, perft suites passed for search-options, deferred-legal and combined-speed binaries.
- Raw match records retain unfinished games as unfinished, no adjudication. Pairs use reversed colors, 16 MB hash, one thread, distinct opening ranges. Independent python-chess legal and terminal verification.
- N2 SHA256 9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22. N3 not available locally; cannot claim N3 strength or direct V11+N3 calibration.

## Reproduction
Use Linux/WSL, C++20 with AVX2, Python 3 and installed python-chess. Put verified N2.bnn into this directory. Run reproduce.sh in a new directory. No source download or GPU required. Run timed matches without other significant load. Original runner used eight separate pinned lanes on nine available cores; don't extrapolate timing to a different CPU. Base and candidate are the same build with only named experimental options changed, except speed candidate, which uses distinct binaries. N3 retest must use verified N3 network file and separate frozen outputs without mixing data with N2.

For the isolated N3 retest, use an explicit absolute path and exact known N3 SHA (do not mix with N2 result tags):
```bash
BT_NET=/path/to/n3-best-verified.bnn BT_NET_SHA256=ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e V14_EXTRA='{"speed":{}}' V14_PATHS='{"base":"v14base/blackthink","speed":"v14combo/blackthink"}' python match_v14.py n3-speed clock 3000 4700 40 speed
```
The archived N2 matches were run before adding the optional explicit network-path override; default loading behavior is unchanged.

## Match results (relative to V11 + N2, not absolute)
| Candidate | Condition | Games | W/D/L | Unfinished | Elo (complete pairs, 95% bootstrap CI) |
|---|---|---:|---|---:|---|
| BadCaptureOrder | 12k nodes | 60 | 26/20/13 | 1 | +72.9 [18.0,131.8] |
| QSDelta=180 | 12k nodes | 60 | 18/16/24 | 2 | -43.7 [-102.1,18.6] |
| NullEval | 12k nodes | 60 | 20/23/15 | 2 | +31.1 [0.0,62.7] |
| BadCaptureOrder | 3+0.03 | 80 | 24/26/29 | 1 | -22.3 [-81.6,35.8] |
| NullEval | 3+0.03 | 80 | 21/25/31 | 3 | -47.2 [-96.3,0.0] |
| Combined speed | 3+0.03 | 80 | 33/17/26 | 4 | +33.9 [-29.0,93.9] |

420 attempted games, 407 referee-terminal, 13 unadjudicated. No time forfeits. For speed, worst-case score including unfinished 51.875% and best-case 56.875%; pair CI still includes zero. For full scores/pairs see match_v14_summary.json and raw logs. Keep all speculative search options off. Speed combination is a candidate for Ryzen/N3 benchmark and 400+ games, not a confirmed Elo gain or release. No direct absolute N3 calibration was possible without the binary net. Do not add these pilot estimates to the +188.5 relative N3 result.
