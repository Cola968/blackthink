# Blackthink

Blackthink is a chess engine research projecton my computer 

**Status:** V0.5.9 

## Technical direction
- C++20 and UCI, with a CPU-only baseline.
- Correct bitboard move generation and reproducible perft tests.
- Iterative deepening, alpha-beta/PVS, quiescence search and transposition tables.
- Efficient NNUE evaluation and CPU parallelism.
- Experimental asynchronous GPU policy inference, enabled only after controlled A/B testing.

hardware: Ryzen 7 5700X, RTX 4070 (12 GB), 32 GB RAM.

See [roadmap](docs/ROADMAP.md) and [contribution instructions](AGENTS.md).
