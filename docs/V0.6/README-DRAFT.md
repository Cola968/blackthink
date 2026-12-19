# Blackthink N6 v0.6 Preview (draft — not released)

Blackthink is an independently developed UCI chess engine research project. This private preview candidate uses the H512-A10W neural network and enables Singular Extensions by default. It has no official CCRL or Lichess rating. The local external gauntlet is not an official rating and is still being reconciled.

## Package contents

The eventual Windows package is expected to contain `blackthink.exe`, `blackthink.bnn`, build metadata, SHA-256 sums, UCI transcript, changelog and installation notes. Keep the network beside the executable unless you explicitly set `EvalFile`.

**Current gate:** the integrated QA branch has not yet been built or runtime-tested. Do not distribute this draft.

## UCI defaults declared by the candidate source

- Hash: 16 MB
- Threads: 1
- Move Overhead: 30 ms
- Ponder: false
- EvalFile: empty UCI value; package autoload logic searches for the adjacent `blackthink.bnn`
- OwnBook: false
- EvalMode: nnue
- Singular: 1
- Experimental search options otherwise default to the values declared by `src/uci.cpp`; do not change them for tournament use without validation.

Common commands: `uci`, `isready`, `ucinewgame`, `position`, `go`, `stop`, `ponderhit`, `quit`.

## Build and verification

Follow the final `BUILD.txt` and manifest shipped with the eventual candidate. The existing generic Windows build and the planned Zen-3/AVX2 PGO build are different binaries; only the hash-bound final build can be called qualified. Linux support remains NOT RUN until a real Linux build passes.

## Rating and license

No absolute Elo claim is made. External local comparisons are time-control-specific and do not replace CCRL evaluation. Public redistribution remains blocked until the project owner chooses a source license and the NNUE/runtime provenance review is complete.
