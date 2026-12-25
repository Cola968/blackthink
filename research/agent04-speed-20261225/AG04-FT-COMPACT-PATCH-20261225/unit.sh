#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base=../../current-wide-v3/src
old=../../first-pick-fused/build/off
for arm in REF OFF ON; do
 flags=(); d=patched; [[ "$arm" == REF ]] && d="$base"; [[ "$arm" == ON ]] && flags+=(-DBT_FT_COMPACT_ROWS=1)
 g++ -std=c++20 -O1 -mavx2 -mbmi2 -I"$d" -I"$base" "${flags[@]}" "$d/nnue.cpp" "$d/evaluator.cpp" unit.cpp "$old/"{eval,movegen,position,sha256}.o -o "unit-$arm"
 ./unit-$arm | tee "UNIT-$arm.log"
done
cmp UNIT-REF.log UNIT-OFF.log
cmp UNIT-REF.log UNIT-ON.log
