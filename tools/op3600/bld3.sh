# bld3.sh NAME [NET]: optimised engine with a fresh profile taken with NET (default thr3) and the plain net
cd /c/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/bt-m36; W=$(cd .. && pwd); export PATH=$W/llvm-mingw-20261202-ucrt-x86_64/bin:$PATH; C=$W/gen2-run/n7/operation3600/camp; D=$C/engines/$1; mkdir -p $D/prof; rm -f $D/prof/*.profraw
SRC="src/position.cpp src/movegen.cpp src/eval.cpp src/search.cpp src/see.cpp src/tt.cpp src/uci.cpp src/nnue.cpp src/sha256.cpp src/evaluator.cpp src/main.cpp"
F="-std=c++20 -O3 -DNDEBUG -march=x86-64-v3 -Wall -Wextra -flto -fuse-ld=lld -static -Wl,--stack,67108864"
clang++ $F -fprofile-generate $SRC -o $D/prof/gen.exe 2>&1 | grep -E 'error|warning' -A3 | head -20
for n in ${2:-thr3} cmp-mix; do printf "setoption name EvalFile value $(cygpath -m $C)/engines/$n.bnn\nbench 12\nquit\n" | LLVM_PROFILE_FILE=$(cygpath -m $D)/prof/$n.profraw $W/pytorch-v05-cu132/Scripts/python.exe C:/Users/astad/AppData/Local/Temp/claude/s/350181766245/scratchpad/pin.py $(cygpath -m $D)/prof/gen.exe >/dev/null; done
llvm-profdata merge -weighted-input=3,$(cygpath -m $D)/prof/${2:-thr3}.profraw -weighted-input=1,$(cygpath -m $D)/prof/cmp-mix.profraw -o $(cygpath -m $D)/p.profdata && rm -r $D/prof
clang++ $F -fprofile-use=$(cygpath -m $D)/p.profdata -Wno-profile-instr-unprofiled -Wno-backend-plugin $SRC -o $D/blackthink.exe 2>&1 | grep -E 'error|warning' -A3 | head -20
