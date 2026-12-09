# V20 results (2026-12-09)

N3 hash pinned. Experimental V19-derived control (not the live V11 binary).
368 attempted games, 356 completed. All moves/outcomes independently checked with python-chess. Complete color pairs only for Elo / pair bootstrap; unfinished-game score bounds in JSON. No engine score adjudication.

| Candidate | 8k-node pilot | 3+0.03 s pilot | Separate 3+0.03 s opening block |
|---|---:|---:|---:|
| SEEOrder | +34.9 [-26.1,107.5] | -26.1 [-107.5,52.5] | — |
| RecaptureExt | -17.4 [-107.5,70.4] | — | — |
| fast kernel | — | +76.8 [7.6,161.8] | +7.6 [-53.3,68.9] |
| UnstableTM | — | +68.9 [-7.6,152.6] | -7.9 [-88.7,72.1] |
| Fast + UnstableTM | — | — | +58.5 [-8.3,129.8] |

Descriptive pooled paired estimates, 96 attempted games each: fast +41.7 [-7.6,88.7], UnstableTM +31.0 [-19.3,86.7]. These are exploratory (candidate selection based on first block); not accepted SPRT gains. Do not add independent estimates. Confirm with frozen control, new openings, >=10+0.1 and sufficient SPRT samples. No promotion of any heuristic.

## Deterministic throughput
Interleaved single-core timings on Xeon Platinum 8573C, identical fixed-depth search outputs / nodes. Same compiler flags, V20 all new options off in both control and fast.

| Depth | V20 control median NPS | fast median NPS | gain |
|---|---:|---:|---:|
| 8 | 2,428,194 | 2,912,052 | +19.9% |
| 9 | 2,536,204.5 | 3,214,178 | +26.7% |

64 additional opening FENs at 8k fixed nodes: exact depth, score, node count, PV, best move (excluding timings) against V19.
Both V20 control and fast: 40 option/position combinations each with legal PV, terminal and node-limit checks; zero NNUE mismatches. SEE differential digest identical across 158,164 positions and 3,229,805 checks.

This supports testing fast kernels on Ryzen and production source, not assuming an Elo increase there. Main, N4 running generator and live Lichess unchanged.
