# V19 results — 2026-12-09
Experimental V18 search base plus verified N3, not the live V11 binary.

304 attempted games, 296 completed. Opening pairs with an unfinished game are excluded from paired Elo and bootstrap 95% intervals; all-game score bounds are in results.json. These are exploratory tests, not confirmation SPRTs.

| Candidate | 12k nodes, paired Elo (95% interval) | 3+0.03 seconds, paired Elo (95% interval) | Decision |
|---|---:|---:|---|
| IIR | +7.9 [-63.9,72.1] | not run | no promotion |
| Fail-low TT move | +47.7 [-23.7,123.4] | -57.0 [-112.3,-4.3] | reject |
| Late quiet pruning | +55.7 [-23.7,141.6] | -9.1 [-55.3,36.7] | no promotion |

Safety: 32 position/flag combinations, zero NNUE mismatches. Default-off depth-8 benchmark exactly matches prior V18.

## Deterministic leaper table
125,184 positions across random games; ordered legal and tactical move digest and special-position perft agree exactly with unmodified baseline. 3,669,315 legal moves and 466,582 tactical moves hashed. Interleaved pinned single-core measurements, 10 repetitions each, on Intel Xeon Platinum 8573C:

| Depth | Base median NPS | Candidate median NPS | Change |
|---|---:|---:|---:|
| 9 | 1,952,963.5 | 1,987,927.0 | +1.79% |
| 10 | 2,006,087.0 | 2,054,224.5 | +2.40% |

Exact search outputs and node counts matched in both benchmarks. Timing gain is measured here only, not guaranteed on Ryzen. Candidate for targeted Ryzen benchmark and time-paired verification against stable V11+N3. No independently confirmed Elo gain or release promotion in V19. Neither main nor live bot changed.
