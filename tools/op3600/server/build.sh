#!/bin/bash
# Linux build of the generator (needs only g++ or clang++). build.sh SRC_DIR OUT [MARCH]
set -e; cd "$1"; CXX=${CXX:-$(command -v clang++ || command -v g++)}
$CXX -std=c++20 -DBT_TREE_PICK -O3 -DNDEBUG -march=${3:-x86-64-v3} -flto -pthread -static src/position.cpp src/movegen.cpp src/eval.cpp src/search.cpp src/see.cpp src/tt.cpp src/nnue.cpp src/sha256.cpp src/evaluator.cpp src/gen_main.cpp -o "$2"
sha256sum "$2"; $CXX --version | head -1
