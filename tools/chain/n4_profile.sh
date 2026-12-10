#!/bin/bash
# Instruction-level profile (callgrind) of the A1 / A2 / A2+Finny search at H128 to explain the measured 8% NPS loss; machine otherwise idle.
B=/home/user/bt-n4; L=/home/user/n4profile.log; cd $B
grep -q "^profile done" $L 2>/dev/null && exit 0
cmake -S . -B build-prof -DCMAKE_BUILD_TYPE=RelWithDebInfo >> $L 2>&1; cmake --build build-prof -j1 --target bench_nnue_a2 >> $L 2>&1
echo "callgrind start $(date -u +%T)" >> $L; valgrind --tool=callgrind --callgrind-out-file=/home/user/callgrind.out ./build-prof/bench_nnue_a2 2 >> $L 2>&1
callgrind_annotate /home/user/callgrind.out 2>/dev/null | head -n 45 | cut -c1-170 >> $L
mkdir -p docs/test-logs/v0.5/n4; cp $L docs/test-logs/v0.5/n4/a2-profile.txt; git add docs/test-logs/v0.5/n4/a2-profile.txt; git commit -q -m "N4: callgrind profile of A1/A2 search" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"; git push -q origin claude/n4-dev >> $L 2>&1
echo "profile done" >> $L
