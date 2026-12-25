#!/bin/bash
set -euo pipefail
# Execute from branch root. Original reference is the pinned base commit above.
mkdir -p lazy-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc "${common[@]}" -o lazy-rebuild/blackthink
# UCI: setoption name LazyAccumulator value true (off by default)
