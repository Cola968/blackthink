# Blackthink

Blackthink is a C++20 UCI chess engine with a CPU search (iterative deepening, alpha-beta/PVS, quiescence search, move ordering and transposition tables) and NNUE evaluation.

This is a research repository. Development experiments and preliminary results are not an official release or CCRL rating.

## Build and smoke test

CMake 3.20+, a C++20 compiler and Python are required for configuration; selected NNUE tests also require PyTorch, NumPy and python-chess.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
ctest --test-dir build --output-on-failure
```

The CMake targets are `blackthink` (UCI engine), `bt_selfplay` and `perft`. Start `blackthink` and send `uci`, then `isready`, to verify the protocol. For NNUE tests, provide the matching network and check that it was loaded.

## Project map

| Need | Start here |
| --- | --- |
| Source and engine subsystems | [src/README.md](src/README.md) |
| Testing and benchmarks | [tests/README.md](tests/README.md) |
| Python tooling and matches | [tools/README.md](tools/README.md) |
| Orchestration and resource use | [automation/README.md](automation/README.md) |
| Architecture and reports | [Documentation hub](docs/INDEX.md) |
| Exact historical files | [Documentation catalog](docs/FILE-CATALOG.md) |
| Packaging and CCRL readiness | [Release guide](docs/RELEASE.md) |
| Development rules | [AGENTS.md](AGENTS.md) |

The [roadmap](docs/ROADMAP.md) is historical planning context, not a verified list of completed features. A test result must be tied to the exact source, executable, network, settings and opening sample. Local Elo results are not CCRL ratings.

## Distribution

The repository is private; access does not imply redistribution permission. The executable, NNUE weights and third-party dependencies must be reviewed before sharing a tester package.
