#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
SRC=../BT-C-001/base/src
F=../BT-A-007/fixtures.local.tsv
# Pinned exact remote C++ source copies are described in SOURCE-RECEIPT.json, no protected dataset copied here.
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -I"$SRC" parity.cpp ../BT-C-001/base/build/libbt.a -o max_parity
g++ -std=c++20 -O3 -DNDEBUG -mavx2 -mbmi2 -pthread -DCLAUDE_A2 -Ipinned-claude parity.cpp pinned-claude/nnue.cpp pinned-claude/position.cpp pinned-claude/sha256.cpp -o claude_parity
printf 'BUILD EXIT=0\n' > BUILD.log
declare -A nets=( [gen13]=../../gen17-recovery/gen13-c0.bnn [b500-s1]=../BT-A-007/b500-s1.bnn [b500-s2]=../BT-A-007/b500-s2.bnn [deep80-s1]=../BT-A-004/deep80-s1.bnn [deep80-s2]=../BT-A-004/deep80-s2.bnn [n7a]=../../gen17-recovery/n7a-mirror-seed1.bnn )
for n in gen13 b500-s1 b500-s2 deep80-s1 deep80-s2 n7a; do ./max_parity "$F" "${nets[$n]}" "MAX-$n.local.tsv"; if [ "$n" != n7a ]; then ./claude_parity "$F" "${nets[$n]}" "CLAUDE-$n.local.tsv"; cmp "MAX-$n.local.tsv" "CLAUDE-$n.local.tsv"; fi; done
set +e; ./claude_parity "$F" "${nets[n7a]}" CLAUDE-n7a.local.tsv > CLAUDE-A3-NEGATIVE.log 2>&1; rc=$?; set -e; echo "CLAUDE A3 expected rejection exit=$rc" | tee -a CLAUDE-A3-NEGATIVE.log; test "$rc" -eq 3
PYTHONPATH=../../gen17-night/deps python audit.py
