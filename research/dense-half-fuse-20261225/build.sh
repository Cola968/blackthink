#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
b=../../compute-coordinator-20261225/BT-C-001/base/src
src=();for name in eval evaluator movegen position search see sha256 tt uci;do src+=("$b/$name.cpp");done
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$b")
g++ "${flags[@]}" -c "$b/nnue.cpp" -o build/nnue-A.o
g++ "${flags[@]}" -DBT_DENSE_FUSE_HALVES -c nnue-fused.cpp -o build/nnue-B.o
for name in eval evaluator movegen position search see sha256 tt uci;do g++ "${flags[@]}" -c "$b/$name.cpp" -o build/$name.o;done
obj=();for name in eval evaluator movegen position search see sha256 tt uci;do obj+=("build/$name.o");done
for arm in A B; do
 g++ "${flags[@]}" driver.cpp "${obj[@]}" build/nnue-$arm.o -o build/$arm
 g++ "${flags[@]}" kernel.cpp "${obj[@]}" build/nnue-$arm.o -o build/kernel-$arm
done
sha256sum build/{A,B,kernel-A,kernel-B}
