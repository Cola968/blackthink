#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
b=../../compute-coordinator-20261225/BT-C-001/base
flags=(-std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread)
common=(eval evaluator movegen nnue position search see sha256 tt uci)
for v in off on;do
 mkdir -p "build/$v"; mode=0; [[ "$v" == on ]] && mode=1
 objs=();for name in "${common[@]}";do g++ "${flags[@]}" -DBT_RESEARCH_FUSED_FIRST_PICK="$mode" -Isrc -c "src/$name.cpp" -o "build/$v/$name.o";objs+=("build/$v/$name.o");done
 ar rcs "build/$v/libbt.a" "${objs[@]}"
 g++ "${flags[@]}" -Isrc driver.cpp "build/$v/libbt.a" -o "build/$v/driver"
 g++ "${flags[@]}" -Isrc src/main.cpp "build/$v/libbt.a" -o "build/$v/blackthink"
 if [[ "$v" == on ]];then
  for t in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove;do g++ "${flags[@]}" -Isrc -Itests "tests/$t.cpp" "build/$v/libbt.a" -o "build/$v/$t"; (cd "build/$v"; timeout 90 "./$t") > "build/$v/$t.log" 2>&1; echo "PASS $t";done
 fi
done
g++ "${flags[@]}" -I"$b/src" driver.cpp "$b/build/libbt.a" -o build/base_driver
sha256sum build/{base_driver,off/driver,on/driver,off/blackthink,on/blackthink}
