#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
base=../../compute-coordinator-20261225/BT-C-001/base; flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc)
for c in eval evaluator movegen nnue position search see sha256 tt uci; do
 g++ "${flags[@]}" -c src/$c.cpp -o build/$c.o
done
ar rcs build/candidate.a build/{eval,evaluator,movegen,nnue,position,search,see,sha256,tt,uci}.o
# Base driver must include original headers due changed TT class size.
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$base/src" driver.cpp "$base/build/libbt.a" -o build/base_driver
g++ "${flags[@]}" driver.cpp build/candidate.a -o build/cand_driver
g++ "${flags[@]}" src/main.cpp build/candidate.a -o build/blackthink
for c in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove; do
 g++ -std=c++20 -O2 -mavx2 -mbmi2 -pthread -Isrc -I"$base/tests" "$base/tests/$c.cpp" build/candidate.a -o "build/$c"
 (cd build; timeout 60 "./$c") > "build/$c.log" 2>&1
 echo "PASS $c"
done
sha256sum build/{base_driver,cand_driver,blackthink,candidate.a}
