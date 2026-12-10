#!/bin/bash
# Windows release build with MSYS2 / MinGW-w64 (run in the "MSYS2 UCRT64" or "MINGW64" shell).
#   pacman -S --needed mingw-w64-ucrt-x86_64-gcc make
#   tools/windows/build_release.sh [version]
# The binary links libstdc++, libgcc and winpthread statically: it needs no MinGW DLLs next to it.
# AVX2 kernels are selected at run time (function target attributes + CPU check), so one .exe runs on any x86-64 CPU.
# STATUS: written on Linux, NOT yet built or run on Windows (no MinGW/Windows machine was available to the author).
set -euo pipefail
VER="${1:-dev}"
cd "$(dirname "$0")/../.."
OUT="release/blackthink-${VER}-win64"
mkdir -p "$OUT"
g++ -O3 -std=c++20 -DNDEBUG -pthread -static -static-libgcc -static-libstdc++ -Isrc \
  src/main.cpp src/position.cpp src/movegen.cpp src/eval.cpp src/search.cpp src/see.cpp src/tt.cpp \
  src/uci.cpp src/nnue.cpp src/sha256.cpp src/evaluator.cpp -o "$OUT/blackthink.exe"
# dependency check: only Windows system DLLs may appear
if command -v objdump >/dev/null; then
  echo "DLL imports:"; objdump -p "$OUT/blackthink.exe" | grep "DLL Name" | sort -u
fi
"$OUT/blackthink.exe" bench 5 | tee "$OUT/bench5.txt" | tail -3   # expect "Nodes searched: 55472"
cp README.md "$OUT/" 2>/dev/null || true
echo "Built $OUT/blackthink.exe (nets are loaded with: setoption name EvalFile value <path>)"
