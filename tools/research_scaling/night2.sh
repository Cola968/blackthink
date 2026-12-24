#!/bin/bash
# Night chain after the external calibration. usage: night2.sh SCRATCHPAD   (resumable; RESEARCH_ONLY)
S=$1; H=$(cd "$(dirname "$0")" && pwd); T=$(dirname $H); PY=$S/venv/bin/python; N=$S/night2; SC=$S/scale
. $SC/env.sh; export OMP_NUM_THREADS=1 OMP_WAIT_POLICY=PASSIVE
log(){ echo "$(date -u +%T) $*"; }
mkdir -p $N/match $N/own $N/external
OPT="PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1"
NEW=$SC/w/nets/n8000-e8-s1.bnn; N4=$S/oldnets/n4-A2-h256.bnn; WIDE=$S/build-wide/blackthink
until grep -q CALIB-DONE $S/calib/calib.log; do sleep 60; done
# 1. strongest available own net: N4 (25M own labels) against the 8M research net
eo=(); for o in $OPT; do eo+=(--cand-opt $o --base-opt $o); done
for b in "--tc 4+0.04 --concurrency 2 --max-pairs 200" "--nodes 5000 --concurrency 4 --max-pairs 400"; do
  k=$(echo $b | cut -d' ' -f2); log "n4 vs n8000 $k"
  $PY $T/sprt.py --candidate $WIDE --baseline $WIDE --cand-opt EvalFile=$N4 --base-opt EvalFile=$NEW "${eo[@]}" --openings $T/openings/balanced_8ply.txt $b --no-sprt-stop --state $N/match/n4-vs-n8000-$k.jsonl > $N/match/n4-vs-n8000-$k.log 2>&1
  log "$(grep '^final:' $N/match/n4-vs-n8000-$k.log)"
done
# 2. teacher pilot: fresh games, the same positions for every teacher
if [ ! -f $N/export.done ]; then
  log "pilot games"
  $PY $T/nnue_datagen_native.py --engine $GENENGINE --native $SELFPLAY --source-commit $(git -C $T rev-parse HEAD) --out $N/games --games 20000 --seed 2026122420 --nodes 2000 --sample-every 3 --workers 4 > $N/games.log 2>&1 &&
  $PY $T/nnue_data.py export --source $N/games --out $N/export --workers 4 --validation-percent 1 > $N/export.log 2>&1 && touch $N/export.done || { log "FAIL pilot games"; exit 1; }
fi
label(){ d=$1; n=$2; shift 2; log "label $n"; $PY $H/teacher_pilot.py label $N/export $N/$d $n "$@" > $N/label-$n.log 2>&1 || log "FAIL label $n"; }
label own cls40k $GENENGINE 40000
label own net8m $WIDE 5000 EvalFile=$NEW $OPT
label own n4 $WIDE 5000 EvalFile=$N4 $OPT
for k in 2500 5000 10000; do label external sf$k /usr/games/stockfish $k; done
cp $N/external/sf*.npy $N/own/ 2>/dev/null
$PY $H/teacher_pilot.py build $N/export $N/external cls2k 2>/dev/null
$PY $H/teacher_pilot.py build $N/export $N/own cls2k cls40k net8m n4 sf2500 sf5000 sf10000 > $N/scale.log 2>&1 || { log "FAIL build (see scale.log)"; exit 1; }
mv $N/own/sf* $N/external/ 2>/dev/null
$PY - "$N" > $H/recipes/19-teachers.json <<'PY'
import json, sys
n = sys.argv[1]; rows = int(json.load(open(f'{n}/own/scale.json'))['rows'] * 0.98)
names = ['cls2k', 'cls40k', 'net8m', 'n4', 'sf2500', 'sf5000', 'sf10000']
arms = {f't-{t}': dict(sources=[[f'{n}/{"external" if t.startswith("sf") else "own"}/{t}.btd', rows]], visits=16 * rows) for t in names}
print(json.dumps(dict(engine='$ENGINE', options=['PawnHist=1', 'ContHist=1', 'CaptHist=1', 'BadCaptOrder=2', 'IIR=1', 'TTEval=2', 'Razor=1', 'LmrAdapt=1', 'LmrHist=1', 'HistPrune=1', 'FutLmr=1'],
    validation='$VAL', holdout='$HOLDOUT', defaults=dict(seeds=[1, 2], visits=16 * rows), arms=arms,
    matches=[[f't-{t}', 't-cls2k', dict(nodes=5000, pairs=800)] for t in names[1:]]), indent=1))
PY
log "teacher trainings and matches"
$PY $H/run.py $H/recipes/19-teachers.json $SC/w --lr $(cat $SC/lr.txt) >> $N/19-teachers.log 2>&1 || log "FAIL stage 19"
log NIGHT2-PILOT-DONE
