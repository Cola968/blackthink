#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base="$(realpath "$1")"
net="$(realpath "$2")"
test "$(git -C "$base" rev-parse HEAD)" = 39f631be163c849088ffe4aa9b77fdf59b7fd0fe
test "$(sha256sum "$base/src/see.cpp" | cut -d' ' -f1)" = e3aa276e87c4a05572494e186d79c32f29621fef8fe3bb8c20767befb1dd7e98
test "$(sha256sum "$net" | cut -d' ' -f1)" = 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96
mkdir -p remote-build
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$base/src")
objs=()
for name in position movegen eval search tt uci sha256 evaluator nnue; do
 g++ "${flags[@]}" -c "$base/src/$name.cpp" -o "remote-build/$name.o"
 objs+=("remote-build/$name.o")
done
for arm in A B; do
 def=(); [[ "$arm" = B ]] && def=(-DBT_SEE_PIN_RAY_FAST=1)
 g++ "${flags[@]}" "${def[@]}" -c see-pin-ray-fast.cpp -o "remote-build/see-$arm.o"
 g++ "${flags[@]}" driver.cpp "${objs[@]}" "remote-build/see-$arm.o" -o "remote-build/$arm"
done
sha256sum remote-build/{A,B}
