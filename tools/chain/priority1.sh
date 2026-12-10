#!/bin/bash
# Priority 1 (owner request 2026-12-10): CorrHist, Cont (HistGravity+ContHist), Singular, ProbCut, strictly one after the other,
# on the speed build (claude/movegen-speed, 1245520 docs), N3 net, 10+0.1, claim_draw off. After each: tactical regression set with the same options.
# Restart-safe: finished SPRT logs are skipped; regress results are kept in the log dir.
PY=/home/user/venv-nnue/bin/python; D=/home/user/bt-n3-s4; R=/home/user/bt-n3-s5; LD=/home/user/nnue-data/search-n3; L=/home/user/strength.log
ENG=/home/user/bt-mg/build/blackthink; NET=/home/user/n3net/n3-best-verified.bnn
declare -A OPTS=( [CorrHist]="CorrHist=1" [Cont]="HistGravity=1 ContHist=1" [Singular]="Singular=1" [ProbCut]="ProbCut=1" )
cd $D
for n in CorrHist Cont Singular ProbCut; do
  echo "$(date -u +%T) priority1 $n" >> $L
  $PY tools/search_queue.py --engine $ENG --net $NET --tag SPD --logdir $LD --tc 10+0.1 $n >> $L 2>&1
  o=""; for x in ${OPTS[$n]}; do o="$o --option $x"; done
  [ -f $LD/SPD_${n}_regress.txt ] || $PY $R/tools/regress.py --engine $ENG --net $NET --nodes 50000 $o > $LD/SPD_${n}_regress.txt 2>&1
done
echo "$(date -u +%T) priority1 done" >> $L
