#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
b=../../compute-coordinator-20261225/BT-C-001/base
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -flto -I"$b/src")
objs=();mkdir -p build/uci
for name in eval evaluator movegen nnue position search see sha256 tt uci;do g++ "${flags[@]}" -c "$b/src/$name.cpp" -o "build/uci/$name.o";objs+=("build/uci/$name.o");done
ar rcs build/uci/libbt.a "${objs[@]}"
g++ "${flags[@]}" "$b/src/main.cpp" build/uci/libbt.a -o build/uci/blackthink
for t in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove;do g++ "${flags[@]}" -I"$b/tests" "$b/tests/$t.cpp" build/uci/libbt.a -o "build/uci/$t"; (cd build/uci; timeout 90 "./$t") > "build/uci/$t.log" 2>&1; echo "PASS $t";done
sha256sum build/uci/blackthink
