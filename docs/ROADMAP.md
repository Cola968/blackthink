# Blackthink development roadmap

| Stage | Deliverable | Acceptance gate |
|---|---|---|
| V0.1 | Board representation, FEN, legal move generation, make/unmake | Reference perft suites and state round-trip checks pass |
| V0.2 | UCI, basic evaluation and alpha-beta search | Legal moves, mate/draw handling and successful test games |
| V0.3 | Iterative deepening, PVS, TT, move ordering and pruning | Reproducible matches show a benefit over V0.2 |
| V0.4 | NNUE, quantization and AVX2 | Scalar/SIMD agreement; independent match results |
| V0.5 | Parallel search, time management, tablebase integration | Correctness and scaling benchmarks |
| V0.6 | Optional GPU policy network | Isolated inference latency and accuracy measurements |
| V0.7 | Asynchronous CPU/GPU hybrid search | CPU-only vs hybrid at equal wall-clock time, same hardware, paired openings |
| V1.0 | Stable release | Documented builds, regression tests, reproducible rating estimate |

## First task
Implement V0.1 with CMake, automated unit tests and a perft executable. Validate initial position node counts: depth 1 = 20, 2 = 400, 3 = 8902, 4 = 197281, 5 = 4865609. Add independent positions covering castling, en passant and promotions. Do not start NNUE training or GPU inference until the core is verified.

## Testing philosophy
Correctness precedes performance. Compare each proposed search change against a frozen baseline with fixed conditions and paired openings. Record negative results. Use confidence intervals or SPRT where appropriate. Absolute Elo is rating-pool dependent.
