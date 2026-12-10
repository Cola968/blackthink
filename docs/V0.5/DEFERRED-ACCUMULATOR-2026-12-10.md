# Deferred accumulator candidate — 2026-12-10

Base: 066b91ea65f4c5e27de0b147f6e58e25cdc042d4.
Separate experimental branch; no production cutover. Own code and existing kernels only.

Push now records piece-square deltas and king squares; null push records only metadata.
Evaluation walks backwards to a valid compatible frame, replays the existing SIMD
delta kernels, or refreshes the current position through existing Finny tables.
Sibling frames lose validity on push. Raw top_acc is only valid after materialization.

Evidence (Linux, not owner Ryzen):
- Existing test_nnue_kb including new deferred chain, null move, bucket transition,
  pop to unmaterialized parent and sibling tests: OK.
- 52,976 random A2 plies across 8 combinations of width, scheme & activation:
  zero incremental vs scalar full-refresh mismatches and zero scalar/AVX2 score differences.
- N3 verified network, 11 fixed-depth-5 positions each in scalar and SIMD:
  identical nodes, score, best move and PV versus existing AVX2 base.
- Full test_nnue executable linked but did not complete during the allotted run;
  it was interrupted. Full A1/UCI suite remains a gate.
- No local owner N4, Zen 3 NPS or strength result. No accepted Elo claim.

Next: replay full tests on the owner build and measure AB/BA median NPS on the
accepted N4. Merge only after bit parity and positive time-control SPRT. Never
begin on the owner system while current N4 acceptance or active games compete.

Additional informational Linux timing: five alternating depth-6 runs, 11 positions,
N3 verified net. Base NPS [375665,351493,362122,365004,351255], lazy
[428789,415866,422539,408596,402151]. Median 362122 -> 415866 (+14.84%).
All fixed-depth traces identical. Existing base executable vs fresh candidate;
compiler flags not independently reverified. Not a Ryzen/N4 or Elo result.
