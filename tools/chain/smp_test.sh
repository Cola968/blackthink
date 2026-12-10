#!/bin/bash
# Lazy SMP strength: Threads=2 vs Threads=1 at equal wall time (10+0.1), same net, same binary. Concurrency 1 so a game uses 3 of the 4 vCPUs.
# Threads=4 and 8 oversubscribe this 4-vCPU VM and are NOT measured here (they need the owner's 8-core machine).
PY=/home/user/venv-nnue/bin/python; B=/home/user/bt-smp; LD=/home/user/nnue-data/search-n3; L=/home/user/strength.log
NET=/home/user/n3net/n3-best-verified.bnn
[ -f $LD/SMP2_vs_1_10p0.1.txt ] && grep -q "^verdict:" $LD/SMP2_vs_1_10p0.1.txt && exit 0
cd $B && echo "$(date -u +%T) SMP 2 vs 1 start" >> $L
$PY tools/sprt.py --candidate $B/build/blackthink --baseline $B/build/blackthink --state $LD/SMP2_vs_1_10p0.1.state.jsonl --pgn $LD/SMP2_vs_1_10p0.1.pgn \
  --concurrency 1 --min-pairs 30 --max-pairs 200 --openings tools/openings/balanced_8ply.txt --elo0 0 --elo1 10 --tc 10+0.1 \
  --cand-opt EvalFile=$NET --base-opt EvalFile=$NET --cand-opt Threads=2 >> $LD/SMP2_vs_1_10p0.1.txt 2>&1
echo "$(date -u +%T) SMP 2 vs 1 end" >> $L
