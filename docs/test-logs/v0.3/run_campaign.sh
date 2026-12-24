#!/usr/bin/env bash
# V0.3 match campaign. Binaries: built from the listed commits (Release), copied to $BINS.
#   v02=e036501 s1=6a0990b s2=35b1fc7 s3=d185d37 s4=bed9c91 s5=06121e6 s6=6bdbba1
# Identical conditions for every run: tc 3+0.03, tools/openings/balanced_8ply.txt in file
# order (each opening with both colours), concurrency 3, default Hash (16 MB), 1 thread.
set -u
cd "$(dirname "$0")/../../.."
BINS=${BINS:-/home/user/bt-bins}
OUT=docs/test-logs/v0.3/matches
mkdir -p "$OUT"
run() {  # name candidate baseline extra-args...
  local name=$1 c=$2 b=$3; shift 3
  [ -s "$OUT/$name.txt" ] && grep -q '^verdict' "$OUT/$name.txt" && return  # resume
  # --state makes a run resumable after an environment restart (finished pairs are kept);
  # the text log is appended to, so a restart leaves a visible trace.
  echo "--- (re)start $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$OUT/$name.txt"
  python3 tools/sprt.py --candidate "$BINS/blackthink-$c" --baseline "$BINS/blackthink-$b" "$@" \
    --state "$OUT/$name.state.jsonl" --pgn "$OUT/$name.pgn" >> "$OUT/$name.txt" 2>&1
}
# A: cumulative, each stage vs the frozen V0.2 baseline (fixed 100 pairs, no early stop)
for s in s1 s2 s3 s4 s5 s6; do
  run "A_${s}_vs_v02" $s v02 --max-pairs 100 --no-sprt-stop
done
# B: marginal, each patch vs its predecessor (SPRT, up to 400 pairs)
run B_s1_vs_v02 s1 v02 --max-pairs 400 --elo0 -15 --elo1 5   # correctness fix: non-regression
run B_s2_vs_s1 s2 s1 --max-pairs 400 --elo0 0 --elo1 20
run B_s3_vs_s2 s3 s2 --max-pairs 400 --elo0 0 --elo1 20
run B_s4_vs_s3 s4 s3 --max-pairs 400 --elo0 0 --elo1 20
run B_s5_vs_s4 s5 s4 --max-pairs 400 --elo0 0 --elo1 20
run B_s6_vs_s5 s6 s5 --max-pairs 400 --elo0 0 --elo1 20
echo campaign done
