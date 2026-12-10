#!/bin/bash
# Reproducible NPS: baseline (S5 build) vs speed build (movegen-speed), 7 alternating runs of bench 8 (classical) and bench 6 with N3. Runs only when no SPRT/profile job is active (stage of the chain).
O=/home/user/nnue-data/search-n3/NPS_idle_speed.txt
[ -f $O ] && grep -q "^done" $O && exit 0
A=/home/user/bt-n3-s5/build/blackthink; B=/home/user/bt-mg/build/blackthink; NET=/home/user/n3net/n3-best-verified.bnn
{ echo "idle NPS $(date -u +%FT%TZ) cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)"; 
for i in 1 2 3 4 5 6 7; do
  for w in "A $A" "B $B"; do set -- $w
    c=$($2 bench 8 | grep -E "^(Nodes|NPS)" | tr '\n' ' '); n=$($2 bench 6 $NET | grep -E "^(Nodes|NPS)" | tr '\n' ' ')
    echo "run $i $1 classical: $c | N3: $n"
  done
done; echo done; } >> $O
