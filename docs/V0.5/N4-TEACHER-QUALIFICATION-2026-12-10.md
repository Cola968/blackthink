# N4 own-teacher qualification pilot (2026-12-10)

Status: **measured, local, small-sample. Not a strength result.** Labels are own-net only (N4 `f2a1afaa…b53d1`, engine `355ab337…fa3`, the same binary that produced the original data with the N3 net at 4000 nodes). No external engine or net was used.

## Subset
`tools/n4_teacher_pilot.py select`: whole games chosen by hash (seed 20261210, 0.7 %) from shards train-000..003 of the immutable export; **19,326 positions / 6,321 games** (opening 6,764, middlegame 7,176, endgame 5,386). Train split only; validation untouched. Source manifest sha `15db78ac…`, pilot sha `62c11a5a…`. Raw labels stay local (`work/n4-teacher-pilot-2026-12-10`); summary JSON is in `docs/test-logs/v0.5/n4-teacher-pilot/`.

## Throughput (Ryzen 7 5700X, idle machine, Threads=1 per worker)
| workers | nodes | positions/s | CPU-s/position |
|---|---|---|---|
| 1 | 40k | 45.2 | 0.022 |
| 8 | 40k | 154.7 | 0.052 |
Projection for relabelling all 25,008,047 positions at 40k nodes: ~1.3 M CPU-s, i.e. roughly 22 h on 16 workers. Not feasible overnight; a subset pilot is.

## Label quality (1,990 positions, no mates)
Reference = N4 at 200k nodes (same net, so the *net* effect is partly circular; the *node* effect is clean).
| labels | MAE vs ref (cp) | median | p90 | best-move agreement |
|---|---|---|---|---|
| shipped N3 @ 4k | 91.0 | 34 | 214 | 0.434 |
| N4 @ 4k | 67.5 | 23.5 | 158 | 0.551 |
| **N4 @ 40k** | **33.2** | 12 | 78 | 0.770 |
Against the shipped labels, N4@40k differs by median |Δ| 28 cp (p90 158) and agrees on the best move in 45.8 % of positions; 37 of 19,326 rows are mates (omitted by `nnue_pack --teacher`). Mean teacher depth 7.4 at the 40k-node limit.

## Conclusion and limits
- N4@40k labels are substantially closer to deeper search than the shipped labels; this qualifies N4 as a **candidate** teacher for a controlled pilot.
- It does **not** show that training on them yields a stronger net. That needs equal-budget training (original vs teacher labels on the same positions) and paired matches vs N4 (STC and LTC, claim_draw=False, no Syzygy, no pondering).
- Next: relabel a 1–2 M-position subset, train both arms (6 epochs, compatible BT-A2/H256/QAT warm start from the N4 checkpoint), then paired SPRT.
