#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
base=../../compute-coordinator-20261225/BT-A-018/package/source
common=../lmr-frac-gen13
net=../../gen17-recovery/gen13-c0.bnn
[[ $(sha256sum "$net" | cut -d' ' -f1) == 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96 ]]
mkdir -p build
for source in {eval,evaluator,movegen,nnue,position,see,sha256}.{cpp,hpp} types.hpp; do cmp -s "$base/src/$source" "$common/src/$source"; done
sha256sum "$common"/build/{eval,evaluator,movegen,nnue,position,see,sha256}.o "$net" > build/inputs.sha256
flags=(-std=c++20 -O2 -mavx2 -mbmi2 -pthread)
g++ "${flags[@]}" -DAG03_BASELINE -I"$base/src" tests/test_qtt_keep_deep.cpp "$base/src/tt.cpp" -o build/baseline_stream
./build/baseline_stream > build/baseline.log
g++ "${flags[@]}" -DBT_AG03_QTT_DIAG -Isrc -I"$base/src" -c src/tt.cpp -o build/tt.o
g++ "${flags[@]}" -DBT_AG03_QTT_DIAG -Isrc -I"$base/src" -c src/search.cpp -o build/search.o
g++ "${flags[@]}" -DBT_AG03_QTT_DIAG -Isrc -I"$base/src" tests/test_qtt_keep_deep.cpp build/{tt,search}.o "$common"/build/{eval,evaluator,movegen,nnue,position,see,sha256}.o -o build/test_qtt
# Compile-only UCI source; no new engine binary, matches or timings.
g++ "${flags[@]}" -Isrc -I"$base/src" -fsyntax-only src/uci.cpp
./build/test_qtt "$net" > build/test.log
diff <(grep '^OFF_stream_digest' build/baseline.log) <(grep '^OFF_stream_digest' build/test.log)
echo "PASS: exact baseline OFF TT stream; actual seeded Gen13 qsearch and UCI syntax. Not a game or timing test."
cat build/test.log
