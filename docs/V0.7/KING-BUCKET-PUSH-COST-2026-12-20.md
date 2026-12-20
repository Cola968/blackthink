# King-Bucket NNUE push cost — 2026-12-20

## Candidate
- Branch: `codex/n7-king-bucket-update-20261220`
- Exact parent baseline before the test-first patch: `fdcf67dd52decd94626e7e5922e04432d3872471`
- Test-first commit: `a44370cbcfa64b7a8ca7316151a219a6ab2fd611`
- Test accounting/setup corrections: `44c1960e19ff6da9825ba04f6371083b649ffe15`, `0d99fc658b3bec57913d29712f82d4f935573d2d`, `f86e6e7b4e48b2ae7ccc5dcd6391268ef93cb658`
- Implementation: `ac30e960ecdaf75c8274a538d60ac2c3a469c43f`
- Current implementation file: `src/evaluator.cpp`
- Release default/API: unchanged; no UCI option added.

## Hypothesis
In the BT-A2 king-bucket branch of `Evaluator::push`, every move used to build a 12-entry piece-bitboard snapshot and apply the move's remove/add XORs. That post-move snapshot is consumed only when the moving king crosses a king-bucket slot and the accumulator needs a Finny refresh. For a non-king move or a same-slot king move the code uses the existing incremental feature delta instead. Moving snapshot construction into the cross-slot branch should remove those reads and XORs from the common push path while preserving the refresh input exactly.

This is a local hot-path reduction hypothesis, not a measured bottleneck or a strength claim. The stack frame size may remain unchanged after compilation; the intended saved work is board reads and XORs, not necessarily stack allocation.

## Regression coverage added
The new test makes a deterministic H16 BT-A2 network with distinct randomized feature rows and checks:
- valid sparse positions with White and Black to move at a king-bucket boundary;
- an occupied/castling position;
- accumulator equality against full refresh after every generated root move and along a depth-limited walk;
- scalar/AVX2 evaluation equality where AVX2 is supported;
- exactly one Finny refresh when a king move crosses a slot and no Finny refresh for other root moves.

No production weights are embedded. The tests are **NOT RUN**.

## Validation state
- Static source review: **DONE**. Non-crossing moves still construct identical `FeatureDelta` values and call the same `nnue::update`; cross-slot moves construct the same post-move bitboards before the same `finny_refresh` call.
- Build: **NOT RUN**.
- Regression test: **NOT RUN**.
- Exact search parity: **NOT RUN**.
- NPS/timing: **NOT RUN**.
- Strength: **NOT RUN**.

The local process snapshot showed multiple `blackthink` processes and Python workers. No process was inspected destructively or stopped. No current CPU lease was available in the checkout, and no build or engine process was started.

## Required next validation
On an immutable current N7 source checkout and an explicit `cpu_fixed` lease, use a fresh build directory and at most one engine-test process:
1. Build the ordinary engine and `test_nnue`.
2. Run `test_nnue` including the new BT-A2 regression.
3. Compare deterministic search output at fixed nodes against the parent build with the same network and settings.
4. Benchmark same binary/toolchain/hardware with an arch-2 network, fixed positions, fixed nodes, 1 thread and controlled TT/hash state. Include repeats and report medians and spread.
5. Reject the optimization if parity fails or the speed change is within measurement noise. Do not infer strength from this micro-optimization.

The next required input is Claude's lease readback (owner, start/end, CPU units, scope) plus confirmation that this isolated branch can be built without touching the active fixed-node screen binary.

## Prepared A/B procedure
The existing CMake target `bench_nnue_a2` (`tests/bench_nnue_a2.cpp`, not a CTest) exercises H128/H256/H512, an exactly widened A2 net, and reports NPS plus Finny refresh rate. Its current aggregation selects the best of three runs, so it is only a smoke/rough screen and should not be used alone as a stable speed estimate. For this code change, compile that same benchmark from the parent and candidate revisions with one toolchain/configuration, then run each binary serially in paired randomized order (at least five paired process runs). Use `A2 + Finny` as the treatment and the unchanged `A1` row as an internal control. Preserve the full output and summarize per-row medians and dispersion across process runs. The benchmark uses synthetic networks and depth-limited search, so follow with exact fixed-node search parity using the same real network when authorized. Do not use any of these commands until a dedicated lease explicitly permits benchmarking.

## 0.6.1 / CCRL compatibility note
The frozen 0.6.0 source at `81a32c7644f8645c295ed02140101537baaea47a` contains BT-A2 king-bucket support (`ARCH_ID_2=2`, `FEATURE_SET_2=2`) but the inspected `src/nnue.hpp` has no mirrored-network field / BT-A3 feature-set declaration. Therefore a BT-A3 mirror NNUE cannot be assumed compatible with an unchanged 0.6.0 binary. A possible 0.6.1 candidate would need the separately reviewed BT-A3 loader/feature changes from Claude's mirror line as well as FastCheck/PGO and this push-cost patch, then full format, parity, UCI, stability and strength validation. This is a dependency observation only; no integration has been made and no CCRL build is recommended yet.

## Test interpreter check
Both existing Python 3.12.16 executables are accessible in the sibling work directory. The standalone interpreter does not have `python-chess`; the existing PyTorch venv does. For the later CMake/CTest run that includes the Python SEE oracle, configure with an explicit `Python3_EXECUTABLE` pointing to the existing venv interpreter. This was an import-availability check only; CMake and CTest were not run.

The specific BT-A2 `Evaluator::push` block in frozen source `81a32c7` matches the pre-change block used by this candidate: unconditional 12-piece snapshot, then a cross-slot Finny refresh or ordinary feature-delta update. A 0.6.1 port of only this optimization therefore appears source-local, but still requires a separate branch, exact baseline/candidate builds, BT-A2 tests, fixed-node parity and speed measurement. It does not by itself add BT-A3 support.
