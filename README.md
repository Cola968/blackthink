# Blackthink

Blackthink is a chess engine research project designed to explore hybrid CPU/GPU search on consumer hardware.

**Status:** Pre-alpha / V0.1 foundations. No measured Elo or playing-strength claim yet.

## Technical direction
- C++20 and UCI, with a CPU-only baseline.
- Correct bitboard move generation and reproducible perft tests.
- Iterative deepening, alpha-beta/PVS, quiescence search and transposition tables.
- Efficient NNUE evaluation and CPU parallelism.
- Experimental asynchronous GPU policy inference, enabled only after controlled A/B testing.

Target development hardware: Ryzen 7 5700X, RTX 4070 (12 GB), 32 GB RAM. The long-term research ambition is competitive play at the highest engine level; it is not a performance guarantee.

See [roadmap](docs/ROADMAP.md), [contribution instructions](AGENTS.md), and [independent validation](docs/VALIDATION.md).
