#!/bin/bash
# Quiet-machine NPS A/B (run only when no SPRT is active): TTPrefetch 0/1, 5 alternating runs, N4 bench 8, pinned to core 3.
B=/home/user/bt-tb/build-hp/blackthink; N=/home/user/n4net/A2-mat-h256-scratch.bnn; O=/home/user/nnue-data/nps_prefetch.txt
for i in 1 2 3 4 5; do for p in 0 1; do
  r=$(printf "setoption name EvalFile value $N\nsetoption name TTPrefetch value $p\nbench 8\nquit\n" | taskset -c 3 $B 2>&1 | grep -E "^NPS|Nodes searched" | tr '\n' ' ')
  echo "prefetch=$p $r" >> $O; done; done
echo "nps_prefetch done" >> $O
