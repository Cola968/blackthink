#!/bin/bash
set -euo pipefail
# From exact candidate checkout root. Supply existing Gen13 BNN.
NET=$(realpath "${1:?path to Gen13-c0.bnn}")
test "$(sha256sum "$NET"|cut -d' ' -f1)" = 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96
R=research/capture-lmr-safe
mkdir -p "$R"/build "$R"/red
git show 39f631be163c849088ffe4aa9b77fdf59b7fd0fe:src/search.hpp > "$R"/red/search.hpp
if g++ -std=c++20 -I"$R"/red -Isrc tests/test_capture_lmr_safe.cpp -o "$R"/build/test_capture_lmr_safe.red > "$R"/RED.log 2>&1; then echo 'FAIL expected RED'; exit 1;fi
grep -q 'capture_lmr_safe.*not.*declared' "$R"/RED.log || { cat "$R"/RED.log; exit 1; }
g++ -std=c++20 -Isrc tests/test_capture_lmr_safe.cpp -o "$R"/build/test_capture_lmr_safe
"$R"/build/test_capture_lmr_safe
echo 'GREEN'
for c in position movegen eval search see tt uci nnue sha256 evaluator; do
 g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc -c "src/$c.cpp" -o "$R"/build/"$c.o" &
 if (( $(jobs -pr | wc -l) >= 2 )); then wait -n; fi
done
wait
ar rcs "$R"/build/libbt.a "$R"/build/*.o
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc src/main.cpp "$R"/build/libbt.a -o "$R"/build/blackthink
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -Isrc "$R"/paired.cpp "$R"/build/libbt.a -o "$R"/build/paired
for c in test_perft test_search test_uci test_n6_correctness test_nnue_kb test_nnue_mirror test_tt_halfmove; do
 g++ -std=c++20 -O2 -mavx2 -mbmi2 -pthread -Isrc -Itests "tests/$c.cpp" "$R"/build/libbt.a -o "$R"/build/"$c"
 (cd "$R"/build; timeout 60 "./$c") > "$R"/build/"$c.log" 2>&1
 echo "PASS $c"
done
test "$(sha256sum "$R"/openings.tsv|cut -d' ' -f1)" = f1a4c8feb5ec99c68444df2b4f82b5e647fe2cfc96208a995ca9ee1b5ce371f5
mkdir -p "$R"/base/build
git archive 39f631be163c849088ffe4aa9b77fdf59b7fd0fe src | tar -x -C "$R"/base
for c in position movegen eval search see tt uci nnue sha256 evaluator; do
 g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$R"/base/src -c "$R"/base/src/"$c.cpp" -o "$R"/base/build/"$c.o" &
 if (( $(jobs -pr | wc -l) >= 2 )); then wait -n; fi
done
wait
ar rcs "$R"/base/build/libbt.a "$R"/base/build/*.o
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$R"/base/src "$R"/base/src/main.cpp "$R"/base/build/libbt.a -o "$R"/base/build/blackthink
python3 "$R"/parity.py "$NET"
cd "$R"
sha256sum build/paired build/blackthink openings.tsv "$NET" > SHA256SUMS
for i in 0 1; do build/paired "worker-$i" 64 20000 300 openings.tsv "$NET" "$i" 2 > "worker-$i.log" 2>&1 & pids[$i]=$!;done
rc=0; for p in "${pids[@]}"; do wait "$p" || rc=1; done
if ((rc)); then echo 'MATCH FAILED';exit 1;fi
echo 'MATCH CHILDREN ALL EXIT 0'
