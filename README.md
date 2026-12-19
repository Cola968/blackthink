# Blackthink

Blackthink is a UCI chess engine written in C++20. It searches on the CPU using iterative deepening and alpha-beta search. An NNUE network evaluates positions.

## Running a test build

For Windows builds that ship with a network, extract the archive and keep `blackthink.bnn` next to `blackthink.exe`. Select the executable in a UCI-compatible chess GUI. Use the network supplied with that build: swapping it changes the engine you are testing.

To check the connection from a terminal, start the engine and send `uci`. Wait for `uciok`, then send `isready` and wait for `readyok`. Check the startup messages for network warnings before starting a match.

## Development

The [roadmap](docs/ROADMAP.md) describes the original milestones, not the contents of the latest build. See [development guidelines](AGENTS.md) for the testing and benchmarking conventions used in this repository.
