#!/bin/sh
# usage (from a tree that has tools/sprt.py with --state): sh run.sh BASE CAND GEN13_NET OUTDIR
# Screen at 30000 nodes; the 10+0.1 confirmation starts only if the screen's paired 95 % interval lies above zero.
D=$(dirname "$0"); O=""
for o in "EvalFile=$3" Hash=64 PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do
  O="$O --cand-opt $o --base-opt $o"; done
mkdir -p "$4/screen" "$4/tc"
python3 tools/sprt.py --candidate "$2" --baseline "$1" $O --cand-opt LmrTTNoisy=1 --openings "$D/openings-screen.txt" \
  --nodes 30000 --concurrency 4 --max-pairs 1500 --no-sprt-stop --state "$4/screen/state.jsonl" --pgn "$4/screen/games.pgn" > "$4/screen/match.log" 2>&1
LO=$(grep '^final:' "$4/screen/match.log" | tail -1 | sed 's/.*Elo [^ ]* \[\([^,]*\),.*/\1/')
N=$(grep '^final:' "$4/screen/match.log" | tail -1 | awk '{print $3}')
if [ "$N" = 1500 ] && python3 -c "import sys; sys.exit(0 if float('$LO') > 0 else 1)"; then
  echo "screen passed (lower bound $LO), starting confirmation"
  python3 tools/sprt.py --candidate "$2" --baseline "$1" $O --cand-opt LmrTTNoisy=1 --openings "$D/openings-tc.txt" \
    --tc 10+0.1 --concurrency 3 --max-pairs 1200 --no-sprt-stop --state "$4/tc/state.jsonl" --pgn "$4/tc/games.pgn" > "$4/tc/match.log" 2>&1
else
  echo "screen not passed (pairs $N, lower bound $LO), stopping"
fi
