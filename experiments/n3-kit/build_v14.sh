#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
dir="$1"
flags=(-O3 -march=x86-64-v3 -DNDEBUG -std=c++20 -pthread -I"$dir/src")
g++ "${flags[@]}" "$dir"/src/{main,uci,eval,evaluator,nnue,sha256,position,movegen,search,see,tt}.cpp -o "$dir/blackthink"
g++ "${flags[@]}" test_see.cpp "$dir"/src/{position,movegen,see,eval}.cpp -o "$dir/test_see"
