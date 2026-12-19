# Changelog

## 0.6.0 (provisional label, staging candidate; binary SHA-256 af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6)
Source: branch `claude/n6-v06-rc2-ttfix` commit 7b4b47f (parent 32cb04b, RC2; parent b071194 RC1-preview; RC1 base 4d00a04).
* Network: **A11W** (`blackthink.bnn`, SHA-256 `dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734`), self-play trained, replaces earlier nets. In an internal exclusive match (same binary, both with singular extensions) A11W scored +32.5 Elo [+16.6, +48.6] (95 %, 300 pairs, 10+0.1) against its predecessor A10W — relative, local, not a rating.
* Search: singular extensions enabled by default (`Singular=1`).
* Fix: network autoload failure (missing/invalid `blackthink.bnn`) is no longer silent; a warning is printed once at the first `isready`.
* Fix: a mate score read from the transposition table is not used for a cutoff if the mating line would end at/after the 100-half-move (50-move) boundary.
* Build: clang 23.1.7 (llvm-mingw 20261202, UCRT), `-std=c++20 -O3 -DNDEBUG -static -pthread`, 64 MiB stack, no timestamp; two builds are bit-identical.
* Unchanged: `id name Blackthink 0.4`, UCI option set (58 options), defaults other than `Singular`.
This list covers only the changes relevant to the frozen candidate. Pass/fail results of the release tests are in `CCRL-READINESS.md`; none are final until the owner approves.
