# Blackthink

Blackthink is a chess engine research project designed to explore hybrid CPU/GPU search on consumer hardware.

**Status:** Pre-alpha / V0.4 release candidate (UCI engine, classical evaluation). Strength is only stated as *relative* Elo differences between Blackthink builds with 95 % intervals (see `docs/V0.4/FINAL-REPORT.md`); there is no absolute or CCRL-calibrated Elo, and no official CCRL rating.

## Technical direction
- C++20 and UCI, with a CPU-only baseline.
- Correct bitboard move generation and reproducible perft tests.
- Iterative deepening, alpha-beta/PVS, quiescence search and transposition tables.
- Efficient NNUE evaluation and CPU parallelism.
- Experimental asynchronous GPU policy inference, enabled only after controlled A/B testing.

Target development hardware: Ryzen 7 5700X, RTX 4070 (12 GB), 32 GB RAM. The long-term research ambition is competitive play at the highest engine level; it is not a performance guarantee.

## Build and run
```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
./build/blackthink              # UCI engine (point your GUI at this binary)
./build/blackthink bench 5      # fixed-depth node count on a built-in position set
./build/perft 5 [fen]           # perft with per-move breakdown
```
Supported UCI commands: `uci`, `isready`, `ucinewgame`, `setoption` (`Move Overhead`, `Ponder`),
`position startpos|fen ... [moves ...]`, `go` (`wtime btime winc binc movestogo depth nodes movetime
mate infinite ponder searchmoves`), `stop`, `ponderhit`, `quit`. Debug helpers: `d`, `eval`,
`perft N`, `bench N`.

## Engine (V0.4 release candidate)
- Board: mailbox + bitboards, Zobrist hashing, legal move generation (perft-verified).
- Search: iterative deepening, negamax alpha-beta with PVS, aspiration windows, transposition table, null-move
  pruning, late move reductions, reverse futility pruning, quiescence search (captures/promotions,
  SEE-pruned losing captures, all evasions when in check), check extension, mate-distance pruning.
- Move ordering: previous best root move, MVV-LVA, promotions, two killer moves, history heuristic with gravity and malus.
- Rules: checkmate/stalemate, 50-move rule, repetition (in-search repetition or genuine threefold
  with game history), insufficient material (K vs K, K+minor vs K).
- Evaluation: tapered material + piece-square tables generated from simple hand-written rules.
- Time: soft/hard limits from clock, increment and movestogo; Move Overhead; pondering.

## Tests
```sh
tools/run_tests.sh docs/test-logs/latest   # unit tests (Release, ASan/UBSan, TSan) + bench
tools/match.py --engine1 build/blackthink --engine2 /path/to/engine --games 10 --tc 10+0.1
```
`tools/match.py` (needs `python-chess`) plays complete games over UCI, validates every move and
tracks clocks. It is a functional test, not a rating tool. Logs for each version live in
`docs/test-logs/`.

See [roadmap](docs/ROADMAP.md) and [contribution instructions](AGENTS.md).
