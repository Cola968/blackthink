#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# On repository branch the source is at ../../src. For local verification, allow an
# explicit checkout location. No files outside the kit are modified.
source_root="$(realpath "${BT_V11_SOURCE_ROOT:-../..}")"
(cd "$source_root" && sha256sum -c "$(realpath "$OLDPWD/V11-SHA256SUMS.txt")")
# Refuse to overwrite any existing build directory.
build_variant() {
  local name="$1"; shift
  if [[ -e "$name" ]]; then echo "Refusing overwrite: $name" >&2; return 1; fi
  mkdir "$name"; cp -r "$source_root/src" "$name/"
  for patch in "$@"; do (cd "$name" && git apply --check "../patches/$patch" && git apply "../patches/$patch"); done
  bash build_v14.sh "$name"
}
if [[ ! -x referee ]]; then
  g++ -O3 -march=x86-64-v3 -std=c++20 -I"$source_root/src" referee.cpp "$source_root"/src/{position,movegen}.cpp -o referee
fi
if [[ ! -f openings_v11.fen ]]; then
  g++ -O3 -march=x86-64-v3 -std=c++20 -I"$source_root/src" openings_v11.cpp "$source_root"/src/{position,movegen}.cpp -o openings_v11
  ./openings_v11 >openings_v11.fen.tmp
  echo '8ff3101663073c6e43e9e66c7fe9ca4720f2862b7b907307954e08ec29c33af7  openings_v11.fen.tmp' | sha256sum -c
  mv openings_v11.fen.tmp openings_v11.fen
fi
echo '8ff3101663073c6e43e9e66c7fe9ca4720f2862b7b907307954e08ec29c33af7  openings_v11.fen' | sha256sum -c
if [[ "$#" == 0 ]]; then set -- v14base v14combo v15order v16search; fi
for v in "$@"; do
 case "$v" in
 v14base) build_variant "$v" ;;
 v14) build_variant "$v" search-options.patch ;;
 v14combo) build_variant "$v" deferred-legal-check.patch see-ray-mask.patch ;;
 v15style) build_variant "$v" deferred-legal-check.patch see-ray-mask.patch attack-pressure.patch ;;
 v15order) build_variant "$v" deferred-legal-check.patch see-ray-mask.patch attack-pressure.patch attack-order.patch ;;
 v16check) build_variant "$v" deferred-legal-check.patch see-ray-mask.patch check-hint.patch ;;
 v16search) build_variant "$v" deferred-legal-check.patch see-ray-mask.patch check-hint.patch v16-search-options.patch ;;
 v16q) build_variant "$v" deferred-legal-check.patch see-ray-mask.patch slider-ray.patch check-hint.patch qsearch-terminal.patch ;;
 *) echo "Unknown variant $v"; exit 1 ;;
 esac
done
