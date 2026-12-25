#!/bin/bash
set -euo pipefail
# branch root, same pinned MAX sources plus default-off counters.
mkdir -p pc-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc "${common[@]}" -o pc-rebuild/blackthink
# UCI ProbCut=1 existing optional candidate (default0); diagnostic build optionally -DBT_RESEARCH_PC_DIAG=1.
