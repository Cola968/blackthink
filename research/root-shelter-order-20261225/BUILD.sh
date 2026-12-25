#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base=../../compute-coordinator-20261225/BT-A-018/package
src="$base/source/src"
# fresh build from pinned common source; no main/Champion changes. One compile job.
mkdir -p objects
for s in position movegen eval see tt uci sha256 evaluator main nnue; do
  g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$src" -c "$src/$s.cpp" -o "objects/$s.o"
done
for mode in 0 1; do
  g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$src" -DBT_RESEARCH_ROOT_SHELTER_ORDER=$mode -c search.cpp -o "search-$mode.o"
  g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread objects/*.o "search-$mode.o" -o "blackthink-$mode"
done
