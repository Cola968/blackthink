#!/bin/bash
# Build the S3 search-options engine, verify "all off == V0.4" (bench), run the SPRT queue on N3: S3 first (new techniques), then S2, then S (parameters).
PY=/home/user/venv-nnue/bin/python; D=/home/user/bt-n3-s4; LD=/home/user/nnue-data/search-n3; W=/home/user/bt-n3-search; L=/home/user/strength.log
NET=/home/user/n3net/n3-best-verified.bnn
[ "$(sha256sum $NET | cut -d' ' -f1)" = ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e ] || { echo "N3 hash mismatch" >> $L; exit 1; }
cd $D && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release >> $L 2>&1 && cmake --build build -j4 --target blackthink test_search test_uci test_perft >> $L 2>&1; echo "dev build EXIT=$?" >> $L
echo "bench (all options off): $(printf 'bench 5\nquit\n' | ./build/blackthink | grep -E 'Nodes searched')  expected 55472" >> $L
grep -q "55472" <<< "$(printf 'bench 5\nquit\n' | ./build/blackthink | grep -E 'Nodes searched')" || { echo "BENCH MISMATCH - abort" >> $L; exit 1; }
./build/test_search >> $L 2>&1; echo "test_search EXIT=$?" >> $L; ./build/test_uci >> $L 2>&1; echo "test_uci EXIT=$?" >> $L; ./build/test_perft >> $L 2>&1; echo "test_perft EXIT=$?" >> $L
git add src/search.hpp src/search.cpp src/uci.cpp tools/search_queue.py; git commit -q -m "S4 build" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" 2>/dev/null; git push -q -u origin claude/search-n3-se >> $L 2>&1
publish(){ mkdir -p $W/docs/test-logs/v0.5/search-n3; cp $LD/*.txt $LD/*.state.jsonl $W/docs/test-logs/v0.5/search-n3/ 2>/dev/null
  cd $W && git add docs/test-logs/v0.5/search-n3 && git commit -q -m "N3 search re-test logs: $1" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"; git push -q -u origin claude/n3-search-retest >> $L 2>&1; cd $D; }
for g in S3 S4 S2 S; do
  echo "$(date -u +%T) BEGIN group $g" >> $L
  $PY tools/search_queue.py --engine $D/build/blackthink --net $NET --tag N3 --logdir $LD --tc 3+0.03 $g >> $L 2>&1
  echo "$(date -u +%T) END group $g" >> $L; /home/user/confirm.sh; publish "group $g"
done
echo "strength chain done" >> $L
