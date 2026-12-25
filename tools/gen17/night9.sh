#!/bin/bash
# Pre-registered confirmation of deep80 (screen +16 [+5,+28]): both seeds against unchanged Gen13, fresh openings (new random seed),
# 4+0.04, 400 pairs per seed, no early stop. Success only if the combined 95 % interval over all 800 pairs lies above zero.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
export OMP_NUM_THREADS=1
op=$E/confirm-deep80-openings.txt
[ -s $op ] || $PY $T/research_scaling/calib_openings.py $S/build-wide/blackthink $T/../docs/holdout/20261223 800 $op "$S/scale/pool2*.btd" 2026122590 || { log OPENINGS-FAILED; exit 1; }
split -l 400 -d $op $op.
for s in 1 2; do
  o=(); for x in PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do o+=(--cand-opt $x --base-opt $x); done
  $PY $T/sprt.py --candidate $S/build-wide/blackthink --baseline $S/build-wide/blackthink "${o[@]}" --cand-opt EvalFile=$W/nets/deep80-s$s.bnn --base-opt EvalFile=$W/nets/gen13-s1.bnn --openings $op.0$((s-1)) --tc 4+0.04 --concurrency 3 --max-pairs 400 --no-sprt-stop --pgn $E/confirm-deep80-s$s.pgn --state $E/confirm-deep80-s$s.jsonl > $E/confirm-deep80-s$s.log 2>&1
  log "seed $s $(grep '^final:' $E/confirm-deep80-s$s.log || tail -2 $E/confirm-deep80-s$s.log)"
done
$PY - <<PY
import json, math
p=[]
for s in (1,2):
    for l in open('$E/confirm-deep80-s%d.jsonl'%s): p.append(sum(json.loads(l)['game_points'])/2)
n=len(p); m=sum(p)/n; se=math.sqrt(sum((x-m)**2 for x in p)/(n-1)/n)
elo=lambda x:-400*math.log10(1/x-1)
print('COMBINED pairs %d elo %+.1f [%+.1f, %+.1f]'%(n,elo(m),elo(m-1.96*se),elo(m+1.96*se)))
PY
log NIGHT9-DONE
