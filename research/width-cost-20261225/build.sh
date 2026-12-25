#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc); objs=()
for t in eval evaluator movegen nnue position search see sha256 tt uci;do g++ "${flags[@]}" -c "src/$t.cpp" -o "build/$t.o";objs+=("build/$t.o");done
ar rcs build/libbt.a "${objs[@]}"
g++ "${flags[@]}" src/main.cpp build/libbt.a -o build/blackthink
g++ "${flags[@]}" driver.cpp build/libbt.a -o build/wide_driver
base=../../compute-coordinator-20261225/BT-C-001/base
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$base/src" driver.cpp "$base/build/libbt.a" -o build/base_driver
for t in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove;do g++ "${flags[@]}" -Itests "tests/$t.cpp" build/libbt.a -o "build/$t"; (cd build; timeout 90 "./$t") > "build/$t.log" 2>&1; echo "PASS $t";done
