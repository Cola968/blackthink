#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build-rook-race
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc)
for t in position movegen eval see tt uci sha256 evaluator main nnue; do
 g++ "${flags[@]}" -c src/$t.cpp -o build-rook-race/$t.o
done
g++ "${flags[@]}" -c src/search.cpp -o build-rook-race/search-off.o
g++ "${flags[@]}" -DBT_RESEARCH_ROOK_RACE -c src/search.cpp -o build-rook-race/search-on.o
for m in off on; do
 g++ "${flags[@]}" build-rook-race/{position,movegen,eval}.o build-rook-race/search-$m.o build-rook-race/{see,tt,uci,sha256,evaluator,main,nnue}.o -o build-rook-race/blackthink-$m
done
sha256sum build-rook-race/blackthink-{off,on}
