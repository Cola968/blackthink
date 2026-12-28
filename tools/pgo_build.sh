#!/bin/bash
# Profile-guided engine build. usage: pgo_build.sh <out dir> <net.bnn> [source dir]
set -e
S=${3:-$(cd "$(dirname "$0")/.." && pwd)}; O=$1; N=$(cygpath -m "$2"); W=$(cd "$S/.." && pwd); export PATH=$W/llvm-mingw-20261202-ucrt-x86_64/bin:$PATH
mkdir -p "$O"; SRC="$S/src/position.cpp $S/src/movegen.cpp $S/src/eval.cpp $S/src/search.cpp $S/src/see.cpp $S/src/tt.cpp $S/src/uci.cpp $S/src/nnue.cpp $S/src/sha256.cpp $S/src/evaluator.cpp"
F="-std=c++20 -O3 -DNDEBUG -march=x86-64-v3 -flto -fuse-ld=lld -static -Wl,--stack,67108864"
clang++ $F -fprofile-generate="$(cygpath -m "$O")/prof" $SRC "$S/src/main.cpp" -o "$O/gen.exe"
rm -rf "$O/prof"; printf 'setoption name EvalFile value %s\nsetoption name Hash value 64\nbench 14\n' "$N" | "$O/gen.exe" | tail -3
llvm-profdata merge -output="$O/p.profdata" "$O"/prof/*.profraw
clang++ $F -fprofile-use="$(cygpath -m "$O")/p.profdata" $SRC "$S/src/main.cpp" -o "$O/blackthink.exe"
clang++ $F -fprofile-use="$(cygpath -m "$O")/p.profdata" -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date $SRC "$S/src/selfplay_main.cpp" -o "$O/bt_selfplay.exe"
rm -rf "$O/gen.exe" "$O/prof"; printf 'setoption name EvalFile value %s\nsetoption name Hash value 64\nbench 14\n' "$N" | "$O/blackthink.exe" | tail -3
clang++ $F -fprofile-use="$(cygpath -m "$O")/p.profdata" -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date $SRC "$S/src/spsa_main.cpp" -o "$O/bt_spsa.exe"
clang++ $F -fprofile-use="$(cygpath -m "$O")/p.profdata" -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date $SRC "$S/src/gen_main.cpp" -o "$O/bt_gen.exe"
