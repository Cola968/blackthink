#!/bin/bash
# Portable supplementary reproduction. Not executed by the low-disk AG03 run.
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: $0 exact-base-repo-root exact-own-Gen13.bnn new-scratch-dir" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
base="$(cd "$1" && pwd)"
net="$(realpath "$2")"
out="$3"; [[ ! -e "$out" ]] || { echo 'scratch dir must be new' >&2; exit 2; }
mkdir -p "$out"; out="$(realpath "$out")"
[[ $(sha256sum "$net" | cut -d' ' -f1) == 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96 ]]
python - "$base" "$here/SEARCH-INVENTORY.json" <<'PY'
import sys,json,hashlib
from pathlib import Path
base=Path(sys.argv[1])
m=json.load(open(sys.argv[2]))
for f,want in m['exact_source_sha256'].items():
 got=hashlib.sha256((base/'src'/f).read_bytes()).hexdigest()
 assert got==want,(f,got,want)
PY
flags=(-std=c++20 -O2 -mavx2 -mbmi2 -pthread)
g++ "${flags[@]}" -DAG03_BASELINE -I"$base/src" "$here/tests/test_qtt_keep_deep.cpp" "$base/src/tt.cpp" -o "$out/baseline_stream"
"$out/baseline_stream" > "$out/baseline.log"
# No old Search or UCI object files are reused after changing SearchParams.
objects=()
for f in eval evaluator movegen nnue position see sha256; do
  cmp "$base/src/$f.cpp" "$repo/src/$f.cpp"
  g++ "${flags[@]}" -I"$repo/src" -c "$repo/src/$f.cpp" -o "$out/$f.o"
  objects+=("$out/$f.o")
done
for f in search tt; do
  g++ "${flags[@]}" -DBT_AG03_QTT_DIAG -I"$repo/src" -c "$repo/src/$f.cpp" -o "$out/$f.o"
  objects+=("$out/$f.o")
done
g++ "${flags[@]}" -DBT_AG03_QTT_DIAG -I"$repo/src" "$here/tests/test_qtt_keep_deep.cpp" "${objects[@]}" -o "$out/test_qtt"
g++ "${flags[@]}" -I"$repo/src" -fsyntax-only "$repo/src/uci.cpp"
"$out/test_qtt" "$net" > "$out/test.log"
diff <(grep '^OFF_stream_digest' "$out/baseline.log") <(grep '^OFF_stream_digest' "$out/test.log")
cat "$out/test.log"
