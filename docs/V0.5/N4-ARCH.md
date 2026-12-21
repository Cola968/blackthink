# N4 architecture BT-A2 (implemented on branch `claude/n4-dev`; nothing here is a strength claim)

N4 = BT-A1's idea with more context: king-bucketed input features, a choice of output-bucket scheme, Finny tables for cheap king-bucket refreshes,
and hidden sizes up to 1024 (the engine and the exporter already accepted H = 16..512 in steps of 16; H256/H512 need no format change).

## Format BTNN version 2 (arch 2, feature set 2)
| field | v1 (BT-A1) | v2 (BT-A2) |
|---|---|---|
| file version / arch / feature set | 1 / 1 / 1 | 2 / 2 / 2 |
| feature count | 768 | 6144 = 8 king buckets x 768 |
| header flags (offset 44) | 0 | output-bucket scheme: 0 = piece count (as A1), 1 = non-pawn material |
| payload bytes | 1570 H + 32 | (2 F + 34) H + 32 with F = 6144 (12,322 H + 32) |
Everything else (QA 255, QB 64, SCALE 400, SCReLU, 8 output buckets, checksum, overflow bound with 40 active terms) is unchanged. v1 files load as before.

## Features
`feature = bucket * 768 + rel * 384 + type * 64 + oriented_square`, where rel/orientation are the A1 rules and `bucket` comes from the perspective's own
king square (oriented so the own side is at the bottom): `bucket = (rank >> 1) * 2 + (file >> 2)` (4 rank pairs x 2 board halves). There is deliberately
**no file mirroring**: with it a BT-A1 net could not be widened exactly. Without it, copying the 768 A1 rows into each bucket gives an A2 net that computes
the identical function (`tools/nnue_train.py: widen_to_kb`, test `test_widened_net_equals_a1_net_in_engine`), so N4 can start at exactly N3's strength
and training can only move away from it on validation loss.

## Output buckets
Scheme 0: (pieces - 2) / 4 (A1). Scheme 1 ("material buckets"): non-pawn material N=B=3, R=5, Q=9 summed over both sides (0..62) / 8, clamped to 0..7. A1-widening needs scheme 0.

## Finny tables (src/evaluator.cpp)
Per perspective and king bucket the evaluator keeps the accumulator of the last refresh and the 12 piece bitboards it belongs to. When a king move changes the
bucket, the child accumulator is that cache entry updated by the bitboard difference (typically a handful of rows) instead of up to 32 rows from the bias. The
verification path (`top_matches_refresh`) always recomputes from scratch with the scalar reference, so a cache bug shows up as a mismatch.

## Tests (all passing locally, see the run logs on the branch)
- `tests/test_nnue_kb.cpp` (ctest `nnue_kb`): bucket mapping, v2 file round trip for H 16/128/256/512/768/1024 and both schemes, rejection of bad flags/corruption, v1 unchanged,
  random games with null moves and unmake: incremental == full refresh at every node, scalar == AVX2, Finny cache hits.
- `tests/test_nnue_kb_train.py`: Python decoder == C++ engine (bit-exact integer cp) for 4 (scheme, H) combinations, A1 -> A2 widening preserves the engine's output,
  A2 train + export + engine cross-check (Q3 fidelity <= 1.1 cp), warm start A1 -> A2.

## Training/exporter use
`nnue_train.py --arch 2 [--bucket-scheme 1] [--init-checkpoint N3_best.pt]` (an A1 checkpoint of equal hidden size and QAT mode seeds A2, scheme 0 only);
`nnue_export.py` writes v2 automatically from the run config (`arch: BT-A2`).

## Not done yet (measured evidence missing, so no claim)
Strength of any A2 net versus N3 (needs training on the owner's GPU: 8x the first-layer parameters want more data, see N4-DATA.md), NPS cost of larger H and of the king-bucket refreshes
(`bench_nnue` still measures A1 only), H512 training stability, the search-side changes. Adoption only after the SPRT protocol of N3-PLAN section 6.
