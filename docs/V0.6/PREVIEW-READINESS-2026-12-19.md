# Blackthink v0.6 Preview — independent readiness checklist

**Snapshot:** 2026-12-19 13:22 Europe/Berlin  
**Branch under review:** `codex/n6-v06-qa-integration-20261219`  
**Candidate basis:** `claude/n6-v06-rc` commit `b0711943f88eb18cf196bc84f3a7a0a0cfe9676e`  
**A10W net:** SHA-256 `7bba17ce3bacee802fc81a84745efeb7240405ad581ce93fbb2245603938dcc3`  
**Pre-existing Windows RC binary:** SHA-256 `881f101b81c06fcb6fd30da595a5ea88307e64d10388474951edd578289c0447`  
**Scope:** private internal readiness only. No release, tag, main merge, Lichess deployment, or CCRL submission is authorized.

## Gate status

| Gate | Status | Evidence / next action |
|---|---|---|
| Frozen RC source and A10W artifacts identified | PASS (artifact record only) | Existing candidate report pins source, binary and network hashes. The present integration branch adds QA code; it is not the measured binary. |
| Singular=1 release baseline | PASS (existing source/manifest) | v0.6 RC declares `Singular=1`; prior 10+0.1 comparison against Singular=0 was +36 Elo [ +15.5,+56.8 ] at 150 pairs. This is not a fresh independent confirmation of A11W. |
| Singular=0 behavior parity | PASS (pre-existing, 23 FENs) | Existing report says Singular=0 matches RC1 bestmove/score/nodes on 23 FENs. Not rerun on this integration branch. |
| Integrated Windows build | BLOCKED | No compile/build run on this branch; await written CPU slot. |
| Linux build | NOT RUN | No Linux host/toolchain was used for this candidate. |
| CMake `BUILD_TESTING=OFF` | NOT RUN | CMake split is integrated; configure/build still required. |
| CMake `BUILD_TESTING=ON` | NOT RUN | Same; Python test dependency remains test-only in source. |
| CTest / full regressions | BLOCKED | No CTest, Perft, mate/draw, time, stop, ponderhit or EOF tests run on this branch. |
| Synchronous UCI handshake and node search | NOT RUN | Synchronous UCI harness covers uciok, readyok, bestmove, stop, ponderhit and EOF; packager requires standalone readyok, uciok, bestmove and Singular default=1. Build/runtime verification remains pending. |
| Release packager rejects missing/invalid net and failed gates | BLOCKED | Fail-closed gate logic and CPU-free unit tests added. Neither unit test nor deliberate failure injection has been executed. |
| Autoload vs explicit EvalFile parity | NOT RUN on integration branch | Prior 8-FEN report pertains to the earlier RC package. |
| NNUE evaluation parity | NOT RUN on integration branch | Requires controlled runtime parity test. |
| AVX2/Zen-3 PGO release build and NPS | BLOCKED | Existing RC build was generic x86-64/no PGO; a different optimized recipe changes the binary and requires revalidation. |
| README / installation / UCI docs | BLOCKED | Root README and changelog now describe the private A10W+Singular preview candidate; installation remains a draft pending the exact tested package. |
| Changelog since v0.4 | BLOCKED | Root CHANGELOG.md now records the candidate contents and explicitly marks them unconfirmed until the final binary is tested. |
| Root project license | BLOCKED | No root `LICENSE` file found on the RC branch; project license is undecided. Owner decision required before redistribution. |
| Third-party/runtime and network provenance | BLOCKED | Existing package notice marks llvm-mingw static runtime and net provenance unverified. Inventory and license approval remain open. |
| Windows/Linux CI | NOT RUN | No repository-owned CI workflows were present on the inspected branch. |
| CCRL preparation | BLOCKED | No official rating claim; no CCRL submission made. Requires a fully licensed, frozen binary and owner approval. |
| Lichess smoke/rollback | BLOCKED | No bot/config changes or deployment attempted; owner approval and safe operational window remain required. |

## QA integration commits

- `f0ba2e6`: CMake runtime build no longer requires Python when `BUILD_TESTING=OFF`.
- `299f3dd`: package generation fails closed on required checks.
- `1634057`: UCI runner waits for `uciok`, `readyok`, or `bestmove` before graceful quit.
- Follow-up on this branch: the packager's UCI helper now raises if its terminal UCI response is absent; empty and missing EvalFile cases require a classical eval string plus bestmove, and missing-file handling must report rejection.
- `af729e2`: packager now waits after forced kill and fails closed if the subprocess cannot be reaped. Five focused fake-process tests cover graceful exit, kill-then-reap, kill-race reaping, unreapable child and command-write failure cleanup; two mock-UCI tests verify no early quit and failure on EOF without bestmove. The 7 unit tests pass; no engine child was started.
- `af729e2`: fixed a packager child-lifecycle gap: after forced kill, `_wait_or_kill` now waits/reaps and fails closed if still unreaped; added unit coverage. The 7 pure Python tests passed, but no engine process was run.
- `tests/test_release_package_gates.py`: 11/11 CPU-light Python unit tests PASS on the exact branch files copied to an isolated temp folder with CPython 3.12.16 (0.001 s test time). Covers fail-closed required gates `_wait_or_kill` graceful exit/kill/reap behavior, broken-pipe cleanup while sending UCI commands, mocked UCI terminal-response ordering (`bestmove` before `quit`, EOF without `bestmove` fails closed), and wait-after-kill race handling. This does not execute the engine or validate Windows process/UCI integration.
- `833b7cf`: changed the UCI id from the stale 0.4 string to `Blackthink N6 v0.6 Preview` and updated `test_uci`; not compiled or runtime-tested.
- Added an explicit EOF-during-search regression to `test_uci.cpp`; not yet run.
- Search experiment is isolated on `codex/n6-capture-lmr-screen-v2-20261219`; it is not part of this release integration branch.

- Extended the existing `tools/n4_fixednodes_compare.py` into a repeatable fixed-node/fixed-time harness. It records source/build/network/suite identifiers, UCI IDs and per-run depth/nodes/time/score/PV; fixed-time commands set Move Overhead=0 and processor affinity is opt-in. Four CPU-light Python tests for budget parsing and suite hashing PASS after the latest harness hardening, on the exact branch files under CPython 3.12.16 (0.000 s test time). The benchmark itself has NOT RUN; engine spawning, WinAPI priority/affinity behavior and live UCI output parsing remain unverified. No engine was launched.

- `tests/test_n4_fixednodes_compare.py`: CPU-free tests for budget parsing and suite hashing; run is pending.

- Search candidate status and sequencing are recorded in [SEARCH-CANDIDATE-INVENTORY-2026-12-19.md](SEARCH-CANDIDATE-INVENTORY-2026-12-19.md); pre-existing flags are not treated as qualified improvements.

## Pre-release sequence after resource grant

1. Confirm Claude's A11F stage is complete and obtain a written, bounded resource window. Cap compiler/CTest workers at two; only one time-control queue.
2. Build clean worktrees with CMake testing OFF and ON; Windows first, Linux only if an actual host/toolchain is available.
3. Run package-gate unit tests and CTest; inject each required gate failure in the pure-Python gate helper to verify fail-closed behavior.
4. Run the package builder and verify its UCI helper observes the terminal token rather than ending a search with an early quit.
5. Run exact release checks with Singular=1; compare Singular=0 to the pinned reference under identical net/options.
6. Recompute binary/net/package hashes and verify the manifest from the final source commit.
7. Resolve project license and third-party/runtime/network provenance with the owner before any public artifact.
8. Keep the candidate private and stop before release, tag, Lichess or CCRL submission.

**No green release status is assigned from static inspection alone.**
