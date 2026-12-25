#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base="$(realpath "$1")"
test "$(sha256sum "$base/src/see.cpp" | cut -d' ' -f1)" = e3aa276e87c4a05572494e186d79c32f29621fef8fe3bb8c20767befb1dd7e98
mkdir -p unit-build
cp "$base/src/see.cpp" unit-build/reference.cpp
cp see-pin-ray-fast.cpp unit-build/candidate.cpp
printf '\nnamespace bt { bool pin_reference(const Position& p, Color c, int f, int t, U64 o) { return pinned_off_line(p,c,f,t,o); } }\n' >> unit-build/reference.cpp
printf '\nnamespace bt { bool pin_candidate(const Position& p, Color c, int f, int t, U64 o) { return pinned_off_line(p,c,f,t,o); } }\n' >> unit-build/candidate.cpp
flags=(-std=c++20 -O2 -mavx2 -mbmi2 -pthread -I"$base/src")
g++ "${flags[@]}" -Dsee_ge=see_ge_reference -Dsee_value=see_value_reference -c unit-build/reference.cpp -o unit-build/reference.o
for arm in ON OFF;do
 def=(); [[ "$arm" = ON ]] && def=(-DBT_SEE_PIN_RAY_FAST=1)
 g++ "${flags[@]}" "${def[@]}" -Dsee_ge=see_ge_candidate -Dsee_value=see_value_candidate -c unit-build/candidate.cpp -o unit-build/candidate.o
 g++ "${flags[@]}" unit.cpp unit-build/{reference,candidate}.o "$base/src/"{position,movegen}.cpp -o "unit-build/$arm"
 "unit-build/$arm" | tee "unit-build/UNIT-$arm.log"
done
cmp unit-build/UNIT-ON.log unit-build/UNIT-OFF.log
