#!/usr/bin/env bash
# Rebuild private package on Linux or MSYS2 UCRT64; original distributed files are never overwritten.
set -euo pipefail
cd "$(dirname "$0")"
platform=${1:-linux}; compiler=${CXX:-g++}
command -v "$compiler" >/dev/null || { echo 'Missing GCC C++20 compiler (g++). See README.' >&2;exit 2; }
target=$("$compiler" -dumpmachine);echo "Compiler target: $target";"$compiler" --version | head -1
case "$platform" in
 linux) [[ "$target" == x86_64*linux* ]] || { echo 'Linux x86_64 compiler required.' >&2;exit 2; };out=rebuilt-linux;ext=;link=();;
 windows) [[ "$target" == x86_64*w64*mingw32* ]] || { echo 'Windows x64 MinGW-w64 compiler required; open MSYS2 UCRT64, not Linux/WSL.' >&2;exit 2; };out=rebuilt-windows;ext=.exe;link=(-static -static-libgcc -static-libstdc++);;
 *) echo 'Usage: bash BUILD.sh linux|windows' >&2;exit 2;;
esac
# Explicit files: no selfplay/perft mains, no extra source, no defaults changed.
mkdir -p "$out/.objects"
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isource/src)
common=(position movegen eval search see tt uci sha256 evaluator main)
objects=()
for stem in "${common[@]}"; do
 obj="$out/.objects/$stem.o";"$compiler" "${flags[@]}" -c "source/src/$stem.cpp" -o "$obj";objects+=("$obj")
done
for mode in 0 1 2 3; do
 obj="$out/.objects/nnue-mode$mode.o"
 if [[ "$mode" == 0 ]];then
  "$compiler" "${flags[@]}" -c source/src/nnue.cpp -o "$obj"
 else
  "$compiler" "${flags[@]}" "-DBT_RESEARCH_AFFINE_MODE=$mode" -c source/src/nnue-affine-research.cpp -o "$obj"
 fi
 "$compiler" "${flags[@]}" "${link[@]}" "${objects[@]}" "$obj" -o "$out/.objects/blackthink-mode$mode$ext"
done
names=(00-REFERENCE-MAX-A2-Gen13 01-RESEARCH-A016-B500-S1-inverse 02-RESEARCH-A016-B500-S2-inverse 03-RESEARCH-A016-Gen13-scale-offset 04-RESEARCH-A016-Gen13-offset-only)
modes=(0 1 1 2 3)
for i in "${!names[@]}";do
 d="$out/${names[$i]}";mkdir -p "$d";cp "$out/.objects/blackthink-mode${modes[$i]}$ext" "$d/blackthink$ext";cp "engines/${names[$i]}/blackthink.bnn" "$d/blackthink.bnn";cp "engines/${names[$i]}/UCI-PROFILE.txt" "$d/UCI-PROFILE.txt"
 echo "Built $d/blackthink$ext"
done
printf '%s\n' "Rebuilt executables: $out. Smoke: python SMOKE.py --engines $out --rebuilt"
