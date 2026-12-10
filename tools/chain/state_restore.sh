#!/bin/bash
# Auto-resume step 1: pull the state branch and restore every state file that is missing or shorter locally
# (e.g. after the VM disk was lost). Never overwrites a longer local state.
LD=${LD:-/home/user/nnue-data/search-n4-cd0}; W=/home/user/bt-state; mkdir -p $LD
cd $W 2>/dev/null || exit 0
git fetch -q origin claude/n4-state 2>/dev/null && git reset -q --hard FETCH_HEAD 2>/dev/null
for f in n4/*.jsonl; do [ -f "$f" ] || continue
  b=$(basename $f); loc=$LD/$b
  if [ ! -f "$loc" ] || [ $(wc -l < "$f") -gt $(wc -l < "$loc") ]; then cp "$f" "$loc"; c=n4/${b%.jsonl}.cfg.json; [ -f $c ] && cp $c $loc.cfg.json; echo "restored $b"; fi
done
exit 0
