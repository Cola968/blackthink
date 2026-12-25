#!/bin/bash
set -euo pipefail
# branch root: actual own conservative safe RFP discount, default off.
mkdir -p rfp-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc "${common[@]}" -o rfp-rebuild/blackthink
# UCI RFPSafeDiscount=1 while RFPImp=0; original option off by default.
