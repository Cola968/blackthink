#!/bin/bash
set -euo pipefail
# branch root: same pinned MAX sources plus default-off verified-material-NMP.
mkdir -p nmp-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc "${common[@]}" -o nmp-rebuild/blackthink
# UCI VerifiedMaterialNMP=1 (research only), default0; diagnostic counters opt-in compile -DBT_RESEARCH_NMP_DIAG=1.
