#!/bin/bash
set -euo pipefail
# From exact branch root. Candidate LTO only; C++ sources unchanged.
mkdir -p lto-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -flto -Isrc "${common[@]}" -o lto-rebuild/blackthink
