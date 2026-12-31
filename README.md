# Blackthink

Blackthink is an experimental chess engine research project focused on efficient search, neural network evaluation, and self-play training.

**Development status:** Active research and development.

## Technical direction

- C++20 and the Universal Chess Interface (UCI).
- Bitboard move generation with reproducible perft tests.
- Iterative deepening, alpha-beta/PVS, quiescence search, and transposition tables.
- Efficient NNUE evaluation and CPU parallelism.
- Experimental GPU policy inference, subject to controlled testing.

## Research goals

The project aims to improve playing strength through self-generated training data, neural network research, and reproducible engine matches. Its current long-term target is 3600 CCRL Blitz Elo; this is a goal, not an official rating.

Experimental results are distinguished from independently established ratings.

## Repository status

The default branch contains project documentation. Engine development and experiments take place on separate branches; a public release package is not yet available. The project license has not yet been selected.

## Documentation

- [Development roadmap](docs/ROADMAP.md)
- [Contribution and development guidelines](AGENTS.md)

## Development environment

AMD Ryzen 7 5700X, NVIDIA RTX 4070 (12 GB), and 32 GB RAM.

Development includes AI-assisted research and engineering.
