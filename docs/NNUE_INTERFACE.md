# NNUE interface (design, nothing trained yet)

> **Superseded in part (2026-12-07):** the file format and the first architecture are now defined by `docs/V0.5/CONTRACT.md` (768 features, H = 128, SCReLU, BTNN v1 with SHA-256). This document keeps the Evaluator interface and the test plan.

Scope: prepare the engine so that a first network can be trained and plugged in later. This phase
contains **no neural network, no training, no weights**. Roadmap V0.4 per `docs/ROADMAP.md`: scalar
and SIMD paths must agree exactly.

## Evaluator abstraction
```cpp
struct Evaluator {
  virtual ~Evaluator() = default;
  virtual void reset(const Position&) = 0;             // full refresh (root, setoption, ucinewgame)
  virtual void push(const Position& after, Move m, int captured) = 0;   // after Position::make
  virtual void pop() = 0;                               // before/after Position::unmake
  virtual int  evaluate(const Position&) const = 0;     // centipawns, side to move
};
```
- `ClassicEvaluator` wraps today's `evaluate()` (default, must keep bench/perft unchanged).
- `NnueEvaluator` keeps an accumulator stack indexed by ply; null moves push a copy with sides
  swapped. Search owns one evaluator per thread. UCI option `EvalFile` (string, empty = classic).

## Network file (little-endian)
`magic "BTNN"`, u32 version, u32 architecture id, u32 feature-set id, u32 hidden size, u32 output
buckets, u64 hash of the training data manifest, payload (int16 feature weights, int16 biases,
int8/int16 output weights, int32 output bias), u32 CRC-32 of everything before it.
Loading rejects wrong magic, version, sizes and checksum and falls back to classic with an
`info string` message. Quantization constants are stored in the architecture definition, not
guessed by the loader.

## First architecture (proposal, to be reviewed)
Feature set: (own-king bucket) x (piece colour, type, square) "HalfKP-style", hidden 256 per side,
clipped-ReLU, 1 output, 8 output buckets by piece count. Chosen because it is small enough to train on
one consumer GPU and fast on AVX2; it is a starting point, not a commitment.

## Test plan for the interface (before any network exists)
1. Incremental accumulator == full recomputation on every node of a perft tree (like the Zobrist test).
2. Scalar vs AVX2 evaluation bit-identical on random positions.
3. `ClassicEvaluator` leaves bench and all existing tests unchanged (zero-regression refactor).
4. Corrupted/short/foreign network files are rejected without crash (fuzz-style test).

## Data and licensing
Training data must be self-generated (self-play / search labels) or have a documented licence
(AGENTS.md); no third-party network weights or datasets without checking terms. Never start
training or GPU-heavy jobs without the owner's go-ahead.
