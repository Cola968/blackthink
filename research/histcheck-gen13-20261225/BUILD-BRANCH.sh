#!/bin/bash
set -euo pipefail
# branch root: actual own earlier HistPruneCheck default OFF prototype.
mkdir -p histcheck-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc "${common[@]}" -o histcheck-rebuild/blackthink
# UCI HistPruneCheck=1, HistPrune=1 (research only).
