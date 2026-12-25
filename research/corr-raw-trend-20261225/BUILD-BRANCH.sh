#!/bin/bash
set -euo pipefail
# branch root: unchanged base source except search.cpp raw trend opt-in.
mkdir -p corr-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
for mode in 0 1;do g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc -DBT_RESEARCH_RAW_CORR_TREND="$mode" "${common[@]}" -o "corr-rebuild/blackthink-$mode";done
