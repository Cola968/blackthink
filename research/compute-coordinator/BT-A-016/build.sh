#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
BASE=../BT-C-001/base; SRC=$BASE/src
python prepare.py
F=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$SRC")
for m in 0 1 2 3;do
  mkdir -p "build/m$m"
  flags=(); [[ "$m" == 0 ]] || flags+=("-DBT_RESEARCH_AFFINE_MODE=$m")
  g++ "${F[@]}" "${flags[@]}" -c build/nnue.candidate.cpp -o "build/m$m/nnue.o"
  cp "$BASE/build/libbt.a" "build/m$m/libbt.a"
  ar rcs "build/m$m/libbt.a" "build/m$m/nnue.o"
  test "$(ar t "build/m$m/libbt.a" | grep -c '^nnue.o$')" -eq 1
  g++ "${F[@]}" ../BT-A-009/parity.cpp "build/m$m/libbt.a" -o "build/m$m/parity"
  g++ "${F[@]}" edge.cpp "build/m$m/libbt.a" -o "build/m$m/edge"
  "build/m$m/edge" "$m" | tee "build/m$m/edge.log"
  sha256sum "build/m$m/nnue.o" "build/m$m/parity" "build/m$m/edge" > "build/m$m/hashes.txt"
done
# Invalid mode must not compile. No engine binary is built for transformed modes.
if g++ "${F[@]}" -DBT_RESEARCH_AFFINE_MODE=4 -c build/nnue.candidate.cpp -o build/bad.o >build/invalid-mode.log 2>&1;then echo INVALID MODE ACCEPTED;exit 1;fi
grep -q 'Invalid BT_RESEARCH_AFFINE_MODE' build/invalid-mode.log
g++ "${F[@]}" ../BT-C-003/driver.cpp "build/m0/libbt.a" -o build/m0/search_driver
g++ "${F[@]}" ../BT-C-003/driver.cpp "$BASE/build/libbt.a" -o build/base_driver
g++ "${F[@]}" "$SRC/main.cpp" "build/m0/libbt.a" -o build/m0/blackthink
for c in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove; do
  g++ -std=c++20 -O2 -mavx2 -mbmi2 -pthread -I"$SRC" -I"$BASE/tests" "$BASE/tests/$c.cpp" build/m0/libbt.a -o "build/m0/$c"
  (cd build/m0;timeout 60 "./$c") > "build/m0/$c.log" 2>&1
  echo "REGRESSION PASS $c"
done
# Default-OFF object from same compiler flags should be byte-identical (file symbol path may differ).
g++ "${F[@]}" -c "$SRC/nnue.cpp" -o build/base_nnue.o
sha256sum build/base_nnue.o build/m0/nnue.o build/base_driver build/m0/search_driver
