#!/bin/bash
# N4 reference campaign (owner order 2026-12-10, N3 experiments stopped): single paired SPRTs at 10+0.1, verified N4 H256 net, claim_draw=False, no Syzygy (none in the engine),
# one binary for all options (claude/n4-test-bed, all options default off), publish after each test. LazyLegal runs first on its own build.
PY=/home/user/venv-nnue/bin/python; R=/home/user/bt-n3-s5; LD2=/home/user/nnue-data/search-n4-cd0; L=/home/user/strength.log
ENG=/home/user/bt-ll/build/blackthink; NET=/home/user/n4net/A2-mat-h256-scratch.bnn; RG=/home/user/regress_faa6f79
[ "$(sha256sum $NET | cut -d' ' -f1)" = f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1 ] || { echo "N4 hash mismatch" >> $L; exit 1; }
mkdir -p $LD2; cd $R
declare -A OPTS=( [Futility]="Futility=1" [SEEPrune]="SEEPrune=1" [CorrHist]="CorrHist=1" [Cont]="HistGravity=1 ContHist=1" [Singular]="Singular=1" [ProbCut]="ProbCut=1" ["LazyLegal=1"]="LazyLegal=1" ["HistGravity=1"]="HistGravity=1" ["HistPrune=1"]="HistPrune=1" ["SeeOrder=1"]="SeeOrder=1" ["QDelta=1"]="QDelta=1" ["PostLMR=1"]="PostLMR=1" ["PostLMR=2"]="PostLMR=2" ["NodeTM=1"]="NodeTM=1" [HistGravity]="HistGravity=1" [LmrFrac]="LmrFrac=1" [Hindsight]="Hindsight=1" )
run() { n=$1
  echo "$(date -u +%T) n4 $n" >> $L
  $PY tools/search_queue.py --engine $ENG --net $NET --tag N4 --logdir $LD2 --tc 10+0.1 $n >> $L 2>&1
  o=""; for x in ${OPTS[$n]}; do o="$o --option $x"; done
  [ -f $LD2/N4_${n}_regress.txt ] || $PY $RG/regress.py --engine $ENG --net $NET --epd $RG/positions.epd --nodes 50000 $o > $LD2/N4_${n}_regress.txt 2>&1
  /home/user/publish_results.sh "N4 $n" N4
}
run "LazyLegal=1"
ENG=/home/user/bt-tb/build/blackthink
for n in Futility CorrHist "HistGravity=1" Cont "QDelta=1" SEEPrune Singular ProbCut "PostLMR=1" "PostLMR=2" "NodeTM=1"; do run "$n"; done
ENG=/home/user/bt-tb/build-hp/blackthink; run "HistPrune=1"; run "SeeOrder=1"
[ -f nnue-data/nps_prefetch.txt ] && grep -q "nps_prefetch done" nnue-data/nps_prefetch.txt || ./nps_prefetch.sh
echo "$(date -u +%T) n4 chain done (round 1; combination of winners and CorrExcl/CorrMinor/Cont4/double singular follow manually)" >> $L
