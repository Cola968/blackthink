#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
b=../../compute-coordinator-20261225/BT-C-001/base
obj=();for name in eval evaluator movegen position search see sha256 tt uci;do obj+=("build/$name.o");done
obj+=(build/nnue-B.o)
flags=(-std=c++20 -O2 -mavx2 -mbmi2 -pthread -I"$b/src" -I"$b/tests")
for c in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove; do
 g++ "${flags[@]}" "$b/tests/$c.cpp" "${obj[@]}" -o "build/$c"
 (cd build; timeout 60 "./$c") > "build/$c.log" 2>&1
 echo "PASS $c"
done
g++ "${flags[@]}" "$b/src/main.cpp" "${obj[@]}" -o build/blackthink-RESEARCH-fuse
python ../home-return/uci_smoke.py build/blackthink-RESEARCH-fuse ../../gen17-recovery/gen13-c0.bnn 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96 > build/UCI-SMOKE.json
cat build/UCI-SMOKE.json
