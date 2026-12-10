#!/bin/bash
# Replication stage: every candidate whose 3+0.03 SPRT ended H1 is repeated on the confirm opening set, then at 10+0.1. Restart-safe (finished logs are skipped).
PY=/home/user/venv-nnue/bin/python; D=/home/user/bt-n3-s4; LD=/home/user/nnue-data/search-n3; L=/home/user/strength.log
NET=/home/user/n3net/n3-best-verified.bnn
cd $D
for f in $LD/N3_*_3p0.03.txt; do
  grep -q "^verdict: H1" "$f" || continue
  n=$(basename "$f" _3p0.03.txt); n=${n#N3_}
  echo "$(date -u +%T) confirm $n" >> $L
  $PY tools/search_queue.py --engine $D/build/blackthink --net $NET --tag N3 --logdir $LD --tc 3+0.03 --openings tools/openings/balanced_8ply_confirm.txt --open-tag confirm $n >> $L 2>&1
  $PY tools/search_queue.py --engine $D/build/blackthink --net $NET --tag N3 --logdir $LD --tc 10+0.1 $n >> $L 2>&1
done
echo "$(date -u +%T) confirm stage done" >> $L
