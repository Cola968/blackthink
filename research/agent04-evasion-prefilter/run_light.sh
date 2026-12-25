#!/usr/bin/env bash
# usage: bash run_light.sh /path/to/exact/private/MAX-A2-checkout /path/to/SMALL-new-output-dir
set -euo pipefail
base=$(realpath "$1")
out="$2"
root=$(cd "$(dirname "$0")" && pwd)
[[ ! -e $out ]] || { echo "new output directory required"; exit 2; }
mkdir -p "$out/base" "$out/candidate"
out=$(realpath "$out")
for f in movegen.cpp movegen.hpp position.cpp position.hpp types.hpp; do
  cp "$base/src/$f" "$out/base/$f"
  cp "$base/src/$f" "$out/candidate/$f"
done
(
  cd "$out/base"
  echo 'fade8c8b212bf2106f31cfbfcaa4dc0db2cb4328b751043bb2473f34540a4add  movegen.cpp' | sha256sum -c
  echo '8cd2dd4a6061acce4c95849b496830962c57eefdc62194ab5b47dabfd0e633aa  position.cpp' | sha256sum -c
)
# Patch under candidate only; labels point at src/; p2 strips a/src.
patch -s -d "$out/candidate" -p2 < "$root/EVASION-PREFILTER.patch"
for arm in base candidate-off candidate-on; do
  case "$arm" in
    base) src=base; flag=;;
    candidate-off) src=candidate; flag=-DBT_EVASION_PREFILTER=0;;
    candidate-on) src=candidate; flag=-DBT_EVASION_PREFILTER=1;;
  esac
  timeout 20 g++ -std=c++20 -O1 -mavx2 -mbmi2 $flag -I"$out/$src" "$root/test.cpp" "$out/$src/position.cpp" -o "$out/$arm-test"
  timeout 10 "$out/$arm-test" > "$out/$arm-output.tsv" 2> "$out/$arm-test.log"
  cat "$out/$arm-test.log"
done
cmp "$out/base-output.tsv" "$out/candidate-off-output.tsv"
cmp "$out/base-output.tsv" "$out/candidate-on-output.tsv"
sha256sum "$out/"*-output.tsv
python -B "$root/verify_ref.py" "$out/base-output.tsv"
