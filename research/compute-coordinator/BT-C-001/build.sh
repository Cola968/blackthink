#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
for arm in base candidate; do
 echo "START $arm"
 (
 cd "$arm";mkdir -p build
 for c in position movegen eval search see tt uci nnue sha256 evaluator; do
  g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc -c "src/$c.cpp" -o "build/$c.o"
 done
 ar rcs build/libbt.a build/*.o
 g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc src/main.cpp build/libbt.a -o build/blackthink
 for c in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove; do
  g++ -std=c++20 -O2 -mavx2 -mbmi2 -pthread -Isrc -Itests "tests/$c.cpp" build/libbt.a -o "build/$c"
  (cd build; timeout 180 "./$c") >"build/$c.log" 2>&1
  echo "PASS $arm/$c"
 done
 sha256sum build/blackthink
 )
done
