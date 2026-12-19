# Blackthink N6 v0.6 Preview — private candidate

Blackthink is an independently developed UCI chess-engine research project. This branch prepares a **private, unreleased preview candidate** based on N6 with the H512-A10W network and Singular Extensions enabled by default.

**Readiness:** the integrated QA branch has not yet been built or runtime-tested. Do not distribute or use it as an approved release. It has no official CCRL or Lichess rating. Existing local game results are time-control-specific and do not establish an official rating.

## Candidate defaults

The source currently advertises these defaults:

- Hash: 16 MB
- Threads: 1
- Move Overhead: 30 ms
- Ponder: false
- EvalFile: empty; the packaged executable is intended to load an adjacent `blackthink.bnn`
- OwnBook: false
- EvalMode: nnue
- Singular: 1

The final package must carry its own verified UCI transcript, source commit, binary/network SHA-256 values, build flags, and test manifest. Use only the options recorded for that exact package.

## Search and evaluation

The N6 candidate uses iterative deepening, negamax alpha-beta/PVS, aspiration windows, a transposition table, null-move and reverse-futility pruning, late-move reductions, quiescence search, SEE pruning, and singular extensions. Evaluation uses the project H512 NNUE. Experimental options remain governed by their exact UCI defaults; do not assume an unmeasured option improves strength.

## UCI

The engine implements the standard commands `uci`, `isready`, `ucinewgame`, `setoption`, `position`, `go`, `stop`, `ponderhit`, and `quit`. The candidate also exposes diagnostic commands such as `eval`, `perft N`, and `bench N`. Full UCI/runtime acceptance for this integration branch is still pending.

## Build and installation

Do not use the generic CMake command as evidence that the final AVX2/Zen 3 PGO package has passed. Follow the build instructions and manifest shipped with the exact qualified package. Linux instructions remain unavailable until a real Linux build and runtime dependency audit pass.

Draft setup notes and the current gate checklist are in [docs/V0.6](docs/V0.6/PREVIEW-READINESS-2026-12-19.md). The installation draft is not final until it matches the tested package.

## Rating and licensing

No absolute Elo claim is made. Local external-calibration summaries currently have an unresolved 600-game accounting gap and cannot support an official rating. No CCRL submission has been made.

The project source license remains undecided, and network/runtime provenance still needs final audit. Public redistribution is blocked until the owner resolves these items.
