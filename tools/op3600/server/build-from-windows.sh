# builds the three static Linux programs from Windows with the same compiler and profile as the Windows versions
W=/c/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work; WW=$(cygpath -m $W); export PATH=$W/llvm-mingw-20261202-ucrt-x86_64/bin:$PATH; C=$WW/gen2-run/n7/operation3600/camp; R=$WW/linux-sysroot; mkdir -p $C/server/package; cd $W/bt-eff
G=$R/usr/lib/gcc/x86_64-linux-gnu/15
COM="src/position.cpp src/movegen.cpp src/eval.cpp src/search.cpp src/see.cpp src/tt.cpp src/nnue.cpp src/sha256.cpp src/evaluator.cpp"
b(){ o=$1; shift; clang++ --target=x86_64-linux-gnu --sysroot=$R --gcc-install-dir=$G -stdlib=libstdc++ -rtlib=libgcc -unwindlib=libgcc -std=c++20 -O3 -DNDEBUG -march=x86-64-v3 -flto -fuse-ld=lld -static -pthread -Wl,-z,stack-size=67108864 -fprofile-use=$C/engines/n13/p.profdata -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date -Wno-backend-plugin "$@" $COM -o $C/server/package/$o 2>&1 | grep -E 'error|undefined|cannot|not found' -A2 | head -12; }
b $1 $2 $3 $4
