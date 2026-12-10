#!/bin/bash
# Owner order 2026-12-10: single SPRTs at 10+0.1 on the speed build, N3 net, claim_draw=False, publishing after each test.
# 1 Futility (independent openings), 2 SEEPrune (independent openings), then CorrHist, HistGravity, Cont, Singular, ProbCut, LmrFrac, Hindsight (main openings). regress (faa6f79) after each.
PY=/home/user/venv-nnue/bin/python; R=/home/user/bt-n3-s5; LD2=/home/user/nnue-data/search-n3-cd0; L=/home/user/strength.log
ENG=/home/user/bt-mg/build/blackthink; NET=/home/user/n3net/n3-best-verified.bnn; RG=/home/user/regress_faa6f79
mkdir -p $LD2; cd $R
declare -A OPTS=( [Futility]="Futility=1" [SEEPrune]="SEEPrune=1" [CorrHist]="CorrHist=1" [HistGravity]="HistGravity=1" [Cont]="HistGravity=1 ContHist=1" [Singular]="Singular=1" [ProbCut]="ProbCut=1" [LmrFrac]="LmrFrac=1" [Hindsight]="Hindsight=1" )
run() { n=$1; shift
  echo "$(date -u +%T) p1 $n $*" >> $L
  $PY tools/search_queue.py --engine $ENG --net $NET --tag SPD --logdir $LD2 --tc 10+0.1 "$@" $n >> $L 2>&1
  o=""; for x in ${OPTS[$n]}; do o="$o --option $x"; done
  [ -f $LD2/SPD_${n}_regress.txt ] || $PY $RG/regress.py --engine $ENG --net $NET --epd $RG/positions.epd --nodes 50000 $o > $LD2/SPD_${n}_regress.txt 2>&1
  /home/user/publish_results.sh "$n"
}
run Futility --openings tools/openings/balanced_8ply_confirm.txt --open-tag confirm
run SEEPrune --openings tools/openings/balanced_8ply_confirm.txt --open-tag confirm
for n in CorrHist HistGravity Cont Singular ProbCut LmrFrac Hindsight; do run $n; done
echo "$(date -u +%T) p1 chain done" >> $L
