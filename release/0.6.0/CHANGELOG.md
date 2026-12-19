# Changelog

## 0.6.0 (binary SHA-256 @EXE_SHA256@)
Source: commit `@SOURCE_COMMIT@` on branch `claude/n6-v060-release` (parents: 7b4b47f TT mate-boundary fix, 32cb04b RC2 net-load warning, b071194 RC1-preview, RC1 base 4d00a04).
* Network: **A11W** (`blackthink.bnn`, SHA-256 `dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734`), self-play trained, replaces earlier nets. In an internal exclusive match (same binary, both with singular extensions) A11W scored +32.5 Elo [+16.6, +48.6] (95 %, 300 pairs, 10+0.1) against its predecessor A10W — relative, local, not a rating.
* Search: singular extensions enabled by default (`Singular=1`).
* Fix: network autoload failure (missing/invalid `blackthink.bnn`) is no longer silent; a warning is printed once at the first `isready`.
* Fix: a mate score read from the transposition table is not used for a cutoff if the mating line would end at/after the 100-half-move (50-move) boundary.
* Build: clang 23.1.7 (llvm-mingw 20261202, UCRT), `-std=c++20 -O3 -DNDEBUG -static -pthread`, 64 MiB stack, no timestamp; two builds are bit-identical.
* UCI `id name` now reads `Blackthink 0.6.0` (previously `Blackthink 0.4`). Search, evaluation, network format, time management and all option defaults other than `Singular` are unchanged; the 58-option set is unchanged.
This list covers only the changes relevant to the frozen candidate. Pass/fail results of the release tests are in `CCRL-READINESS.md`; none are final until the owner approves.
