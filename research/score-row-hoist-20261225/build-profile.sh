#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc -pg -g)
for s in position movegen eval search see tt sha256 evaluator nnue; do
 g++ "${flags[@]}" -c src/$s.cpp -o profile/$s.o
done
g++ "${flags[@]}" driver.cpp profile/*.o -o profile/driver
sha256sum profile/driver
