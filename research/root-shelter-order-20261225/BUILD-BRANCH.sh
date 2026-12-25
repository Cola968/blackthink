#!/usr/bin/env bash
set -euo pipefail
# run at private branch checkout root; builds separately, never changes main.
mkdir -p root-shelter-rebuild
common=(src/position.cpp src/movegen.cpp src/eval.cpp src/search.cpp src/see.cpp src/tt.cpp src/uci.cpp src/sha256.cpp src/evaluator.cpp src/main.cpp src/nnue.cpp)
for mode in 0 1; do
  g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc -DBT_RESEARCH_ROOT_SHELTER_ORDER="$mode" "${common[@]}" -o "root-shelter-rebuild/blackthink-$mode"
done
# explicitly set EvalFile to verified unchanged Gen13 c0 BNN (SHA in SCREEN-REPORT.json).
