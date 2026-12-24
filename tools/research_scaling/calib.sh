#!/bin/bash
# External pilot calibration, run alone on the machine. usage: calib.sh SCRATCHPAD  (RESEARCH_ONLY, no CCRL claim)
S=$1; C=$S/calib; T=$(cd "$(dirname "$0")/.." && pwd); PY=$S/venv/bin/python
NET=$S/scale/w/nets/n8000-e8-s1.bnn
OPT="PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1"
mkdir -p $C/bin $C/match
log(){ echo "$(date -u +%T) $*"; }
# reference engines, built from the official tags with each project's own flags (-Werror removed for the newer compiler)
[ -x $C/bin/stash-30.0 ] || { make -s -C $C/dl/stash30/src ARCH=x86-64-bmi2 CFLAGS="-O3 -flto -DUSE_PREFETCH -DUSE_POPCNT -DUSE_PEXT -msse4 -mpopcnt -mbmi2" -j4 >$C/build-stash30.log 2>&1 && cp $C/dl/stash30/src/stash-bot $C/bin/stash-30.0; }
[ -x $C/bin/stash-33.0 ] || { make -s -C $C/dl/stash33/src ARCH=x86-64-bmi2 CFLAGS="-O3 -flto -DUSE_PREFETCH -DUSE_POPCNT -DUSE_PEXT -msse4 -mpopcnt -mbmi2" -j4 >$C/build-stash33.log 2>&1 && cp $C/dl/stash33/src/stash-bot $C/bin/stash-33.0; }
[ -x $C/bin/drofa-4.1.0 ] || { make -s -C $C/dl/drofa -j4 >$C/build-drofa.log 2>&1 && cp $C/dl/drofa/Drofa_dev $C/bin/drofa-4.1.0; }
ls -l $C/bin; (cd $C/bin && sha256sum *) > $C/engines.sha256
[ -s $C/openings.txt ] || $PY $T/research_scaling/calib_openings.py $S/build-wide/blackthink $T/../docs/holdout/20261223 100 $C/openings.txt "$S/scale/pool*.btd" || exit 1
cand=(); for o in $OPT; do cand+=(--cand-opt $o); done
for e in stash-30.0 stash-33.0 drofa-4.1.0; do
  [ -x $C/bin/$e ] || { log "MISSING $e"; continue; }
  grep -q '^final:' $C/match/$e.log 2>/dev/null && continue
  log "match $e"
  $PY $T/sprt.py --candidate $S/build-wide/blackthink --baseline $C/bin/$e --cand-opt EvalFile=$NET --cand-opt Hash=64 --cand-opt Threads=1 "${cand[@]}" \
    --base-opt Hash=64 --base-opt Threads=1 --openings $C/openings.txt --tc 10+0.1 --concurrency 3 --max-pairs 100 --no-sprt-stop --pgn $C/match/$e.pgn --state $C/match/$e.jsonl > $C/match/$e.log 2>&1
  log "$e $(grep '^final:' $C/match/$e.log)"
done
log CALIB-DONE
