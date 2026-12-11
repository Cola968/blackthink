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
