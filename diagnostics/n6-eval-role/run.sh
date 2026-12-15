#!/usr/bin/env bash
set -euo pipefail
A="$1"; B="$2"; SUITE="$3"; OUT="$4"; P="${5:-2}"
mkdir -p "$OUT"
export A B SUITE OUT
printf '%s\n' 'A A 0 base256' 'B B 0 base512' 'A A 1 self256rfp' 'B B 1 self512rfp' 'A A 2 self256main' 'B B 2 self512main' 'A B 1 rfp512_leaf256' 'B A 1 rfp256_leaf512' 'A B 2 main512_leaf256' 'B A 2 main256_leaf512' | xargs -P "$P" -n4 bash -c 'p="$1"; q="$2"; ./role-screen "${!p}" "${!q}" "$3" "$SUITE" 25000 "$4" > "$OUT/$4.tsv"' _
