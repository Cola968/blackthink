# Real H512 accumulator / output parity audit — 2026-12-15

Exact network SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 (BT-A2 architecture, 6144 features, 512 hidden, 8 output buckets). Diagnostic binary SHA256 7fe79c3086da8aec5870576e5d1c7a3d05ff25794cc310999994a0c87e72746d, G++14.2 C++20 O3 DNDEBUG pthread. Parent return-value experiment commit cdcc57b95ef5a5af2f8a211a6abdcbebec739050, all new search options at original defaults. Existing DiagVerifyAcc flag gates full byte-by-byte independently refreshed scalar accumulator vs actual incremental values; additionally count verified evaluation calls and compare actual NNUE output to `evaluate_scalar` on the same correctly verified accumulators. No change to returned values. `accmismatch` diagnostic output extended; flag default off. All tests actual real search, SIMD on, 1 thread, Hash128, fresh game per case.

36 searches, deterministic seed 20261215: 12 practical and 12 matched controls from exact-history manifest at 100k nodes; 2 from each of six suite categories at 25k. Total 2,271,499 network evaluation calls checked; 0 accumulator mismatches; 0 SIMD-vs-scalar output mismatches. Fresh reference replays with parent binary: 36/36 same best move, score, depth, and last completed iteration reported node count. Initial comparison against archived practical records gave node-field differences (they encode total node budget, while harness extracts completed-iteration reported nodes); fresh same-harness comparison removes this measurement mismatch. Cases and results included as JSONL.

Independent conservative weight bounds calculated from actual BTNN payload: max int16 accumulator bound `abs(bias)+40*max_abs_feature_weight` = 6504, limit 32767; max absolute output weight 13, largest signed 16-bit SIMD multiply magnitude 3315; max absolute SIMD int32 pair-accumulation lane bound 24,449,400, limit 2,147,483,647; output-bias magnitude <=136,567. Bounds use worst-case activation 255 for every hidden component. No observed arithmetic corruption or numerical overflow under these documented assumptions.

This does not prove correct training targets, feature semantics, score scale, bucket calibration, full engine correctness, or correctness on every possible position. Scalar and SIMD paths share feature semantics and output bucket selection; both may agree on an inaccurate network prediction. Exact H256 comparison remains blocked until its original network is available. The official judge also remains unavailable. No NNUE implementation change proposed based on these results.

Reproduce from repository root: use diagnostic build, exact network, original suite and historical manifest:
```
python tools/n6_nnue_exact_audit.py --engine <binary> --net <network> --manifest diagnostics/n6-selectivity/practical-controls.jsonl --suite diagnostics/n6-selectivity/suite.jsonl --output audit.jsonl
python tools/n6_nnue_bounds.py <network>
```
