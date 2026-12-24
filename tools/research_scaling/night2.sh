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
# 1: recovered historical nets (private branch dot/recovered-gen13-mirror-20261224, SHA-256 verified): which is stronger under time control
R13=$S/recovered/gen13-c0.bnn; R7=$S/recovered/n7a-mirror-seed1.bnn
game n7a-vs-gen13-tc --candidate $WIDE --baseline $WIDE --cand-opt EvalFile=$R7 --base-opt EvalFile=$R13 --tc 4+0.04 --concurrency 3 --max-pairs 400 --no-sprt-stop
BEST=$R13; grep -q 'Elo +' $N/match/n7a-vs-gen13-tc.log && BEST=$R7
# 2: external calibration of the stronger one (same references and openings as the 8M net)
log "external $(basename $BEST)"; bash $H/calib.sh $S $BEST $N/calib-best >> $N/calib-best.log 2>&1
OTHER=$R7; [ $BEST = $R7 ] && OTHER=$R13
log "external $(basename $OTHER)"; bash $H/calib.sh $S $OTHER $N/calib-other >> $N/calib-other.log 2>&1
# 3: how far the research nets, N4 and the classical evaluation are from it
for pair in "n4 $N4" "n8000 $NEW" "classical __none__"; do set -- $pair
  game $1-vs-best --candidate $WIDE --baseline $WIDE --cand-opt EvalFile=$2 --base-opt EvalFile=$BEST --tc 4+0.04 --concurrency 3 --max-pairs 150 --no-sprt-stop
done
# 4: speed builds (idle machine now)
log "speed builds"; bash $H/pgo.sh $S $BEST > $N/speed.log 2>&1; log "$(tail -5 $N/speed.log | tr '\n' ';')"
# 5: existing but unconfirmed search options on top of MAX-A2, time control, stronger of the two nets
NET=$BEST; log "search screens with $(basename $NET)"
for cfg in "litelazy LiteLegal=1 QStaleLazy=1" "probcut ProbCut=1" "nodetm NodeTM=1" "corrpawn CorrHist=1 CorrHistMode=1"; do
  set -- $cfg; name=$1; shift; x=(); for o in "$@"; do x+=(--cand-opt $o); done
  game screen-$name --candidate $WIDE --baseline $WIDE --cand-opt EvalFile=$NET --base-opt EvalFile=$NET "${x[@]}" --tc 4+0.04 --concurrency 3 --max-pairs 800 --elo0 0 --elo1 10
done
log NIGHT2-DONE
