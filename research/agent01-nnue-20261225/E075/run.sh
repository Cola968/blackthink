#!/bin/bash
set -eu
A=day25-expansion/agent01-nnue
R=$A/RESEARCH-ONLY-E075-runs
export PYTHONPATH=$PWD/day25-expansion/true20k-pilot-preflight/deps:$PWD/gen17-night/deps:$PWD/gen17-pipeline-audit-20261225/tools
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for seed in 79 83; do
  pids=()
  for rank in rank0 rank025; do
    D=$R/seed${seed}-${rank}; w=0; [[ $rank == rank0 ]] || w=.25
    avail=$(df --output=avail -B1 . | tail -1)
    [[ $avail -ge 2147483648 ]] || exit 23
    python -u "$A/nnue_train_rank.py" --pack day25-expansion/fresh80k/RESEARCH-ONLY-E070-pack-80000 --out "$D/trainer" --hidden 512 --arch 2 --bucket-scheme 1 --qat --wdl-lambda 0 --seed "$seed" --device cpu --threads 1 --batch 128 --epochs 16 --lr 3e-5 --lr-final-ratio .1 --checkpoint-every 23 --log-every 23 --stop-after-steps 368 --init-checkpoint day25-expansion/true20k-pilot-preflight/warmstart-check/start.pt --rank-lease-receipt "$A/rank-leases-r2/seed${seed}-${rank}.json" --rank-weight "$w" >"$D/TRAIN.log" 2>&1 &
    pid=$!; pids+=("$pid"); echo "$(date -u +%FT%TZ) $seed $rank PID=$pid available=$avail" | tee -a "$R/STATUS"
  done
  failed=0
  for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
  echo "$(date -u +%FT%TZ) $seed done failed=$failed" | tee -a "$R/STATUS"
  [[ $failed == 0 ]] || exit 24
done
