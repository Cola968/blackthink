# N4 concept (preparation only, nothing here is implemented or measured)

Gate: starts only after N3 is decided by games (N3-PLAN section 6). Elo is stated only as relative differences between Blackthink builds; the absolute
estimate Codex reported for V11 + N2 (2,438.4 over 128 games) is an uncalibrated estimate, not a target I can claim; 2,700 and 3,000 are goals, not predictions.

## Candidate changes (one factor at a time, each decided by SPRT in equal-time play)
| factor | idea | cost / risk | test |
|---|---|---|---|
| width | H256, then H512 (768->H x2 -> 1) | NPS drops; adopt only if it wins at 3+0.03 and 10+0.1 after the NPS cost; needs more data (~2x rows per doubling) | N3-PLAN section 5 rule (>=3 % MSE gain AND equal-time win) |
| king buckets | input = 768 x K king-bucket sets (e.g. 4-8 buckets, mirrored files); needs BTNN v2 + exporter + engine feature index + parity tests (Q1-Q3) | accumulator refresh on king moves; larger file | fixed-node first (clock-free), then equal time |
| Finny tables | per-bucket cached accumulators to make king-bucket refreshes incremental | engine-only, no strength change at fixed nodes (bit-exact eval check), only NPS | perft-style parity of eval vs full refresh on 1M positions, then bench NPS |
| self-play | N3 as teacher, playout-cap randomisation settings from PCR, more diverse openings, adjudication-free long games, dedupe by network key, mix old/new | CPU generation ~450 games/min on 4 vCPU | data-efficiency curve before scaling |

## Order
1. Finny tables + king-bucket engine support behind a UCI flag (default off, bench unchanged), parity tests.
2. Trainer/exporter for the bucketed feature set (contract v3), CPU smoke at small H.
3. Data: N3-teacher self-play (settings frozen by amendment), then GPU training grid on the owner's RTX 4070 (owner approval, one process at a time).
4. Equal-time SPRTs vs N3 (H0 0 / H1 +10), replication on the confirm opening set; adoption only after confirmed gains.
