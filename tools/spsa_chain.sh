#!/bin/bash
# Restart-safe SPSA campaign: tune (checkpoint after every iteration) -> independent SPRT acceptance on the confirm opening set. One timing-sensitive job at a time.
#   spsa_chain.sh ENGINE NET PARAMS.json OUTDIR [ITERATIONS=300] [PAIRS=8] [TC=3+0.03]
set -u
E=$1; N=$2; P=$3; O=$4; IT=${5:-300}; PA=${6:-8}; TC=${7:-3+0.03}
T=$(cd "$(dirname "$0")" && pwd); PY=${PY:-python3}; mkdir -p "$O"
echo "$(date -u +%T) BEGIN spsa" >> "$O/chain.log"
$PY "$T/spsa.py" --engine "$E" --net "$N" --params "$P" --state "$O/spsa_state.json" --iterations "$IT" --pairs "$PA" --tc "$TC" >> "$O/spsa.log" 2>&1
echo "$(date -u +%T) END spsa rc=$?; BEGIN accept" >> "$O/chain.log"
$PY "$T/spsa_accept.py" --engine "$E" --net "$N" --state "$O/spsa_state.json" --tc "$TC" --out "$O/accept" >> "$O/chain.log" 2>&1
echo "$(date -u +%T) END accept rc=$?" >> "$O/chain.log"
