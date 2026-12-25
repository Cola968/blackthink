#!/usr/bin/env bash
# Small exact native build only, separately authorized; no full engine build.
set -euo pipefail
base=$(realpath "$1"); out=$(realpath -m "$2"); here=$(cd "$(dirname "$0")"&&pwd)
[[ ! -e "$out" ]] || { echo "new output required"; exit 2; }
(
 cd "$base"
 sha256sum -c <<'HASH'
fade8c8b212bf2106f31cfbfcaa4dc0db2cb4328b751043bb2473f34540a4add  movegen.cpp
8cd2dd4a6061acce4c95849b496830962c57eefdc62194ab5b47dabfd0e633aa  position.cpp
e62d9e524dc8dd959aa49689c6f74fa707fddb19a7639506c07e548e6e2cd5bd  position.hpp
374e5e60d205d3b43a7882e2f74d134b9fa1775ebd8fc5d39f3610c40b908bf2  movegen.hpp
0667a98b09760ed574628df8c18f7fc9697f1f2808538f20ba456c8abb39d6a3  types.hpp
HASH
)
timeout 35 g++ -std=c++20 -O2 -mavx2 -mbmi2 -I"$base" "$here/pathjoin.cpp" "$base/position.cpp" "$base/movegen.cpp" -o "$out"
sha256sum "$out"
