#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
b=../../compute-coordinator-20261225/BT-C-001/base/src
src=();for name in eval evaluator movegen nnue position search see sha256 tt uci;do src+=("$b/$name.cpp");done
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$b")
g++ "${flags[@]}" driver.cpp "${src[@]}" -o build/A
g++ "${flags[@]}" -flto driver.cpp "${src[@]}" -o build/B
sha256sum build/A build/B
g++ --version | head -1
