#!/bin/bash
# Night chain after the external calibration. usage: night2.sh SCRATCHPAD   (resumable; RESEARCH_ONLY)
# Teacher comparisons with external engines are Ram's (issue 57); nothing here produces training data.
S=$1; H=$(cd "$(dirname "$0")" && pwd); T=$(dirname $H); PY=$S/venv/bin/python; N=$S/night2
export OMP_NUM_THREADS=1
log(){ echo "$(date -u +%T) $*"; }
mkdir -p $N/match
NEW=$S/scale/w/nets/n8000-e8-s1.bnn; N4=$S/oldnets/n4-A2-h256.bnn; WIDE=$S/build-wide/blackthink
eo=(); for o in PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do eo+=(--cand-opt $o --base-opt $o); done
game(){ name=$1; shift; grep -q '^final:' $N/match/$name.log 2>/dev/null && return; log "match $name"; $PY $T/sprt.py "${eo[@]}" --openings $T/openings/balanced_8ply.txt "$@" --pgn $N/match/$name.pgn --state $N/match/$name.jsonl > $N/match/$name.log 2>&1; log "$name $(grep '^final:' $N/match/$name.log || tail -1 $N/match/$name.log)"; }
until grep -q CALIB-DONE $S/calib/calib.log; do sleep 60; done
# 1+2: N4 (strongest older net) and the plain classical evaluation, each against the 8M research net
for k in tc nodes; do
  if [ $k = tc ]; then b="--tc 4+0.04 --concurrency 2 --max-pairs 200 --no-sprt-stop"; else b="--nodes 5000 --concurrency 4 --max-pairs 400 --no-sprt-stop"; fi
  game n4-vs-n8000-$k --candidate $WIDE --baseline $WIDE --cand-opt EvalFile=$N4 --base-opt EvalFile=$NEW $b
  game classical-vs-n8000-$k --candidate $WIDE --baseline $WIDE --cand-opt EvalFile=__none__ --base-opt EvalFile=$NEW $b
done
# 3: external calibration of N4 (same setup and openings as the 8M net)
log "external N4"; bash $H/calib.sh $S $N4 $N/calib-n4 >> $N/calib-n4.log 2>&1
# 4: speed builds (idle machine now)
log "speed builds"; bash $H/pgo.sh $S $NEW > $N/speed.log 2>&1; log "$(tail -5 $N/speed.log | tr '\n' ';')"
# 5: existing but unconfirmed search options on top of MAX-A2, time control, stronger of the two nets
NET=$NEW; grep -q 'Elo +' $N/match/n4-vs-n8000-tc.log && NET=$N4; log "search screens with $(basename $NET)"
for cfg in "litelazy LiteLegal=1 QStaleLazy=1" "probcut ProbCut=1" "nodetm NodeTM=1" "corrpawn CorrHist=1 CorrHistMode=1"; do
  set -- $cfg; name=$1; shift; x=(); for o in "$@"; do x+=(--cand-opt $o); done
  game screen-$name --candidate $WIDE --baseline $WIDE --cand-opt EvalFile=$NET --base-opt EvalFile=$NET "${x[@]}" --tc 4+0.04 --concurrency 3 --max-pairs 800 --elo0 0 --elo1 10
done
log NIGHT2-DONE
