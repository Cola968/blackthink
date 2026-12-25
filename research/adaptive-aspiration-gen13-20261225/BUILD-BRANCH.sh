#!/bin/bash
set -euo pipefail
# branch root: actual own adaptive patch on pinned MAX-A2.
mkdir -p asp-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc "${common[@]}" -o asp-rebuild/blackthink
# UCI AdaptiveAspiration=1; default0. Exact Gen13 SHA in README.
