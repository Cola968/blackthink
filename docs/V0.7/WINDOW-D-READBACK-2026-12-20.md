# Window D readback: King-Bucket A2 (2026-12-20)

This is a read-only analysis of Claude's completed Window D logs. Codex did not start or duplicate the tests.

## Provenance and scope

- Lease: `cpu_fixed`, owner `codex-window-d`, two CPU units, serial CTest, no GPU, matches, SPRT, or benchmarks.
- Tested checkout: `work/bt-codex-kb`, HEAD `014649064004cc4a8411b977dd810b33d6ece1e2`, A2 push-cost change `ac30e96`, based on frozen 0.6.0 source `81a32c7644f8645c295ed02140101537baaea47a`.
- Current A2 research branch is `codex/n7-king-bucket-update-20261220` at `110f3267b10cd679aed6de85953801d05e853dd0`. The tested and current `src/evaluator.cpp` blob is the same (`bdf740484c550e00946ea132c6d686a46ace0868)); the current branch has five later test-file additions that were not in the tested 014649 checkout.
- Logs: `gen2-run/codex-window/kb-ac30e96/` and `gen2-run/codex-window/kb-ac30e96-b/`.

## Results from the completed runs

The first attempt configured successfully but failed compilation in `test_search.cpp:122` (`SearchParams` member mismatch). Its CTest invocation therefore reported `search` as Not Run and is not a valid full-suite result.

The subsequent run configured and built successfully, then ran CTest serially in 274 seconds:

| Test | Result |
|---|---|
| perft | PASS |
| search | PASS |
| parse_root_trace | PASS |
| search_trace_compare | PASS |
| futility_check | PASS |
| uci (includes bestmove/ponder checks) | PASS |
| see (includes the pinned-recapture c6f3 fixture) | PASS |
| nnue | FAIL on one fixed node-count assertion |
| nnue_kb | PASS |
| tt_halfmove | PASS |
| n6_correctness | PASS |

Overall: 10/11 tests passed. The NNUE test's King-Bucket checks passed for the two king-boundary positions and an occupied position: 2,513 checked positions, 0 accumulator/full-refresh mismatches, 0 scalar/SIMD differences. Search accumulator verification also reported 48 searches and 0 mismatches. The NNUE test completed (233.76 s) without a stack-overflow failure.

The only failure was the assertion `bench 5 node count matches the frozen N5 default search`: actual 34,256 versus expected 34,018. The called benchmark creates a default `Search` without a network, so the A2 NNUE `Evaluator::push` optimization is not active in that assertion. This is therefore not evidence of an A2-induced search change; it is consistent with a stale N5 node-count expectation on the newer N7 search baseline. This attribution is statically supported, but a separate N7-parent comparison was not run and the expected value must not be changed without that evidence.

## Coverage limits

The tested 014649 checkout's `test_nnue` covered white/black king-bucket boundaries and an occupied position. The current A2 branch head adds additional cases for queenside castling, promotion, and en passant; those newer test additions were **NOT RUN** in Window D. The A2 implementation itself is unchanged between the tested evaluator blob and current branch.

No A/B benchmark, NPS measurement, fixed-node search-parity comparison against the parent, or game-strength test was permitted or run. A2 remains **functionally screened, not performance- or strength-confirmed**.

The possible Windows stack gap for `test_nnue` was not reproduced in this run: the target has no 64 MiB CMake stack override, yet completed its 233.76-second test. This does not establish a general stack guarantee; it means no change is justified by this run alone.

## BT-A3 Mirror and 0.6.1 compatibility

Window D used the A2 checkout, not the separate mirror branch `codex/n7-king-bucket-mirror-compat-20261220` at `262631bb75e2cf0b3b7d0db6b796667cbdda2e28`. The A3 mirror tests were not run.

A3's production compatibility changes relative to 0.6.0 are limited to the reviewed mirror commit `955ff5a2c5e17b795f6eaef93851672fc4a5d076`: `CMakeLists.txt`, `src/evaluator.cpp`, `src/nnue.cpp`, and `src/nnue.hpp`, plus new `tests/test_nnue_mirror.cpp`. The NNUE loader must recognize feature set 3 and the evaluator must use the mirrored king state for refresh, incremental updates, and refresh-parity checks. An unchanged 0.6.0 binary cannot be assumed to load A3; the feature-set distinction is deliberate. No release integration is recommended before exact loader, parity, UCI, stability, and strength validation.

## Next validation

1. Keep the 0.6.0 release untouched.
2. In the next authorized daytime test window, run the current A2 head's expanded `nnue` regression (including castle, promotion and en-passant cases) and compare the no-network N7 parent bench count before deciding whether the 34,018 assertion is stale.
3. In the scheduled exclusive NPS window, compare parent and A2 binaries on DDR4-3600 in paired randomized order with the same compiler, positions, hash, threads and network; report medians and spread. No speed or Elo claim follows from the present CTest result.
4. Test the separate A3 branch with `nnue_mirror`, mirror-boundary cases for both colors, incremental/refresh and scalar/SIMD parity before any combined release candidate.
