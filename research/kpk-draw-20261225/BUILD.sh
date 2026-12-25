#!/usr/bin/env bash
# Run from any path after checkout of the private branch.
set -euo pipefail
cd "$(dirname "$0")"
g++ -std=c++20 -O3 -Wall -Wextra -o kpk kpk.cpp
./kpk table.bin
python gen_bitmap.py
cd ../..
mkdir -p build-kpk-draw
cd build-kpk-draw
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I../src)
for t in position movegen eval see tt uci sha256 evaluator main nnue; do
 g++ "${flags[@]}" -c ../src/$t.cpp -o $t.o
done
g++ "${flags[@]}" -c ../src/search.cpp -o search-off.o
g++ "${flags[@]}" -DBT_RESEARCH_KPK_DRAW -c ../src/search.cpp -o search-on.o
for m in off on; do
 g++ "${flags[@]}" {position,movegen,eval}.o search-$m.o {see,tt,uci,sha256,evaluator,main,nnue}.o -o blackthink-$m
done
sha256sum blackthink-off blackthink-on
