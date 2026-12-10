#!/bin/bash
# Quiet-machine NPS and node parity with the verified N4 net: Codex engine c3faecf (A) vs speed release candidate claude/n4-speed-rc (B).
O=/home/user/nnue-data/search-n3-cd0/NPS_idle_n4.txt
[ -f $O ] && grep -q "^done" $O && exit 0
A=/home/user/bt-c3f/build/blackthink; B=/home/user/bt-n4speed/build/blackthink; NET=/home/user/n4net/A2-mat-h256-scratch.bnn
{ echo "idle NPS N4 $(date -u +%FT%TZ) net sha $(sha256sum $NET | cut -c1-16)";
for i in 1 2 3 4 5 6 7; do
  for w in "A $A" "B $B"; do set -- $w
    echo "run $i $1: $($2 bench 8 $NET | grep -E '^(Nodes|NPS)' | tr '\n' ' ') | scalar: $($2 bench 8 $NET scalar | grep -E '^(Nodes|NPS)' | tr '\n' ' ')"
  done
done; echo done; } >> $O
