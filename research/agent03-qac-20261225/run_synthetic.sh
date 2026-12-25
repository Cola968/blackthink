#!/usr/bin/env bash
set -euo pipefail
# Usage: run_synthetic.sh exact_original_src scratch_dir
here="$(cd "$(dirname "$0")" && pwd)"
base="$(realpath "$1")"
out="$(realpath -m "$2")"
mkdir -p "$out"
flags=(-std=c++20 -O1 -mavx2 -mbmi2 -pthread)
g++ "${flags[@]}" -DBT_AG03_QAC_DIAG -I"$here/../../src" -I"$base" "$here/tests/test_qac.cpp" "$base/position.cpp" -o "$out/test_qac"
"$out/test_qac"
for flag in '' -DBT_AG03_QAC_DIAG; do
  g++ "${flags[@]}" $flag -I"$here/../../src" -I"$base" -fsyntax-only "$here/../../src/search.cpp" "$here/../../src/uci.cpp"
done
