# N4 SIMD accumulator candidate (2026-12-10)

Base: b28a46ab7c3c706647add74fa168659e06781f07 (research/n4-rapid-iteration).
Independent experiment, no production changes; branch research/n4-eval-lazy-refresh
retains its original experiment name but contains only the second candidate below.

## Audit of existing features

Finny tables already exist in src/evaluator.cpp and are enabled by default.
Correction history (pawn/nonpawn/continuation) and 1-/2-ply continuation history
exist in src/search.cpp; the corresponding options are disabled by default.
Improving is already computed and available for adaptive LMR. Claude's S5
branch already contains experimental singular extensions and ProbCut. Do
not recreate these independently or sum speculative Elo estimates.

## Experiment 1: defer the king-bucket bitboard copy

Avoiding the 12-board copy except on king-slot transition was bit-identical:
52,976 random-planned positions across A2 shapes, plus special moves,
54 fixed-node search traces with equal score, nodes, PV and Finny counters.
Two baseline/two candidate runs (ABBA, 4,877,208 nodes per variant)
gave 266,744 vs 265,930 aggregate NPS (-0.31%); H256 SCReLU -7.46%.
No gain established; this change is NOT included in the branch.

## Experiment 2: specialise AVX2 accumulator update shapes

The baseline inner vector loop repeats variable-count subtraction/addition
loops for each 16-lane block. Dispatch once for move shapes 1/1 (quiet),
2/1 (capture), 2/2 (castling); compile-time branches eliminate the inner
variable loops. All other shapes continue down the original generic kernel.
No changes to feature definitions, integer wrap arithmetic, TT, search,
network or dataset. Scalar and NEON implementations remain unchanged.

Linux shared Intel Xeon Platinum 8573C, GCC 14.2, -O3 -march=native,
single thread. Two runs each in ABBA order. Fixtures are deterministic
untrained network weights, not the owner's trained N4. Wall times vary;
not a generalisable Ryzen estimate.

Kernel only, 500,000 updates per shape per run, rate ratio (candidate/base):
| H | 1/1 | 2/1 | 2/2 |
|---|---:|---:|---:|
|128|1.232|1.114|1.201|
|256|1.394|1.222|1.164|
|512|1.331|1.317|1.271|

Fixed-node search, 9 FENs x 3 widths x 2 activations x 3 repetitions per run,
nominal 5,000 nodes (first iteration can exceed the limit), two runs per variant,
2,438,604 nodes per variant. Same source except the AVX2 update function.
| H/activation | Base NPS | Candidate NPS | Delta |
|---|---:|---:|---:|
|128/SCReLU|204917|223787|+9.21%|
|128/Pairwise|346068|376752|+8.87%|
|256/SCReLU|304071|331783|+9.11%|
|256/Pairwise|283050|362766|+28.16%|
|512/SCReLU|274370|360935|+31.55%|
|512/Pairwise|319417|349676|+9.47%|
|All|246483|276822|+12.31%|

Correctness: all 54 traces byte equal across all four runs (node totals,
completed depth, scores, best moves, PV, cache statistics). All 27,000
direct scalar vs SIMD vector comparisons per kernel test passed,
including wrapping extreme inputs and every 0..2 x 0..2 delta shape.
The existing A2 suite passed (52,976 forward random-play nodes, independent
refresh checks and scalar/SIMD equality); extended 40 special move cases
(4 castles, en passant, both promotion types, king moves, Finny on/off
and activation variants) passed. The broad older A1 test suite was stopped
after not finishing promptly and is NOT reported as passed. No SPRT,
actual N4 checkpoint, native self-play parity or Windows/Ryzen run here.

## Local reproduction and acceptance

Both benchmark sources are committed. Build from the base and candidate
in separate directories with the same compiler/release options. Example
Linux direct build from each tree (Windows use actual local compiler):
```sh
core="src/position.cpp src/movegen.cpp src/eval.cpp src/search.cpp src/see.cpp src/tt.cpp src/uci.cpp src/nnue.cpp src/evaluator.cpp src/sha256.cpp"
g++ -std=c++20 -O3 -march=native -pthread -Isrc -Itests $core tests/bench_n4_fixed_trace.cpp -o fixed-trace
g++ -std=c++20 -O3 -march=native -pthread -Isrc -Itests $core tests/bench_nnue_update_shapes.cpp -o update-shapes
./update-shapes 500000
./fixed-trace 5000 3
```
Run ABBA without parallel jobs; compare TRACE rows exactly. On 5700X
with the actual accepted N4 network, measure fixed-node bench and native
self-play byte parity under a frozen seed, then independent real-time
SPRT before adopting. Keep the existing accepted engine until then.
Do not start CPU timing on the owner machine during its N4 acceptance.
