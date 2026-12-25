#!/bin/sh
# usage (repository root): sh docs/research/lmr-cutoffcnt-tc-20261226/run.sh BASE_ENGINE CAND_ENGINE GEN13_NET OUTDIR
# Re-running the same command resumes from OUTDIR/state.jsonl.
D=$(dirname "$0"); o=""
for x in EvalFile=$3 Hash=64 PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do
  o="$o --cand-opt $x --base-opt $x"; done
exec python3 tools/sprt.py --candidate $2 --baseline $1 $o --cand-opt LmrCutoffCnt=1 --openings $D/openings.txt \
  --tc 10+0.1 --concurrency 3 --max-pairs 1200 --no-sprt-stop --state $4/state.jsonl --pgn $4/games.pgn
