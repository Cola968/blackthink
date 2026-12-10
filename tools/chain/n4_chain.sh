#!/bin/bash
# N4 reference campaign (owner 2026-12-10): single SPRTs at 10+0.1, N4 net, claim_draw=False, speed release candidate, publish after each test.
PY=/home/user/venv-nnue/bin/python; R=/home/user/bt-n3-s5; LD2=/home/user/nnue-data/search-n4-cd0; L=/home/user/strength.log
ENG=/home/user/bt-n4speed/build/blackthink; NET=/home/user/n4net/A2-mat-h256-scratch.bnn; RG=/home/user/regress_faa6f79
[ "$(sha256sum $NET | cut -d' ' -f1)" = f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1 ] || { echo "N4 hash mismatch" >> $L; exit 1; }
mkdir -p $LD2; cd $R
declare -A OPTS=( [Futility]="Futility=1" [SEEPrune]="SEEPrune=1" [CorrHist]="CorrHist=1" [Cont]="HistGravity=1 ContHist=1" [Singular]="Singular=1" [ProbCut]="ProbCut=1" [HistGravity]="HistGravity=1" [LmrFrac]="LmrFrac=1" [Hindsight]="Hindsight=1" ["NodeTM=1"]="NodeTM=1" ["LazyLegal=1"]="LazyLegal=1" )
run() { n=$1
  echo "$(date -u +%T) n4 $n" >> $L
  $PY tools/search_queue.py --engine $ENG --net $NET --tag N4 --logdir $LD2 --tc 10+0.1 $n >> $L 2>&1
  o=""; for x in ${OPTS[$n]}; do o="$o --option $x"; done
  [ -f $LD2/N4_${n}_regress.txt ] || $PY $RG/regress.py --engine $ENG --net $NET --epd $RG/positions.epd --nodes 50000 $o > $LD2/N4_${n}_regress.txt 2>&1
  /home/user/publish_results.sh "N4 $n" N4
}
ENG=/home/user/bt-ll/build/blackthink
run "LazyLegal=1"
ENG=/home/user/bt-n4speed/build/blackthink
for n in Futility SEEPrune CorrHist Cont Singular ProbCut; do run $n; done
ENG=/home/user/bt-tm/build/blackthink
run "NodeTM=1"
ENG=/home/user/bt-n4speed/build/blackthink
for n in HistGravity LmrFrac Hindsight; do run $n; done
echo "$(date -u +%T) n4 chain done" >> $L
