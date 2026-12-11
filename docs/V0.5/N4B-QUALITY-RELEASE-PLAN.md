# N4b Quality Release preparation

Status: candidate only; not activated. Development base: `f235ec8` on `codex/n4-v5-deep-quality-windows`.

## Compatibility contract

- Keep the N4b-B1 network file and its verified SHA-256 unchanged. Release metadata must record the exact artifact hash and the engine's NNUE load confirmation.
- Preserve the UCI and network-loading interfaces needed by the current N4b-B1 production binary. Keep network selection explicit so a later N5 network can be qualified without changing N4b defaults.
- Keep `claim_draw=False`, the current production configuration, and the active Lichess process untouched until a completed-game boundary and acceptance.
- Package a reproducible engine build with source commit, compiler/version, target flags, and runtime dependency report. Do not mix training artifacts into the release package.

## Required acceptance before activation

1. Build on a clean checkout of the candidate branch and record source/network hashes.
2. Pass the full rules, perft, search, UCI, NNUE, and SEE suites. Include the expanded rule-50 TT matrix, reset cases, repetition, mate precedence, and collision checks.
3. Verify `uci`, `isready`, `position`, `go`, `stop`, `bestmove`, NNUE load confirmation, and no classical fallback with the packaged N4b-B1 network.
4. Compare the candidate and currently deployed binary on the same hardware, hash/network, openings, and fixed-node budgets. Record W/D/L, failures, nodes, NPS and uncertainty; correctness regressions block release.
5. After active bot games and training are complete and resources are available, run paired fixed-node SPRT followed by a separate time-control SPRT. Keep performance results separate from correctness acceptance.
6. Activate at a safe completed-game boundary, then confirm production config, binary hash, network hash and process identity. Never start a second bot instance.

## Current blockers and scope

The halfmove-context TT candidate has focused tiny regression evidence, but the complete suite and fixed-node/time SPRTs are still outstanding because production engines and datagen workers are active. N4b-B1 artifact/config verification for release packaging is also outstanding in the current worktree. No release binary was staged and no active configuration was edited. N5 compatibility is an interface/package requirement only; N5 is not qualified by this N4b release candidate.

## Syzygy / PR #37 gate (checked 2026-12-11)

PR #37, “N4: isolated root-only Syzygy with searchmoves safety,” is still open and draft on GitHub (head `6166fd8`, base `3420690`). Its description reports four structural fixture checks and three real local tablebase pairs on Linux, with 35-pair owner-local and Windows qualification pending. This does not yet qualify complete 3-, 4- and 5-man coverage or the Windows release binary. The local worktree has no Syzygy adapter and `D:\engines\syzygy` is absent, so no tablebase dataset or PR code was copied into the quality branch. Keep PR #37 isolated pending review of history/50-move edge cases, real WDL/DTZ promotion and zugzwang fixtures, and a complete locally hashed table set. Do not mark the P1 gate complete from structural headers or partial pairs.

Current Windows snapshot had five Blackthink, 52 Python and one Claude process; GPU was 4% at 8.87 W of 200 W. The performance-counter API for total CPU was unavailable in this shell. No engine, test or training process was stopped, and no search benchmark was started.
