#!/bin/bash
# Data pool for the scaling study (resumable). usage: gen.sh WORKDIR ENGINE BT_SELFPLAY GAMES
# Odd step 3, 2,000-node classical teacher; chunks of 25,000 games with their own seeds so partial pools are usable.
set -e
R=$1; E=$2; SP=$3; G=$4; T=$(cd "$(dirname "$0")/.." && pwd); PY=${PY:-python3}; C=$(git -C "$T" rev-parse HEAD); export OMP_NUM_THREADS=1
for i in $(seq 0 $((G / 25000 - 1))); do
  Ci=$C; [ -f $R/g$i/config.json ] && Ci=$(sed 's/.*"source_commit":"\([0-9a-f]*\)".*/\1/' $R/g$i/config.json)   # a resumed chunk keeps the commit it started with
  [ -f $R/g$i.done ] || { echo "$(date +%T) gen $i"; $PY $T/nnue_datagen_native.py --engine $E --native $SP --source-commit $Ci --out $R/g$i --games 25000 --seed $((2026122400 + i)) --nodes 2000 --sample-every 3 --workers 4 > $R/g$i.log 2>&1; touch $R/g$i.done; }
  [ -f $R/pool$i.btd ] || { echo "$(date +%T) pack $i"; rm -rf $R/ex$i; $PY $T/nnue_data.py export --source $R/g$i --out $R/ex$i --workers 4 --validation-percent 1 > $R/ex$i.log 2>&1; $PY $T/research_scaling/pool.py $R/ex$i $R/pool$i.btd $((i * 25000)); [ $i = 0 ] || rm -rf $R/ex$i; rm -rf $R/g$i/games; }   # ex0 (with FENs) is kept for teacher relabelling
  echo "$(date +%T) chunk $i done"
done
echo GEN-DONE
