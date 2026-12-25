#!/bin/bash
set -euo pipefail
# branch root: pinned MAX-A2 plus minimal FirstPickFuse implementation
mkdir -p fused-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
for mode in 0 1;do g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc -DBT_RESEARCH_FUSED_FIRST_PICK="$mode" "${common[@]}" -o "fused-rebuild/blackthink-$mode";done
