#!/bin/bash
set -euo pipefail
# branch root: actual exact QExistReuse research option (default off).
mkdir -p qexist-rebuild
common=(src/eval.cpp src/evaluator.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp src/main.cpp)
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc "${common[@]}" -o qexist-rebuild/blackthink
# UCI QExistReuse=1, QStaleLazy=0; original option OFF by default.
