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

The CMake target-specific stack gap for `test_nnue` remains open: `test_nnue` is omitted from the Windows 64 MiB target list. Window D's script, however, passed `-DCMAKE_EXE_LINKER_FLAGS=-Wl,--stack,67108864` globally. Read-only inspection of the resulting `test_nnue.exe` PE header confirms `SizeOfStackReserve = 0x04000000` (64 MiB). The 233.76-second run therefore observed no overflow with the enlarged stack, but does not test the normal per-target CMake configuration. Do not treat the absence of a crash in that run as closing the CMake gap. The current A3 mirror branch's `CMakeLists.txt` has no Windows per-target stack override block at all, so an A3 validation build must either explicitly apply the 64 MiB link setting to all test executables or add a reviewed per-target list (including `test_nnue` and `test_nnue_mirror`). A separate test-only CMake correction has now been prepared on `codex/n7-king-bucket-mirror-compat-20261220`, commit `b7a8683a70f4e980360467c02b8b70793808478f`, adding 64 MiB to Windows `test_nnue` and `test_nnue_mirror` (along with search regression executables). It is **IMPLEMENTED, NOT BUILT/NOT RUN**; 0.6.0 and its release package are unchanged.

## BT-A3 Mirror and 0.6.1 compatibility

Window D used the A2 checkout, not the separate mirror branch `codex/n7-king-bucket-mirror-compat-20261220` at `262631bb75e2cf0b3b7d0db6b796667cbdda2e28`. The A3 mirror tests were not run.

A3's production compatibility changes relative to 0.6.0 are limited to the reviewed mirror commit `955ff5a2c5e17b795f6eaef93851672fc4a5d076`: `CMakeLists.txt`, `src/evaluator.cpp`, `src/nnue.cpp`, and `src/nnue.hpp`, plus new `tests/test_nnue_mirror.cpp`. The NNUE loader must recognize feature set 3 and the evaluator must use the mirrored king state for refresh, incremental updates, and refresh-parity checks. An unchanged 0.6.0 binary cannot be assumed to load A3; the feature-set distinction is deliberate. No release integration is recommended before exact loader, parity, UCI, stability, and strength validation.

## Next validation

1. Keep the 0.6.0 release untouched.
2. In the next authorized daytime test window, run the current A2 head's expanded `nnue` regression (including castle, promotion and en-passant cases) and compare the no-network N7 parent bench count before deciding whether the 34,018 assertion is stale.
3. In the scheduled exclusive NPS window, compare parent and A2 binaries on DDR4-3600 in paired randomized order with the same compiler, positions, hash, threads and network; report medians and spread. No speed or Elo claim follows from the present CTest result.
4. Test the separate A3 branch with `nnue_mirror`, mirror-boundary cases for both colors, incremental/refresh and scalar/SIMD parity before any combined release candidate.
5. For the `test_nnue` stack gap, configure a Windows build without the runner's global stack override, inspect `SizeOfStackReserve`, then run the test under that target configuration. If needed, add `test_nnue` to the CMake per-target stack list; Window D did not test that configuration.
6. Static review of the current A3 branch at `262631bb75e2cf0b3b7d0db6b796667cbdda2e28` found `test_incremental_edges()` with deterministic fixtures for both-color d/e mirror boundaries, queenside castling, promotion, en passant, and an occupied position. It asserts the expected slot-crossing/special-move paths, refresh parity, and make/unmake restoration. This materially improves the prepared regression coverage, but **the A3 tests remain NOT RUN**. The fixtures use a small generated network, so they check feature/update mechanics rather than trained-net strength.
7. `bench_nnue_a2.cpp` is a useful Finny on/off microbenchmark, but it uses generated A1/widened-A2 random networks and six positions. It is not an A3 mirror production-network A/B. The later A3 benchmark should use one frozen A3 network and identical FENs in alternating on/off order, with repeated paired samples and report median/spread; fixed-node parity remains a separate functional check.

## Next approved window — exact comparison anchors (2026-12-20)

### NNUE node-count assertion
- The Window D checkout `014649064004cc4a8411b977dd810b33d6ece1e2` is a child of `ac30e960ecdaf75c8274a538d60ac2c3a469c43f`; its only commit-level delta is the documentation file `docs/V0.7/KING-BUCKET-PUSH-COST-2026-12-20.md`.
- `ac30e96` is a one-file evaluator optimization and its exact parent is `0d99fc658b3bec57913d29712f82d4f935573d2d`.
- First compare the same `test_nnue` benchmark assertion under `0d99fc6` and `ac30e96`, with the same compiler, build type, flags and test source. The assertion calls `bench(o, 5)` without loading a network, so the evaluator change should not affect its tree. If both produce 34,256, the 34,018 expectation is inherited/stale relative to this N7 parent; only then decide whether to update the N7 test expectation, preserving the original 0.6.0 test unchanged. If results differ, inspect build/configuration and source identity before attributing anything to the King-Bucket patch.
- The current A2 branch's extra deterministic castle, promotion and en-passant accumulator cases are present in `test_nnue.cpp`, but were not in tested checkout 014649 and have not yet run.

### Fixed A3 network and A/B method
- Recommended immutable performance-test network: `h512-n7a-g13.bnn`; local file size 6,309,024 bytes; export record says `arch=BT-A3`, H=512, bucket scheme 1. Its binary header contains feature-set 3.
- Export record `export-q3.json` reports file SHA-256 `1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9`; a fresh local SHA-256 calculation matched. This hash is provenance only; network bytes were not published.
- The A3 implementation has its own evaluator optimization commit `51d3afb427ae6cdbad2b3f4bb7d57ea16d494d0a`, a one-file adaptation of deferred post-move board snapshotting; its parent is the A3 mirror implementation `955ff5a2c5e17b795f6eaef93851672fc4a5d076`. For A3 performance, compare those exact source commits with identical compiler/build settings and the fixed net above. This is the A3 equivalent of the A2 `ac30e96` optimization; do not use an A2 binary or interpret it as a different-network comparison. Alternate arm order by repetition, warm both consistently, and report paired elapsed times with median and spread. Keep fixed-node bestmove/score/node parity as a separate check; do not infer strength from this microbenchmark.
