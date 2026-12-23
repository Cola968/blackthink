#!/bin/bash
# Sampling experiment, resumable: every finished stage is skipped on rerun.  usage: run.sh WORKDIR ENGINE BT_SELFPLAY
set -e
R=$1; E=$2; SP=$3; T=$(cd "$(dirname "$0")/.." && pwd); ROOT=$(cd "$T/.." && pwd); PY=${PY:-python3}; C=$(git -C "$ROOT" rev-parse HEAD)
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
stamp(){ echo "$(date +%T) $*"; }
gen(){ [ -f $R/$1.done ] || { stamp gen $1; $PY $T/nnue_datagen_native.py --engine $E --native $SP --source-commit $C --out $R/$1 --games $2 --seed $3 --nodes $4 --sample-every 1 --workers 4 > $R/$1.log 2>&1; touch $R/$1.done; }; }
exp(){ [ -f $R/$1/manifest.json ] || { stamp export $1; rm -rf $R/$1; $PY $T/nnue_data.py export --source $R/$2 --out $R/$1 --workers 4 --validation-percent 1 > $R/$1.log 2>&1; }; }
gen g-train 10000 2026122311 2000; gen g-val 500 2026122312 30000
exp ex-train g-train; exp ex-val g-val
[ -f $R/packs/arms.json ] || { stamp arms; $PY $T/research_sampling/build_arms.py $R/ex-train $R/ex-val $R/packs $ROOT/docs/holdout/20261223; }
train(){ # name pack seed extra...
  local n=$1 p=$2 s=$3; shift 3
  [ -f $R/nets/$n-s$s.bnn ] && return
  stamp train $n-s$s; rm -rf $R/runs/$n-s$s
  $PY $T/nnue_train.py --pack $R/packs/$p --out $R/runs/$n-s$s --hidden 128 --arch 1 --qat --wdl-lambda 0 --seed $s --epochs 20 --batch 1024 --lr 1e-3 --lr-final-ratio 0.1 "$@" > $R/runs/$n-s$s.log 2>&1
  $PY $T/nnue_export.py --run $R/runs/$n-s$s --pack $R/packs/$p --out $R/nets/$n-s$s.bnn --report $R/nets/$n-s$s.json --fast-validation >> $R/runs/$n-s$s.log 2>&1
}
mkdir -p $R/runs $R/nets
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
for s in 1 2 3; do train A A $s --allow-single-colour; train B B $s; train C C $s; done
# lineage (N1 -> N2 pattern): warm start from a single-colour net (D) against warm start from a balanced net of the same age (E)
for s in 1 2 3; do o=$((s % 3 + 1)); train D B $s --init-checkpoint $R/runs/A-s$o/checkpoint.pt; train E B $s --init-checkpoint $R/runs/B-s$o/checkpoint.pt; train F B $s --init-checkpoint $R/runs/C-s$o/checkpoint.pt; done
[ -f $R/eval.json ] || { stamp eval; $PY $T/research_sampling/eval_by_side.py $R/packs/B/validation-000.btd $R/eval.json $R/nets/*.bnn; }
export OMP_NUM_THREADS=1
match(){ # cand base seed
  local n=$1-vs-$2-s$3
  grep -q '^final:' $R/match/$n.log 2>/dev/null && return
  stamp match $n
  $PY $T/sprt.py --candidate $E --baseline $E --cand-opt EvalFile=$R/nets/$1-s$3.bnn --base-opt EvalFile=$R/nets/$2-s$3.bnn --openings $T/openings/balanced_8ply.txt --nodes 5000 --concurrency 4 --max-pairs 300 --no-sprt-stop --state $R/match/$n.jsonl > $R/match/$n.log 2>&1
}
mkdir -p $R/match
for s in 1 2 3; do match A B $s; match C B $s; match D E $s; match D F $s; done
stamp DONE
